#!/usr/bin/env bash
# Rebuild everything from the SEC data to the one-pager. Needs Python 3, LibreOffice (soffice) and Playwright.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f data/raw/CIK0001297996.json ] || python3 scripts/download_sec.py
python3 sql/build_peer_db.py
python3 sql/run_queries.py > /dev/null
python3 analysis/monte_carlo_ml.py > /dev/null
(cd model && python3 make_workbook.py)
# Recalculate in LibreOffice so the saved workbook carries computed values
tmp=$(mktemp -d)
soffice --headless --calc --convert-to xlsx --outdir "$tmp" model/Data_Centre_Project_Finance_Model.xlsx > /dev/null
cp "$tmp/Data_Centre_Project_Finance_Model.xlsx" model/
python3 analysis/one_pager.py
python3 tests/test_parity.py
