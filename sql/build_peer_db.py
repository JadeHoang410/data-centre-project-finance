"""Load annual SEC XBRL figures for listed data-centre owners into SQLite.

Input:  data/raw/CIK*.json (SEC company facts; download with scripts/download_sec.py)
Output: data/peers.db with tables concept_map, facts and view v_peer_metrics

Only SEC "frame" values are kept (CY2024 for flows, CY2024Q4I for year-end balances).
SEC assigns one frame per period, so this removes duplicates from restated filings.
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "peers.db"

COMPANIES = {
    "0001297996": "Digital Realty",
    "0001101239": "Equinix",
}

# metric -> concepts to try, in order (each company tags slightly differently)
CONCEPTS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"],
    "operating_income": ["OperatingIncomeLoss"],
    "d_and_a": ["DepreciationAndAmortization", "DepreciationDepletionAndAmortization"],
    "interest": ["InterestExpense", "InterestExpenseNonoperating"],
    "dev_capex": ["PaymentsToDevelopRealEstateAssets", "PaymentsToAcquireProductiveAssets"],
    "gross_real_estate": ["PropertyPlantAndEquipmentGross", "RealEstateGrossAtCarryingValue"],
}
INSTANT = {"gross_real_estate"}

VIEW = """
CREATE VIEW v_peer_metrics AS
SELECT
    company,
    year,
    MAX(CASE WHEN metric = 'revenue' THEN value END)          AS revenue,
    MAX(CASE WHEN metric = 'operating_income' THEN value END) AS operating_income,
    MAX(CASE WHEN metric = 'd_and_a' THEN value END)          AS d_and_a,
    MAX(CASE WHEN metric = 'interest' THEN value END)         AS interest,
    MAX(CASE WHEN metric = 'dev_capex' THEN value END)        AS dev_capex,
    MAX(CASE WHEN metric = 'gross_real_estate' THEN value END) AS gross_real_estate
FROM facts
GROUP BY company, year;
"""


def frame_value(units, year, instant):
    want = f"CY{year}Q4I" if instant else f"CY{year}"
    for row in units:
        if row.get("frame") == want:
            return row["val"], row.get("form"), row.get("filed")
    return None


def main():
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE concept_map (company TEXT, metric TEXT, concept TEXT)")
    con.execute("""CREATE TABLE facts (
        company TEXT, metric TEXT, year INTEGER, value REAL,
        concept TEXT, form TEXT, filed TEXT,
        PRIMARY KEY (company, metric, year))""")
    for cik, name in COMPANIES.items():
        gaap = json.loads((RAW / f"CIK{cik}.json").read_text())["facts"]["us-gaap"]
        for metric, concepts in CONCEPTS.items():
            for year in range(2019, 2026):
                for concept in concepts:
                    if concept not in gaap:
                        continue
                    hit = frame_value(gaap[concept]["units"].get("USD", []), year, metric in INSTANT)
                    if hit:
                        val, form, filed = hit
                        con.execute("INSERT INTO facts VALUES (?,?,?,?,?,?,?)",
                                    (name, metric, year, val / 1e6, concept, form, filed))
                        con.execute("INSERT INTO concept_map VALUES (?,?,?)", (name, metric, concept))
                        break
    con.execute("DELETE FROM concept_map WHERE rowid NOT IN "
                "(SELECT MIN(rowid) FROM concept_map GROUP BY company, metric, concept)")
    con.execute(VIEW)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    con.close()
    print(f"Loaded {n} company-metric-years into {DB.name} (USD millions)")


if __name__ == "__main__":
    main()
