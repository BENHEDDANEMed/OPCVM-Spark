"""Étape 4 - Prétraitement et variables avec Spark SQL : bronze -> silver (propre) -> gold (features).

Les fenêtres (LAG / AVG / LEAD) sont écrites en SQL ; les listes de retards et de fenêtres
viennent de config.yaml.
"""
from common import get_spark, load_config, path_of


def build_gold_sql(cfg: dict) -> str:
    """Requête SQL des features : retards et moyennes glissantes des variables de config.features.lagged,
    flux net en % de l'actif, calendrier ; cible = variation de la semaine suivante."""
    f = cfg["features"]
    w = "PARTITION BY category ORDER BY week"
    cols = []
    for v in f["lagged"]:
        cols += [f"LAG({v}, {k}) OVER ({w}) AS {v}_lag{k}" for k in f["lags"]]
        cols += [f"AVG({v}) OVER ({w} ROWS BETWEEN {n - 1} PRECEDING AND CURRENT ROW) AS {v}_avg{n}"
                 for n in f["rolling_windows"]]
    cols.append(f"LEAD(var_week, 1) OVER ({w}) AS {f['target']}")
    return f"""
        SELECT week, category, n_funds, net_assets, LN(net_assets) AS log_net_assets,
               share_pct, var_week, var_month, var_year, index_level, index_var_week,
               net_flow_pct, subscriptions / net_assets * 100 AS subscriptions_pct,
               DATEDIFF(week, LAG(week) OVER ({w})) AS gap_days,
               MONTH(week) AS month, DATEDIFF(LAST_DAY(week), week) AS days_to_month_end,   -- calendrier connu à l'avance
               {', '.join(cols)}
        FROM silver"""


def build_gold(spark, cfg: dict, bronze):
    """bronze (DataFrame) -> gold (DataFrame de features). Réutilisé par le pipeline et par le flux live."""
    ex = cfg["extraction"]
    columns = ", ".join(ex["columns"][1:] + ex["extra_columns"])
    bronze.createOrReplaceTempView("bronze")
    # silver : une seule ligne par (semaine, catégorie), valeurs manquantes retirées
    spark.sql(f"""
        SELECT week, category, {columns}, (subscriptions - redemptions) / net_assets * 100 AS net_flow_pct
        FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY week, category ORDER BY net_assets DESC) AS rn
              FROM bronze WHERE net_assets > 0 AND var_week IS NOT NULL)
        WHERE rn = 1""").createOrReplaceTempView("silver")

    # gold : on retire les premières semaines (retards de var_week incomplets) mais on garde la dernière
    # semaine, dont la cible est inconnue : c'est elle qu'on prévoit. Les valeurs manquantes des indices et
    # des flux (ex. Contractuel n'a pas d'indice) restent NULL : train.py décide quoi en faire.
    gold = spark.sql(build_gold_sql(cfg))
    required = [c for c in gold.columns if c.startswith("var_week_") and c != cfg["features"]["target"]]
    return gold.dropna(subset=required)


def main() -> None:
    cfg = load_config()
    spark = get_spark(cfg)
    gold = build_gold(spark, cfg, spark.read.parquet(str(path_of(cfg, "bronze"))))
    gold.write.mode("overwrite").parquet(str(path_of(cfg, "gold")))

    n, weeks = gold.count(), gold.select("week").distinct().count()
    print(f"gold : {n} lignes, {weeks} semaines -> {path_of(cfg, 'gold')}")
    spark.sql("SELECT COUNT(*) AS silver_rows, MIN(week) AS first, MAX(week) AS last FROM silver").show()


if __name__ == "__main__":
    main()
