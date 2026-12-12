"""Étape 2 - Extraction : un fichier Excel hebdomadaire -> un petit CSV propre (une ligne par catégorie).

Chaque fichier contient plusieurs tableaux ; on en extrait trois :
  1. Actif net par catégorie        (nombre de fonds, montant, variations)
  2. Indices de performance         (niveau et variation hebdomadaire de l'indice de la catégorie)
  3. Souscriptions et rachats       (flux de la semaine par catégorie)

Pandas n'est utilisé que pour lire les anciens .xls (Spark ne sait pas les lire).
Tout le traitement analytique est ensuite fait par Spark.
"""
import argparse
import re
from datetime import date

import pandas as pd

from common import load_config, path_of


def file_date(name: str, regex: str) -> date | None:
    """Date de la semaine, lue dans le nom du fichier (jj mm aaaa, séparateurs variables)."""
    m = re.search(regex, name)
    if not m:
        return None
    d, mth, y = map(int, m.groups())
    y += 2000 if y < 100 else 0                      # jjmmaa -> jjmmaaaa
    try:
        return date(y, mth, d)
    except ValueError:
        return None


def clean_name(x) -> str:
    """« Actions2 » -> « Actions » (les chiffres en fin de nom sont des renvois de bas de page)."""
    return re.sub(r"\d+$", "", str(x).strip()).strip()


def load_sheet(path) -> pd.DataFrame:
    """Première feuille sans lignes ni colonnes vides, index de lignes 0..n."""
    sheet = pd.read_excel(path, sheet_name=0, header=None).dropna(how="all").dropna(axis=1, how="all")
    return sheet.reset_index(drop=True)


def find_marker(sheet: pd.DataFrame, marker: str) -> tuple[int, int]:
    """(ligne, position de colonne) de la cellule qui commence par `marker` (insensible à la casse)."""
    hit = sheet.astype(str).apply(lambda s: s.str.strip().str.lower().str.startswith(marker.lower()))
    col = hit.any().idxmax()
    return hit[col].idxmax(), sheet.columns.get_loc(col)


def read_table(sheet: pd.DataFrame, marker: str, ncols: int) -> pd.DataFrame:
    """Lignes numériques qui suivent le titre du bloc, jusqu'à la première ligne non numérique."""
    r, c = find_marker(sheet, marker)
    body = sheet.iloc[r + 1:, c: c + ncols]
    numeric = body.iloc[:, 1].apply(pd.to_numeric, errors="coerce").notna()
    first = numeric.idxmax()                                  # saute titre, « Variation (%) » et en-tête
    after = numeric.loc[first:]
    stop = after[~after]
    end = stop.index[0] if len(stop) else body.index[-1] + 1
    rows = body.loc[first: end - 1].copy()
    rows.iloc[:, 0] = rows.iloc[:, 0].map(clean_name)
    rows.iloc[:, 1:] = rows.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    return rows


def read_flows(sheet: pd.DataFrame, marker: str) -> pd.DataFrame:
    """Souscriptions et rachats : l'en-tête donne les catégories (leur ordre varie selon les fichiers)."""
    r, c = find_marker(sheet, marker)
    block = sheet.iloc[r + 1: r + 5, c:]
    label = block.iloc[:, 0].astype(str).str.strip().str.lower()
    names = [clean_name(x) for x in block[label == "catégorie"].iloc[0].iloc[1:]]
    out = {}
    for text, col in (("volume de souscriptions", "subscriptions"), ("volume de rachats", "redemptions")):
        row = block[label == text].iloc[0].iloc[1:]
        out[col] = pd.to_numeric(pd.Series(row.values, index=names), errors="coerce")
    return pd.DataFrame(out).rename_axis("category").reset_index()


def read_week(path, cfg: dict) -> pd.DataFrame:
    """Une ligne par catégorie : actif net + indice + flux. Un bloc secondaire absent donne des NaN."""
    ex, mk = cfg["extraction"], cfg["extraction"]["markers"]
    sheet = load_sheet(path)

    main = read_table(sheet, mk["assets"], len(ex["columns"]))
    main.columns = ex["columns"]
    main = main[main["category"].str.lower() != ex["total_label"]]

    idx_cols = ["category", "index_level", "index_var_week"]
    try:
        idx = read_table(sheet, mk["index"], 3)
        idx.columns = idx_cols
    except Exception:
        idx = pd.DataFrame(columns=idx_cols)
    try:
        flows = read_flows(sheet, mk["flows"])
    except Exception:
        flows = pd.DataFrame(columns=["category", "subscriptions", "redemptions"])

    df = main.merge(idx, on="category", how="left").merge(flows, on="category", how="left")
    return df[ex["columns"] + ex["extra_columns"]]


def run(cfg: dict, force: bool = False) -> int:
    """Extrait les fichiers dont la semaine n'a pas encore de CSV (force=True : tout refaire)."""
    raw, out = path_of(cfg, "raw"), path_of(cfg, "staging")
    out.mkdir(parents=True, exist_ok=True)
    ok, skipped = 0, []
    for f in sorted(raw.iterdir()):
        d = file_date(f.name, cfg["extraction"]["date_regex"])
        if d and not force and (out / f"{d.isoformat()}.csv").exists():
            continue
        try:
            df = read_week(f, cfg)
            if d is None or df.empty:
                raise ValueError("date ou tableau introuvable")
        except Exception as e:
            skipped.append(f"{f.name}: {e}")
            continue
        df.insert(0, "week", d.isoformat())
        df.to_csv(out / f"{d.isoformat()}.csv", index=False)   # même semaine en double -> écrasé
        ok += 1
    print(f"{ok} fichiers lus, {len(list(out.glob('*.csv')))} semaines dans {out} ; {len(skipped)} ignorés")
    for s in skipped:
        print("  -", s)
    return ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="refaire aussi les semaines déjà extraites")
    run(load_config(), ap.parse_args().force)


if __name__ == "__main__":
    main()
