"""Simule l'arrivée des données : dépose les CSV hebdomadaires dans le dossier surveillé par Spark.

  python src/feeder.py          -> dépose toutes les semaines d'un coup (pipeline complet)
  python src/feeder.py --live   -> rejoue les dernières semaines, une par seconde (démo temps réel)
"""
import argparse
import shutil
import time

from common import load_config, path_of


def run(cfg: dict, live: bool) -> None:
    files = sorted(path_of(cfg, "staging").glob("*.csv"))
    dest = path_of(cfg, "live_in" if live else "stream_in")
    dest.mkdir(parents=True, exist_ok=True)
    if live:
        files = files[-cfg["streaming"]["demo_weeks"]:]

    for f in files:
        if not (dest / f.name).exists():
            shutil.copy(f, dest / f.name)
            if live:
                time.sleep(cfg["streaming"]["feeder_delay_seconds"])
    print(f"{len(files)} semaines déposées dans {dest}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    run(load_config(), ap.parse_args().live)


if __name__ == "__main__":
    main()
