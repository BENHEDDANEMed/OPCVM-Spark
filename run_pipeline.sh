#!/usr/bin/env bash
# Pipeline complet : collecte -> extraction -> streaming -> Spark SQL -> MLlib -> export Power BI
set -e
export PYTHONUTF8=1
[ "$1" = "--skip-download" ] || python src/collect.py
python src/extract.py
python src/feeder.py
python src/streaming.py
python src/transform.py
python src/train.py
python src/export.py
