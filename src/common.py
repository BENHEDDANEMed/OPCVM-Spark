"""Outils partagés : lecture de config.yaml et création de la session Spark."""
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ON_DATABRICKS = "DATABRICKS_RUNTIME_VERSION" in os.environ   # le calcul serverless n'accepte que le trigger availableNow


def load_config(path: str | None = None) -> dict:
    """Charge config.yaml (chemin surchargeable par la variable OPCVM_CONFIG)."""
    path = path or os.environ.get("OPCVM_CONFIG", ROOT / "config.yaml")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def path_of(cfg: dict, key: str) -> Path:
    """Chemin absolu d'un dossier déclaré dans cfg['paths']."""
    base = os.environ.get("OPCVM_BASE", ROOT)  # sur Databricks : un volume
    return Path(base) / cfg["paths"][key]


def get_spark(cfg: dict):
    """Session Spark locale (ou celle de Databricks si elle existe déjà)."""
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)  # workers Python = même interpréteur
    from pyspark.sql import SparkSession

    if ON_DATABRICKS:  # Databricks fournit déjà la session
        return SparkSession.builder.getOrCreate()
    s = cfg["spark"]
    builder = (
        SparkSession.builder.appName(s["app_name"])
        .master(s["master"])
        .config("spark.sql.shuffle.partitions", s["shuffle_partitions"])
        .config("spark.ui.enabled", "false")
    )
    return builder.getOrCreate()
