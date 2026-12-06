"""Build the Excel workbook with the Sensitivity, Risk and Peer Calibration sheets filled in.

Run after analysis/monte_carlo_ml.py and sql/run_queries.py.
"""
import json
from pathlib import Path

import pandas as pd

import build_excel

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"

sens = pd.read_csv(OUT / "sensitivity_rent_occupancy.csv")
sens_rows = [["Long-run letting \\ Rent (GBP/kW/month)"] + [c.replace("rent_", "") for c in sens.columns[1:]]]
for _, r in sens.iterrows():
    sens_rows.append([f"{r['long_run_letting']:.0%}"] + [f"{v:.1%}" for v in r.values[1:]])
torn = pd.read_csv(OUT / "tornado.csv")
sens_rows += [[], ["One input at a time (low / high end of its range)", "Low value", "High value",
                   "IRR at low", "IRR at high", "Swing (points)"]]
for _, r in torn.iterrows():
    sens_rows.append([r["input"], r["low_value"], r["high_value"], f"{r['irr_at_low']:.1%}",
                      f"{r['irr_at_high']:.1%}", round(r["swing"] * 100, 1)])

s = json.loads((OUT / "summary.json").read_text())
mc, ml = s["monte_carlo"], s["ml"]
risk_rows = [
    ["Measure", "Value"],
    ["Runs", mc["runs"]],
    ["Equity IRR, 5th percentile", f"{mc['irr_p5']:.1%}"],
    ["Equity IRR, median", f"{mc['irr_p50']:.1%}"],
    ["Equity IRR, 95th percentile", f"{mc['irr_p95']:.1%}"],
    ["Chance equity IRR is below the 12% hurdle", f"{mc['p_below_hurdle']:.0%}"],
    ["Chance the lowest DSCR falls below 1.10x (lock-up)", f"{mc['p_min_dscr_below_lock_up']:.0%}"],
    ["Chance the lowest DSCR falls below 1.00x", f"{mc['p_min_dscr_below_1x']:.0%}"],
    ["...of which in year 3 (first operating year)", f"{mc['p_year3_below_1x']:.0%}"],
    ["...in years 4-17", f"{mc['p_after_year3_below_1x']:.0%}"],
    [],
    ["Driver ranking (linear regression, standardised inputs)", "IRR change per 1 s.d. (points)", "Share of effect"],
] + [[d["input"], round(d["irr_change_per_1sd"] * 100, 2), f"{d['share_of_effect']:.0%}"] for d in ml["ranking"]] + [
    [],
    ["Test R-squared (2,000 runs not used in training)", round(ml["test_r2"], 3)],
    ["Test mean absolute error (IRR points)", round(ml["test_mae"] * 100, 2)],
    ["Baseline error, always predicting the average (IRR points)", round(ml["baseline_mae"] * 100, 2)],
]

peer = pd.read_csv(OUT / "sql" / "query_5.csv")
peer_rows = [["Company", "Avg EBITDA margin %", "Avg EBITDA yield on cost %", "Avg interest cover x"]]
peer_rows += peer.values.tolist()
peer_rows += [[], ["This model, year 5", f"{s['base']['stab_ebitda_margin']*100:.1f}",
                   f"{s['base']['stab_yield_on_cost']*100:.1f}", ""],
              [], ["Margins include power recharged to customers in revenue, as in the model."]]

build_excel.main(sensitivity_rows=sens_rows, peer_rows=peer_rows)
wb_path = build_excel.OUT
from openpyxl import load_workbook
wb = load_workbook(wb_path)
build_excel.build_values_sheet(wb, "Risk (Monte Carlo)",
    "10,000 futures with the loan fixed at the base case. Values computed by analysis/monte_carlo_ml.py.",
    risk_rows)
order = ["Assumptions", "Sources & Uses", "Cash Flow", "Debt Sizing", "Debt Schedule", "Returns",
         "Sensitivity", "Risk (Monte Carlo)", "Peer Calibration", "Checks"]
wb._sheets = [wb[n] for n in order]
wb.save(wb_path)
print("Workbook complete")
