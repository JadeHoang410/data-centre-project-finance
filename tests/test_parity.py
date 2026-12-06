"""Check that the Excel workbook and the Python model give the same answers.

For each scenario: write the inputs into a copy of the workbook, recalculate it in
LibreOffice (headless), read the results back and compare with model/dc_model.py.
Usage: python3 tests/test_parity.py   (needs LibreOffice: soffice)
"""
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
import dc_model as m  # noqa: E402

WB = ROOT / "model" / "Data_Centre_Project_Finance_Model.xlsx"
SCENARIOS = {
    "base case": m.Inputs(),
    "low rent, poor PUE, slow letting": replace(m.Inputs(), rent_gbp_kw_month=115, pue_actual=1.45,
                                                occ_y3=0.55, occ_y4=0.80, occ_stab=0.88),
    "loan-to-cost binds": replace(m.Inputs(), max_ltc=0.50, interest_rate=0.065, exit_yield=0.08),
}
CHECKS = [  # (sheet, cell, python key, tolerance)
    ("Debt Sizing", "C15", "debt", 1e-6),
    ("Sources & Uses", "C10", "total_uses", 1e-6),
    ("Returns", "C14", "equity_irr", 1e-6),
    ("Returns", "C15", "project_irr", 1e-6),
    ("Returns", "C16", "equity_npv", 1e-6),
    ("Returns", "C17", "equity_multiple", 1e-6),
    ("Debt Schedule", "C13", "min_dscr", 1e-6),
]


def input_cells(ws):
    """Map defined-name input -> cell on the Assumptions sheet."""
    cells = {}
    for nm, dn in ws.parent.defined_names.items():
        dest = list(dn.destinations)
        if dest and dest[0][0] == "Assumptions":
            cells[nm] = dest[0][1].replace("$", "")
    return cells


def recalc(path, outdir):
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir",
                    str(outdir), str(path)], check=True, capture_output=True, timeout=180)
    return load_workbook(Path(outdir) / path.name, data_only=True)


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for label, inputs in SCENARIOS.items():
            src = tmp / "in" / WB.name
            src.parent.mkdir(exist_ok=True)
            shutil.copy(WB, src)
            wb = load_workbook(src)
            ws = wb["Assumptions"]
            for nm, cell in input_cells(ws).items():
                ws[cell] = getattr(inputs, nm)
            wb.save(src)
            out = tmp / "out"
            out.mkdir(exist_ok=True)
            calc = recalc(src, out)
            py = m.run(inputs)
            print(f"\n{label}: binding test {py['binding_test']}")
            for sheet, cell, key, tol in CHECKS:
                xl = calc[sheet][cell].value
                ok = abs(xl - py[key]) <= tol * max(1, abs(py[key]))
                failures += not ok
                print(f"  {'OK ' if ok else 'BAD'} {key:16s} Excel {xl:12.6f}  Python {py[key]:12.6f}")
            bad = [calc["Checks"][f"C{i}"].value for i in range(3, 12)
                   if calc["Checks"][f"C{i}"].value not in ("OK", "CHECK")]
            if bad:
                failures += 1
                print("  BAD workbook checks:", bad)
    print("\nAll checks passed" if not failures else f"\n{failures} failures")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
