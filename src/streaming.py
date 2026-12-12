"""Étape 3 - Ingestion avec Spark Structured Streaming.

Spark surveille un dossier ; chaque nouveau CSV hebdomadaire est ajouté à la table « bronze » (Parquet).

  python src/streaming.py         -> traite tout ce qui est déjà arrivé, puis s'arrête (trigger availableNow)
  python src/streaming.py --live  -> mode démo (sur Databricks : trigger availableNow, fichiers déposés avant) : micro-batch chaque seconde ; à chaque semaine reçue, Spark
                                     recalcule la prévision de la suivante (modèle MLlib sauvegardé) et la
                                     compare à la réalité une semaine plus tard. Progression écrite dans un
                                     fichier JSON lu par l'API ; s'arrête quand toutes les semaines sont arrivées
"""
import argparse
import json
import shutil
import time

from pyspark.ml import PipelineModel
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, StringType, StructField, StructType

from common import ON_DATABRICKS, get_spark, load_config, path_of
from transform import build_gold


def csv_schema(cfg: dict) -> StructType:
    """Schéma des CSV : week + colonnes de config.extraction (category = texte, le reste = nombre)."""
    names = cfg["extraction"]["columns"] + cfg["extraction"]["extra_columns"]
    cols = [("week", StringType())] + [(c, StringType() if c == "category" else DoubleType()) for c in names]
    return StructType([StructField(n, t) for n, t in cols])


class LiveForecaster:
    """Recalcule la prévision de la semaine suivante à chaque semaine reçue, avec le modèle déjà entraîné.

    L'historique d'avant la démo sert d'échauffement (les retards et moyennes glissantes en ont besoin) ;
    les semaines rejouées arrivent ensuite une à une depuis le flux.
    """

    def __init__(self, spark, cfg: dict, live_bronze):
        self.spark, self.cfg, self.live_bronze = spark, cfg, live_bronze
        self.model = PipelineModel.load(str(path_of(cfg, "results") / "model"))
        weeks = sorted(f.stem for f in path_of(cfg, "staging").glob("*.csv"))
        start = weeks[-cfg["streaming"]["demo_weeks"]]
        self.history = spark.read.parquet(str(path_of(cfg, "bronze"))).filter(F.col("week") < F.lit(start).cast("date"))
        self.previous: dict[str, float] = {}      # prévision faite la semaine précédente
        self.upto = None                          # rejeu sans foreachBatch : ne voir que les semaines <= upto

    def forecast(self) -> dict[str, float]:
        """Prévision pour chaque catégorie, à partir de la dernière semaine reçue."""
        live = self.spark.read.parquet(str(self.live_bronze))
        if self.upto:
            live = live.filter(F.col("week") <= F.lit(self.upto).cast("date"))
        gold = build_gold(self.spark, self.cfg, self.history.unionByName(live))
        latest = gold.agg(F.max("week")).first()[0]
        target = self.cfg["features"]["target"]
        rows = (gold.filter((F.col("week") == latest) & ~F.col("category").isin(self.cfg["ml"]["exclude_categories"]))
                .dropna(subset=[c for c in gold.columns if c != target]))
        return {r["category"]: r["prediction"] for r in self.model.transform(rows).select("category", "prediction").collect()}

    def step(self, week: str, actual: dict[str, float], state: dict) -> None:
        """Compare la prévision précédente à la réalité, puis calcule la nouvelle."""
        common = [c for c in self.previous if c in actual]
        if common:
            hits = sum((self.previous[c] > 0) == (actual[c] > 0) for c in common)
            mae = sum(abs(self.previous[c] - actual[c]) for c in common) / len(common)
            state["evaluations"].append({"week": week, "hits": hits, "n": len(common), "mae": mae})
        self.previous = self.forecast()
        state["forecast"] = {"from_week": week, "predictions": [{"category": c, "predicted": v} for c, v in sorted(self.previous.items())]}


def make_batch_writer(cfg: dict, bronze, status_path, expected: int | None, forecaster: LiveForecaster | None = None):
    """Fonction appelée pour chaque micro-batch : écrit en bronze, prévoit, et met à jour le fichier de progression."""
    state = {"state": "running", "ingested": 0, "expected": expected, "points": [], "forecast": None, "evaluations": []}

    def write_batch(df, batch_id):
        batch = df.collect()                       # un micro-batch = quelques lignes : un seul job suffit
        if not batch:
            return
        df.withColumn("week", F.to_date("week")).write.mode("append").parquet(str(bronze))
        totals: dict[str, float] = {}
        for r in batch:
            totals[r["week"]] = totals.get(r["week"], 0.0) + (r["net_assets"] or 0.0)
        for week, total in sorted(totals.items()):
            state["points"].append({"week": week, "total": total})
        if forecaster:
            last = max(totals)
            forecaster.step(last, {r["category"]: r["var_week"] for r in batch if r["week"] == last and r["var_week"] is not None}, state)
        state["ingested"] += len(totals)          # en dernier : la boucle d'attente s'arrête sur ce compteur
        if status_path:
            status_path.write_text(json.dumps(state), encoding="utf-8")

    return write_batch, state


def ingest_plain(stream, bronze, checkpoint, timeout: int) -> None:
    """Ingestion sans code Python dans le micro-batch : écriture Parquet directe (compatible Spark Connect).

    Sur Databricks serverless, awaitTermination() peut ne jamais rendre la main alors que tout est écrit :
    on surveille donc l'état de la requête : arrêt dès que le micro-batch est validé, ou après `timeout` secondes."""
    query = (stream.withColumn("week", F.to_date("week")).writeStream.format("parquet")
             .option("checkpointLocation", str(checkpoint)).trigger(availableNow=True).start(str(bronze)))
    deadline = time.time() + timeout
    while not query.awaitTermination(5):
        status = query.status
        idle = query.lastProgress and not status["isTriggerActive"] and not status["isDataAvailable"]
        if idle or time.time() > deadline:
            query.stop()
            break


def replay(spark, bronze, status, state: dict, forecaster) -> None:
    """Rejoue les semaines ingérées une à une : prévision, puis comparaison à la réalité la semaine suivante."""
    rows = spark.read.parquet(str(bronze)).collect()
    for week in sorted({str(r["week"]) for r in rows}):
        this_week = [r for r in rows if str(r["week"]) == week]
        state["points"].append({"week": week, "total": sum(r["net_assets"] or 0.0 for r in this_week)})
        if forecaster:
            forecaster.upto = week
            forecaster.step(week, {r["category"]: r["var_week"] for r in this_week if r["var_week"] is not None}, state)
        state["ingested"] += 1
    state["state"] = "done"
    status.write_text(json.dumps(state), encoding="utf-8")


def run(cfg: dict, live: bool) -> None:
    spark = get_spark(cfg)
    src = path_of(cfg, "live_in" if live else "stream_in")
    src.mkdir(parents=True, exist_ok=True)
    bronze = path_of(cfg, "live_bronze" if live else "bronze")
    checkpoint = path_of(cfg, "live_checkpoint" if live else "checkpoint")
    status = path_of(cfg, "results") / cfg["streaming"]["status_file"] if live else None
    if status:
        status.parent.mkdir(parents=True, exist_ok=True)

    if not any(bronze.glob("*.parquet")):   # table vide : un ancien checkpoint ferait croire que tout est déjà ingéré
        shutil.rmtree(checkpoint, ignore_errors=True)

    stream = (spark.readStream.schema(csv_schema(cfg)).option("header", True)
              .option("maxFilesPerTrigger", cfg["streaming"]["files_per_trigger" if live else "bulk_files_per_trigger"])
              .csv(str(src)))
    expected = cfg["streaming"]["demo_weeks"] if live else None
    model_ready = (path_of(cfg, "results") / "model").exists()
    forecaster = LiveForecaster(spark, cfg, bronze) if live and model_ready else None
    writer, state = make_batch_writer(cfg, bronze, status, expected, forecaster)

    if ON_DATABRICKS:
        # Spark Connect (serverless) : foreachBatch s'exécute côté serveur et ne peut pas porter la session Spark
        # ni le modèle. On ingère en streaming (availableNow, Parquet direct), puis on rejoue en Python.
        if live:
            shutil.rmtree(bronze, ignore_errors=True)
            shutil.rmtree(checkpoint, ignore_errors=True)
        ingest_plain(stream, bronze, checkpoint, cfg["streaming"]["ingest_timeout_seconds"])
        if live:
            replay(spark, bronze, status, state, forecaster)
    else:
        # En local : foreachBatch. Live = micro-batch chaque seconde, prévision recalculée à chaque semaine reçue.
        # (Pas de sink Parquet direct ici : son journal _spark_metadata masquerait les fichiers existants.)
        trigger = {"processingTime": "1 second"} if live else {"availableNow": True}
        query = (stream.writeStream.foreachBatch(writer).option("checkpointLocation", str(checkpoint))
                 .trigger(**trigger).start())
        if live:
            while query.isActive and state["ingested"] < expected:
                time.sleep(0.5)
            query.stop()
            state["state"] = "done"
            status.write_text(json.dumps(state), encoding="utf-8")
        else:
            query.awaitTermination()
    n = spark.read.parquet(str(bronze)).select("week").distinct().count()
    print(f"Ingestion terminée : {n} semaines -> {bronze}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    run(load_config(), ap.parse_args().live)
