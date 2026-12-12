"""Étape 1 - Collecte : télécharge les fichiers hebdomadaires OPCVM depuis data.gov.ma (API CKAN).

Source : https://data.gov.ma/data/fr/dataset/stat-hebdo-opcvm-<année> (licence ODbL).
Les ZIP éventuels sont décompressés ; seuls les .xls/.xlsx sont conservés.
"""
import io
import zipfile

import requests

from common import load_config, path_of

EXCEL = (".xls", ".xlsx")


def list_resources(cfg: dict, year: int) -> list[dict]:
    """Ressources (fichiers) de la fiche d'une année."""
    p = cfg["portal"]
    url = f"{p['api']}/package_show"
    r = requests.get(url, params={"id": p["dataset_pattern"].format(year=year)},
                     headers={"User-Agent": p["user_agent"]}, timeout=60)
    r.raise_for_status()
    return r.json()["result"]["resources"]


def save(content: bytes, name: str, out) -> int:
    """Écrit un fichier Excel, ou les Excel d'un ZIP. Retourne le nombre de fichiers écrits."""
    if name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            members = [m for m in z.namelist() if m.lower().endswith(EXCEL)]
            for m in members:
                (out / m.rsplit("/", 1)[-1]).write_bytes(z.read(m))
            return len(members)
    if name.lower().endswith(EXCEL):
        (out / name).write_bytes(content)
        return 1
    return 0


def run(cfg: dict, years: list[int]) -> int:
    """Télécharge les fichiers des années données (ceux déjà présents sont ignorés). Retourne le total."""
    out = path_of(cfg, "raw")
    out.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": cfg["portal"]["user_agent"]}
    total = 0
    for year in years:
        n = 0
        for res in list_resources(cfg, year):
            name = res["url"].rsplit("/", 1)[-1]
            if (out / name).exists():  # reprise : on ne retélécharge pas
                n += 1
                continue
            try:
                n += save(requests.get(res["url"], headers=headers, timeout=120).content, name, out)
            except Exception as e:  # une ressource cassée ne doit pas bloquer les autres
                print(f"  ! {name}: {e}")
        print(f"{year}: {n} fichiers")
        total += n
    print(f"Total : {total} fichiers dans {out}")
    return total


def main() -> None:
    cfg = load_config()
    run(cfg, cfg["portal"]["years"])


if __name__ == "__main__":
    main()
