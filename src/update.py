"""Mise à jour automatique : détecte les nouvelles semaines publiées, puis relance la chaîne Spark.

  python src/update.py             -> vérifie data.gov.ma et traite ce qui est nouveau
  python src/update.py --no-download -> traite seulement les fichiers déjà présents dans data/raw

Une semaine est « nouvelle » si elle est dans data/staging mais pas encore dans la table bronze.
Chaque étape est incrémentale : rien n'est refait si rien n'a changé.
"""
import argparse
from datetime import date

import collect
import export
import extract
import feeder
import streaming
import train
import transform
from common import get_spark, load_config, path_of


def ingested_weeks(spark, cfg: dict) -> set[str]:
    """Semaines déjà présentes dans la table bronze."""
    bronze = path_of(cfg, "bronze")
    if not bronze.exists():
        return set()
    return {str(r["week"]) for r in spark.read.parquet(str(bronze)).select("week").distinct().collect()}


def run_update(cfg: dict, download: bool = True) -> dict:
    """Retourne {new_weeks, data_through}. Spark SQL et MLlib ne tournent que s'il y a du nouveau."""
    if download:
        recent = cfg["portal"]["years"][-cfg["update"]["recent_years"]:]
        collect.run(cfg, [y for y in recent if y <= date.today().year])
    extract.run(cfg)

    staged = {f.stem for f in path_of(cfg, "staging").glob("*.csv")}
    new = sorted(staged - ingested_weeks(get_spark(cfg), cfg))
    if new:
        feeder.run(cfg, live=False)
        streaming.run(cfg, live=False)
        transform.main()
        train.main()
        export.main()
    return {"new_weeks": new, "data_through": max(staged) if staged else None}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-download", action="store_true")
    print(run_update(load_config(), download=not ap.parse_args().no_download))
