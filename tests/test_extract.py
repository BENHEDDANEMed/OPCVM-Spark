"""Tests rapides (pytest) : dates des noms de fichiers et structure des CSV extraits."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from common import load_config  # noqa: E402
from extract import file_date  # noqa: E402

CFG = load_config()
REGEX = CFG["extraction"]["date_regex"]


def test_file_date_variants():
    assert file_date("STAT_OPCVM_HEBDO 08  04 2016 .xlsx", REGEX) == date(2016, 4, 8)
    assert file_date("stat_opcvm_hebdo_ammc-11.07.2025.xls", REGEX) == date(2025, 7, 11)
    assert file_date("STAT_OPCVM_HEBDO_AMMC_120822.xls", REGEX) == date(2022, 8, 12)
    assert file_date("STAT_OPCVM_HEBDO_AMMC.xls", REGEX) is None


def test_staging_csv_schema():
    files = sorted((Path(__file__).resolve().parent.parent / CFG["paths"]["staging"]).glob("*.csv"))
    assert files, "lancer src/extract.py d'abord"
    header = files[0].read_text(encoding="utf-8").splitlines()[0].split(",")
    assert header == ["week"] + CFG["extraction"]["columns"]
