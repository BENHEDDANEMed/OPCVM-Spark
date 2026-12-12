"""Backend FastAPI : chaque réponse est calculée par Spark SQL sur les tables produites par le pipeline.

Lancer :  uvicorn api.main:app --port 8000   (depuis la racine du projet)
"""
import json
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from common import ROOT, get_spark, load_config, path_of  # noqa: E402
from update import run_update  # noqa: E402

cfg = load_config()
state: dict = {}


def rows(df) -> list[dict]:
    """DataFrame Spark -> liste de dictionnaires JSON."""
    return [r.asDict() for r in df.collect()]


def load_views() -> None:
    """(Re)déclare les tables Parquet comme vues Spark SQL ; à rappeler après chaque mise à jour."""
    spark = state["spark"]
    spark.catalog.clearCache()
    for view, key in [("gold", "gold"), ("predictions", "results"), ("clusters", "results")]:
        p = path_of(cfg, key) / view if key == "results" else path_of(cfg, key)
        if p.exists():
            spark.read.parquet(str(p)).createOrReplaceTempView(view)


# ---- mise à jour automatique : un fil de fond vérifie data.gov.ma et relance la chaîne Spark ----
update_lock = threading.Lock()
update_state: dict = {"state": "idle", "last_check": None, "new_weeks": [], "data_through": None,
                      "version": 0, "message": "En attente de la première vérification"}


def do_update(download: bool = True) -> None:
    """Une mise à jour à la fois ; si de nouvelles semaines arrivent, les vues sont rechargées."""
    if not update_lock.acquire(blocking=False):
        return
    try:
        update_state.update(state="running", message="Vérification des nouvelles semaines…")
        result = run_update(cfg, download)
        if result["new_weeks"]:
            load_views()
            update_state["version"] += 1
        n = len(result["new_weeks"])
        update_state.update(state="idle", new_weeks=result["new_weeks"], data_through=result["data_through"],
                            message=f"{n} nouvelle(s) semaine(s) ajoutée(s)" if n else "Déjà à jour")
    except Exception as e:  # la mise à jour ne doit jamais faire tomber l'API
        update_state.update(state="error", message=f"{type(e).__name__}: {e}")
    finally:
        update_state["last_check"] = datetime.now().isoformat(timespec="seconds")
        update_lock.release()


def scheduler() -> None:
    time.sleep(cfg["update"]["startup_delay_seconds"])
    while True:
        do_update()
        time.sleep(cfg["update"]["interval_minutes"] * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["spark"] = get_spark(cfg)
    load_views()
    weeks = sorted(f.stem for f in path_of(cfg, "staging").glob("*.csv"))
    update_state["data_through"] = weeks[-1] if weeks else None
    if cfg["update"]["auto"]:
        threading.Thread(target=scheduler, daemon=True).start()
    yield
    state["spark"].stop()


app = FastAPI(title="OPCVM Spark API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=cfg["api"]["cors_origins"], allow_methods=["*"], allow_headers=["*"])


def sql(query: str) -> list[dict]:
    try:
        return rows(state["spark"].sql(query))
    except Exception as e:  # table absente : le pipeline n'a pas encore été exécuté
        raise HTTPException(503, f"Résultats indisponibles, lancez le pipeline ({type(e).__name__})")


@app.get("/api/health")
def health():
    return {"status": "ok", "spark": state["spark"].version}


@app.get("/api/overview")
def overview():
    """Chiffres clés + séries hebdomadaires (actif net et variation) par catégorie."""
    series = sql("SELECT CAST(week AS STRING) AS week, category, net_assets, var_week, n_funds FROM gold ORDER BY week")
    latest = sql("""SELECT CAST(MAX(week) AS STRING) AS last_week, MIN(CAST(week AS STRING)) AS first_week,
                           COUNT(DISTINCT week) AS weeks, COUNT(*) AS rows FROM gold""")[0]
    totals = sql("""SELECT CAST(week AS STRING) AS week, SUM(net_assets) AS total, SUM(n_funds) AS n_funds
                    FROM gold GROUP BY week ORDER BY week""")
    return {"summary": latest, "totals": totals, "series": series}


@app.get("/api/metrics")
def metrics():
    p = path_of(cfg, "results") / "metrics.json"
    if not p.exists():
        raise HTTPException(503, "metrics.json absent : lancez le pipeline")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/forecast")
def forecast():
    """Réel vs prédit par catégorie, et prévision de la semaine suivante (dernière semaine connue)."""
    history = sql("""SELECT CAST(week AS STRING) AS week, category, actual, predicted, split
                     FROM predictions WHERE actual IS NOT NULL ORDER BY week""")
    next_week = sql("""SELECT category, CAST(week AS STRING) AS from_week, predicted
                       FROM predictions WHERE actual IS NULL ORDER BY category""")
    return {"history": history, "next_week": next_week}


@app.get("/api/update/status")
def update_status():
    return update_state


@app.post("/api/update")
def update_now():
    """Lance une vérification tout de suite (sans attendre l'intervalle)."""
    if update_state["state"] != "running":
        threading.Thread(target=do_update, daemon=True).start()
    return update_state


@app.get("/api/regimes")
def regimes():
    return sql("SELECT CAST(week AS STRING) AS week, regime FROM clusters ORDER BY week")


# ---- démo temps réel : le flux est joué par deux processus (Spark Structured Streaming + feeder) ----
def status_file() -> Path:
    return path_of(cfg, "results") / cfg["streaming"]["status_file"]


@app.post("/api/stream/start")
def stream_start():
    """Vide l'état de la démo, démarre l'ingestion Spark puis le dépôt progressif des fichiers."""
    for key in ("live_in", "live_checkpoint", "live_bronze"):
        shutil.rmtree(path_of(cfg, key), ignore_errors=True)
    status_file().write_text(json.dumps({"state": "running", "ingested": 0, "points": [],
                                         "expected": cfg["streaming"]["demo_weeks"],
                                         "forecast": None, "evaluations": []}), encoding="utf-8")
    py, src = sys.executable, str(ROOT / "src")
    state["stream"] = subprocess.Popen([py, f"{src}/streaming.py", "--live"], cwd=ROOT)
    state["feeder"] = subprocess.Popen([py, f"{src}/feeder.py", "--live"], cwd=ROOT)
    return {"started": True}


@app.get("/api/stream/status")
def stream_status():
    f = status_file()
    if not f.exists():
        return {"state": "idle", "ingested": 0, "expected": cfg["streaming"]["demo_weeks"], "points": [],
                "forecast": None, "evaluations": []}
    return json.loads(f.read_text(encoding="utf-8"))
