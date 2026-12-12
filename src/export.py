"""Étape 7 - Export pour Power BI : cinq CSV propres, chargés tels quels par Power BI Desktop.

  python src/export.py

Pas de Spark ici : les tables Parquet et metrics.json sont déjà le résultat du pipeline.
"""
import json

import pandas as pd

from common import load_config, path_of

HISTORY_COLUMNS = ["week", "category", "n_funds", "net_assets", "share_pct", "var_week", "var_month", "var_year",
                   "index_level", "index_var_week", "net_flow_pct"]


def main() -> None:
    cfg = load_config()
    results, out = path_of(cfg, "results"), path_of(cfg, "powerbi")
    out.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((results / "metrics.json").read_text(encoding="utf-8"))["regression"]

    gold = pd.read_parquet(path_of(cfg, "gold"))
    predictions = pd.read_parquet(results / "predictions")
    predictions["error"] = predictions["predicted"] - predictions["actual"]
    tables = {
        "historique": gold[HISTORY_COLUMNS],
        "predictions": predictions[["week", "category", "actual", "predicted", "error", "split"]],
        "regimes": pd.read_parquet(results / "clusters"),
        "modeles": pd.DataFrame(metrics["models"]).T.rename_axis("modele").reset_index(),
        "importances": pd.DataFrame(metrics["importances"], columns=["variable", "importance"]),
    }
    for name, df in tables.items():
        df.sort_values(df.columns[0] if name != "modeles" else "rmse").to_csv(out / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"{name}.csv : {len(df)} lignes")


if __name__ == "__main__":
    main()
