"""Étape 5 - Machine learning avec Spark MLlib.

1. Régression : prévoir la variation hebdomadaire de l'actif net de la semaine suivante, par catégorie.
   3 modèles (régression linéaire, forêt aléatoire, GBT) comparés à 2 références simples.
   Découpage chronologique : les semaines les plus récentes servent de test (aucune fuite du futur).
2. Clustering : KMeans sur les semaines pour dégager des « régimes de marché ».

Sorties dans paths.results : metrics.json, predictions/ (Parquet), clusters/ (Parquet), model/.
"""
import json

from pyspark.ml import Pipeline
from pyspark.ml.clustering import KMeans
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.ml.feature import OneHotEncoder, StandardScaler, StringIndexer, VectorAssembler
from pyspark.ml.regression import GBTRegressor, LinearRegression, RandomForestRegressor
from pyspark.sql import functions as F

from common import get_spark, load_config, path_of

NON_FEATURES = {"week", "category"}


def split_by_time(df, target: str, test_fraction: float):
    """Train = semaines anciennes, test = semaines récentes ; renvoie aussi la date de coupure."""
    weeks = [r["week"] for r in df.filter(F.col(target).isNotNull()).select("week").distinct().orderBy("week").collect()]
    cutoff = weeks[int(len(weeks) * (1 - test_fraction))]
    known = df.filter(F.col(target).isNotNull())
    return known.filter(F.col("week") < cutoff), known.filter(F.col("week") >= cutoff), cutoff


def build_models(cfg: dict) -> dict:
    """Les trois modèles MLlib ; hyperparamètres lus dans config.yaml."""
    m, seed, t = cfg["ml"], cfg["ml"]["seed"], cfg["features"]["target"]
    kw = {"labelCol": t, "featuresCol": "features", "predictionCol": "prediction"}
    return {
        "Régression linéaire": LinearRegression(**kw, regParam=m["linear"]["reg_param"]),
        "Forêt aléatoire": RandomForestRegressor(**kw, seed=seed, numTrees=m["rf"]["num_trees"], maxDepth=m["rf"]["max_depth"]),
        "GBT": GBTRegressor(**kw, seed=seed, maxIter=m["gbt"]["max_iter"], maxDepth=m["gbt"]["max_depth"], stepSize=m["gbt"]["step_size"], lossType=m["gbt"]["loss_type"]),
    }


def preprocessing(numeric: list[str]) -> list:
    """Étapes communes : catégorie -> one-hot, puis assemblage du vecteur de features."""
    return [StringIndexer(inputCol="category", outputCol="cat_idx"),
            OneHotEncoder(inputCol="cat_idx", outputCol="cat_vec", dropLast=False),
            VectorAssembler(inputCols=numeric + ["cat_vec"], outputCol="features")]


def scores(df, target: str, pred: str) -> dict:
    """RMSE, MAE, R² et % de semaines où le sens (hausse/baisse) est bien prévu."""
    out = {m: RegressionEvaluator(labelCol=target, predictionCol=pred, metricName=m).evaluate(df)
           for m in ("rmse", "mae", "r2")}
    out["directional_acc"] = df.select(F.avg((F.signum(pred) == F.signum(target)).cast("double"))).first()[0]
    return out


def feature_names(model, numeric: list[str]) -> list[str]:
    """Noms des colonnes du vecteur de features : variables numériques, puis une colonne par catégorie
    (ordre du StringIndexer). Calculés à partir du modèle, sans lire les métadonnées Spark."""
    return numeric + [f"cat_vec_{label}" for label in model.stages[0].labels]


def regression(cfg: dict, gold, out) -> dict:
    t = cfg["features"]["target"]
    numeric = [c for c in gold.columns if c not in NON_FEATURES | {t}]
    train, test, cutoff = split_by_time(gold, t, cfg["ml"]["test_fraction"])

    # références : « la semaine prochaine = cette semaine » et « variation moyenne de l'entraînement »
    mean_train = train.select(F.avg(t)).first()[0]
    test_b = test.withColumn("naive", F.col("var_week")).withColumn("mean", F.lit(mean_train))
    table = {"Référence : persistance": scores(test_b, t, "naive"),
             "Référence : moyenne": scores(test_b, t, "mean")}

    fitted = {}
    for name, est in build_models(cfg).items():
        model = Pipeline(stages=preprocessing(numeric) + [est]).fit(train)
        fitted[name] = model
        table[name] = scores(model.transform(test), t, "prediction")

    # ablation : même modèle sans les variables de flux et d'indices -> mesure leur apport réel
    name = cfg["ml"]["main_model"]
    reduced = [c for c in numeric if not c.startswith(tuple(cfg["ml"]["ablation_prefixes"]))]
    no_extra = Pipeline(stages=preprocessing(reduced) + [build_models(cfg)[name]]).fit(train)
    table[f"{name} (sans flux ni indices)"] = scores(no_extra.transform(test), t, "prediction")

    main = fitted[name]
    pred_all = main.transform(gold)
    names = feature_names(main, numeric)
    importances = main.stages[-1].featureImportances.toArray()
    top = sorted(zip(names, map(float, importances)), key=lambda x: -x[1])

    pred_all.select("week", "category", "var_week", F.col(t).alias("actual"), F.col("prediction").alias("predicted"),
                    F.when(F.col("week") >= cutoff, "test").otherwise("train").alias("split")) \
        .write.mode("overwrite").parquet(str(out / "predictions"))
    main.write().overwrite().save(str(out / "model"))

    per_cat = (pred_all.filter((F.col("week") >= cutoff) & F.col(t).isNotNull())
               .groupBy("category").agg(F.sqrt(F.avg((F.col(t) - F.col("prediction")) ** 2)).alias("rmse"))
               .orderBy("category").collect())
    return {"cutoff": str(cutoff), "n_train": train.count(), "n_test": test.count(), "main_model": cfg["ml"]["main_model"],
            "models": table, "rmse_by_category": {r["category"]: r["rmse"] for r in per_cat}, "importances": top[:10]}


def clustering(cfg: dict, gold, out) -> dict:
    """KMeans sur le profil hebdomadaire du marché : une colonne = variation de chaque catégorie."""
    wide = gold.groupBy("week").pivot("category").agg(F.first("var_week")).dropna()
    cats = [c for c in wide.columns if c != "week"]
    stages = [VectorAssembler(inputCols=cats, outputCol="raw"),
              StandardScaler(inputCol="raw", outputCol="scaled", withMean=True),
              KMeans(featuresCol="scaled", predictionCol="regime", k=cfg["ml"]["kmeans"]["k"], seed=cfg["ml"]["seed"])]
    out_df = Pipeline(stages=stages).fit(wide).transform(wide)
    out_df.select("week", "regime", *cats).write.mode("overwrite").parquet(str(out / "clusters"))
    profile = out_df.groupBy("regime").agg(F.count("*").alias("weeks"), *[F.avg(c).alias(c) for c in cats]).orderBy("regime")
    return {"categories": cats, "regimes": [r.asDict() for r in profile.collect()]}


def main() -> None:
    cfg = load_config()
    spark = get_spark(cfg)
    gold = (spark.read.parquet(str(path_of(cfg, "gold")))
            .filter(~F.col("category").isin(cfg["ml"]["exclude_categories"])))
    target = cfg["features"]["target"]
    gold = gold.dropna(subset=[c for c in gold.columns if c != target])   # exige toutes les variables
    out = path_of(cfg, "results")
    out.mkdir(parents=True, exist_ok=True)

    metrics = {"regression": regression(cfg, gold, out), "clustering": clustering(cfg, gold, out)}
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    for name, s in metrics["regression"]["models"].items():
        print(f"{name:28s} RMSE={s['rmse']:.3f} MAE={s['mae']:.3f} R2={s['r2']:.3f} sens={s['directional_acc']:.2%}")


if __name__ == "__main__":
    main()
