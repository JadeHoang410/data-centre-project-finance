"""Run sql/calibration_queries.sql against data/peers.db and save each result as CSV.

Usage: python3 sql/run_queries.py   (no sqlite3 command-line tool needed)
"""
import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "sql"
OUT.mkdir(parents=True, exist_ok=True)

con = sqlite3.connect(ROOT / "data" / "peers.db")
text = (ROOT / "sql" / "calibration_queries.sql").read_text()
for block in text.split(";"):
    lines = block.strip().splitlines()
    title = next((l[3:].strip() for l in lines if l.startswith("-- ") and l[3:4].isdigit()), None)
    query = "\n".join(l for l in lines if not l.strip().startswith("--")).strip()
    if not query:
        continue
    cur = con.execute(query)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    num = title.split(".")[0] if title else "q"
    with open(OUT / f"query_{num}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    print(f"\n{title}")
    print(" | ".join(cols))
    for r in rows:
        print(" | ".join(str(x) for x in r))
