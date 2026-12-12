# Databricks notebook source
# MAGIC %md
# MAGIC # OPCVM Maroc sur Databricks — flux d'actifs des fonds, avec Apache Spark
# MAGIC
# MAGIC Même pipeline que le projet local, exécuté sur Databricks :
# MAGIC **Structured Streaming** (ingestion) → **Spark SQL** (nettoyage, variables) → **MLlib** (prévision + régimes) → tables **Delta**.
# MAGIC
# MAGIC Source : statistiques hebdomadaires des OPCVM (AMMC), [data.gov.ma](https://data.gov.ma/data/fr/dataset/stat-hebdo-opcvm-2025).
# MAGIC
# MAGIC **Avant de lancer** (une seule fois) :
# MAGIC 1. Importer le dépôt dans un *Git folder* (ou téléverser le dossier `opcvm-spark`) et ouvrir ce notebook.
# MAGIC 2. Créer un Volume : *Catalog → workspace → default → Create → Volume* nommé `opcvm`.
# MAGIC 3. Si le workspace n'a pas accès à internet : téléverser `databricks/staging.zip` à la racine du Volume.
# MAGIC 4. Choisir le calcul **Serverless**, puis *Run all*.

# COMMAND ----------
# MAGIC %pip install -q xlrd openpyxl pyyaml requests

# COMMAND ----------
dbutils.library.restartPython()

# COMMAND ----------
# MAGIC %md
# MAGIC ## 0. Préparation
# MAGIC Toutes les données, tables et le modèle sont écrits dans le Volume (`OPCVM_BASE`). Les chemins viennent de `config.yaml`.

# COMMAND ----------
import os
import sys
from pathlib import Path

dbutils.widgets.text("volume_path", "/Volumes/workspace/default/opcvm", "Chemin du Volume")
VOLUME = dbutils.widgets.get("volume_path")

os.environ["OPCVM_BASE"] = VOLUME
sys.path.insert(0, str(Path(os.getcwd()).parent / "src"))      # le notebook est dans notebooks/

from common import get_spark, load_config, path_of
cfg = load_config()
spark = get_spark(cfg)
print("Spark", spark.version, "| Volume :", VOLUME)

# COMMAND ----------
# MAGIC %md
# MAGIC ## 1. Données hebdomadaires
# MAGIC Deux options, choisies automatiquement :
# MAGIC - **A** : le workspace atteint data.gov.ma → téléchargement des fichiers puis extraction (comme en local) ;
# MAGIC - **B** : sinon, on décompresse `staging.zip` (les CSV déjà extraits) déposé dans le Volume.

# COMMAND ----------
import zipfile

import requests

import collect
import extract

staging = path_of(cfg, "staging")
staging.mkdir(parents=True, exist_ok=True)

try:
    requests.get(cfg["portal"]["api"] + "/status_show", timeout=10).raise_for_status()
    online = True
except Exception:
    online = False

if online:
    print("Option A : data.gov.ma accessible, téléchargement…")
    collect.run(cfg, cfg["portal"]["years"])
    extract.run(cfg)
else:
    archive = Path(VOLUME) / "staging.zip"
    print("Option B : pas d'accès à data.gov.ma, lecture de", archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(staging)

print(len(list(staging.glob("*.csv"))), "semaines prêtes dans", staging)

# COMMAND ----------
# MAGIC %md
# MAGIC ## 2. Ingestion — Spark Structured Streaming
# MAGIC Les CSV sont déposés dans un dossier surveillé ; Spark les ajoute à la table **bronze** par micro-batchs.
# MAGIC Le trigger `availableNow` traite tout ce qui est arrivé, en un seul paquet (`bulk_files_per_trigger` dans `config.yaml`).

# COMMAND ----------
import feeder
import streaming

feeder.run(cfg, live=False)
streaming.run(cfg, live=False)

bronze = spark.read.parquet(str(path_of(cfg, "bronze")))
display(bronze.orderBy("week", "category").limit(12))

# COMMAND ----------
# MAGIC %md
# MAGIC ## 3. Spark SQL — exploration et variables
# MAGIC Les fenêtres `LAG` / `AVG` / `LEAD` construisent les retards, les moyennes glissantes et la cible (variation de la semaine suivante).

# COMMAND ----------
bronze = spark.read.parquet(str(path_of(cfg, "bronze")))   # relu ici : cette cellule marche même si la précédente a été interrompue
bronze.createOrReplaceTempView("bronze")
display(spark.sql("""
    SELECT category,
           ROUND(MAX_BY(net_assets, week) / 1e9, 1) AS actif_net_actuel_mds,
           ROUND(MAX_BY(net_assets, week) / MIN_BY(net_assets, week), 2) AS multiplicateur,
           ROUND(AVG(var_week), 2) AS var_hebdo_moyenne,
           ROUND(STDDEV(var_week), 2) AS volatilite
    FROM bronze GROUP BY category ORDER BY actif_net_actuel_mds DESC"""))

# COMMAND ----------
import transform

transform.main()
display(spark.read.parquet(str(path_of(cfg, "gold"))).orderBy("week").limit(10))

# COMMAND ----------
# MAGIC %md
# MAGIC ## 4. Machine learning — Spark MLlib
# MAGIC Régression (linéaire, forêt aléatoire, GBT) comparée à deux références, validation **chronologique** ; KMeans pour les régimes de marché.

# COMMAND ----------
import json

import pandas as pd

import train

train.main()
metrics = json.loads((path_of(cfg, "results") / "metrics.json").read_text(encoding="utf-8"))
display(spark.createDataFrame(pd.DataFrame(metrics["regression"]["models"]).T.reset_index(names="modele")))

# COMMAND ----------
# Variables les plus importantes du modèle servi
display(spark.createDataFrame(pd.DataFrame(metrics["regression"]["importances"], columns=["variable", "importance"])))

# COMMAND ----------
# Prévu vs réel (période de test) : utiliser « + » → Graphique linéaire, clés = week, séries = actual / predicted
preds = spark.read.parquet(str(path_of(cfg, "results") / "predictions"))
display(preds.filter("split = 'test' AND category = 'Monétaire'").orderBy("week"))

# COMMAND ----------
# MAGIC %md
# MAGIC ## 5. Tables Delta (pour un tableau de bord AI/BI)
# MAGIC Les résultats sont publiés comme tables Delta du schéma par défaut. Sur *Dashboards → Create*, elles servent de sources.

# COMMAND ----------
try:
    for name, df in {
        "opcvm_gold": spark.read.parquet(str(path_of(cfg, "gold"))),
        "opcvm_predictions": preds,
        "opcvm_regimes": spark.read.parquet(str(path_of(cfg, "results") / "clusters")),
    }.items():
        df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)
        print("table créée :", name)
except Exception as e:  # droits Unity Catalog insuffisants : les Parquet du Volume restent disponibles
    print("Tables Delta non créées :", type(e).__name__, str(e)[:200])

# COMMAND ----------
# MAGIC %md
# MAGIC ## 6. Mini-flux avec prévision à chaque semaine reçue
# MAGIC Les 12 dernières semaines sont rejouées : à chaque micro-batch, Spark recalcule les variables, applique le modèle
# MAGIC sauvegardé et prévoit la semaine suivante ; une semaine plus tard, la prévision est comparée à la réalité.
# MAGIC *Sur Databricks serverless, seul le trigger `availableNow` existe : les fichiers sont déposés d'abord, puis traités un par un.*

# COMMAND ----------
feeder.run(cfg, live=True)
streaming.run(cfg, live=True)

status = json.loads((path_of(cfg, "results") / cfg["streaming"]["status_file"]).read_text(encoding="utf-8"))
hits = sum(e["hits"] for e in status["evaluations"])
n = sum(e["n"] for e in status["evaluations"])
print(f"{status['ingested']} semaines ingérées ; sens bien prévu : {hits}/{n}")
display(spark.createDataFrame(pd.DataFrame(status["forecast"]["predictions"])))

# COMMAND ----------
# MAGIC %md
# MAGIC ## Limites sur Databricks
# MAGIC - Données agrégées par catégorie (~3 300 lignes) : le volume « big data » vient du nombre de fichiers et du flux.
# MAGIC - Pas de démo `processingTime` (une seconde) sur serverless ; l'ingestion se fait en `availableNow`.
# MAGIC - L'interface Next.js et l'API FastAPI restent hors Databricks (voir le README) ; ici, les résultats sont consultables via `display()` et les tables Delta.
