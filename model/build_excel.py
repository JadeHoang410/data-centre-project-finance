"""Build model/Data_Centre_Project_Finance_Model.xlsx with live Excel formulas.

Every calculation in the workbook is a formula that points at the blue input cells on the
Assumptions sheet, so a reviewer can change any input and watch the model update.
The Sensitivity and Peer Calibration sheets hold values computed by Python (labelled).
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName

import dc_model as m

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "model" / "Data_Centre_Project_Finance_Model.xlsx"

BLUE = Font(color="1F4E9E")
BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEAD_FILL = PatternFill("solid", fgColor="E8EDF5")
INPUT_FILL = PatternFill("solid", fgColor="FFF8E1")
THIN = Side(style="thin", color="BBBBBB")
TOP = Border(top=THIN)

COLS = [chr(c) for c in range(ord("C"), ord("T") + 1)]   # C..T = years 1..18
YCOL = {y: COLS[y - 1] for y in range(1, 19)}

ASSUMPTIONS = [
    # (name, label, value, format, source)
    ("SIZE AND BUILD COST", None, None, None, None),
    ("capacity_mw", "IT capacity (MW)", 20, "0.0", "Assumption: a typical single London build. CBRE quotes pricing for 20MW+ deals"),
    ("capex_usd_per_w", "Construction cost (US$ per watt)", 12.0, "0.00", "Turner & Townsend Data Centre Construction Cost Index 2025-2026: London US$12.0/W"),
    ("gbp_usd", "GBP/USD exchange rate", 1.30, "0.00", "Market rate, early December 2026 (about 1.30)"),
    ("soft_cost_pct", "Land, design, fees and grid (% of construction)", 0.10, "0.0%", "Assumption"),
    ("capex_split_y1", "Share of cost spent in year 1", 0.50, "0%", "Assumption: two-year build, spent evenly"),
    ("REVENUE", None, None, None, None),
    ("rent_gbp_kw_month", "Rent (GBP per kW per month)", 130, "0", "CBRE European Data Centres Q1 2026: 20MW+ London up to GBP145/kW/month; base set below the top"),
    ("rent_escalation", "Annual rent indexation", 0.025, "0.0%", "Assumption"),
    ("occ_y3", "Leased share of capacity, year 3", 0.70, "0%", "Assumption: phased pre-let; CBRE says most new London space is let before delivery"),
    ("occ_y4", "Leased share of capacity, year 4", 0.90, "0%", "Assumption"),
    ("occ_stab", "Leased share of capacity, year 5 onward", 0.95, "0%", "Assumption"),
    ("POWER (PASSED THROUGH TO TENANTS)", None, None, None, None),
    ("utilisation", "Share of leased kW tenants actually draw", 0.70, "0%", "Assumption"),
    ("pue_contracted", "PUE tenants pay for (contract)", 1.30, "0.00", "Assumption"),
    ("pue_actual", "PUE the building achieves", 1.35, "0.00", "Assumption for a new build; Uptime Institute 2026 survey average is 1.52 across all sites"),
    ("power_gbp_kwh", "Electricity price (GBP per kWh)", 0.18, "0.000", "DESNZ Quarterly Energy Prices: manufacturing 17.5p/kWh, Q1 2026"),
    ("power_growth", "Electricity price growth", 0.025, "0.0%", "Assumption"),
    ("OPERATING COSTS", None, None, None, None),
    ("opex_gbp_m_per_mw", "Non-power opex (GBP m per MW per year)", 0.30, "0.00", "Calibrated: stabilised EBITDA margin lands near listed peers (Peer Calibration sheet)"),
    ("opex_growth", "Opex growth", 0.025, "0.0%", "Assumption"),
    ("maint_capex_pct", "Maintenance capex (% of construction cost per year)", 0.01, "0.0%", "Assumption"),
    ("TAX", None, None, None, None),
    ("tax_rate", "Corporation tax rate", 0.25, "0%", "UK main rate"),
    ("tax_life_years", "Tax depreciation life (years, straight line)", 20, "0", "Simplification of UK capital allowances"),
    ("DEBT", None, None, None, None),
    ("interest_rate", "All-in fixed interest rate", 0.0725, "0.00%", "15-year SONIA swap about 5.0% (Sep 2026) plus 2.25% margin (margin is an assumption)"),
    ("target_dscr", "Target DSCR for sizing", 1.30, "0.00x", "Lender practice: covenants around 1.25x (BCLP); 1.30x sizing used in recent deals"),
    ("max_ltc", "Maximum loan to cost", 0.70, "0%", "Assumption"),
    ("min_debt_yield", "Minimum debt yield (stabilised EBITDA / loan)", 0.10, "0.0%", "Assumption"),
    ("arrangement_fee", "Arrangement fee (% of loan)", 0.015, "0.0%", "Assumption"),
    ("idc_factor", "Interest during construction factor", 0.50, "0.00", "Simplification: loan drawn mostly in year 2, so on average half a year of interest"),
    ("EXIT AND RETURNS", None, None, None, None),
    ("exit_yield", "Exit yield on next year's EBITDA", 0.075, "0.0%", "Assumption, above stabilised data-centre yields to allow for a 15-year-old building"),
    ("cost_of_sale", "Cost of sale", 0.015, "0.0%", "Assumption"),
    ("equity_hurdle", "Equity discount rate (for NPV)", 0.12, "0.0%", "Assumption: typical target for developing core-plus infrastructure"),
]


def name(wb, nm, sheet, cell):
    col = "".join(c for c in cell if c.isalpha())
    row = "".join(c for c in cell if c.isdigit())
    wb.defined_names[nm] = DefinedName(nm, attr_text=f"'{sheet}'!${col}${row}")


def header(ws, row, years=range(1, 19)):
    ws.cell(row=row, column=2, value="Year").font = BOLD
    for y in years:
        c = ws[f"{YCOL[y]}{row}"]
        c.value = y
        c.font = BOLD
        c.fill = HEAD_FILL
        c.alignment = Alignment(horizontal="center")


def build_assumptions(wb):
    ws = wb.active
    ws.title = "Assumptions"
    ws["B1"] = "Data-centre project finance model: assumptions"
    ws["B1"].font = TITLE
    ws["B2"] = "Blue cells on a cream background are inputs. Change them and every sheet updates. GBP millions unless stated."
    ws["B3"] = "Illustrative model of a hypothetical 20MW London data centre built from public benchmarks. Not a real project."
    r = 5
    ws.cell(row=r, column=2, value="Input").font = BOLD
    ws.cell(row=r, column=3, value="Value").font = BOLD
    ws.cell(row=r, column=4, value="Source or basis").font = BOLD
    for nm, label, val, fmt, src in ASSUMPTIONS:
        r += 1
        if label is None:
            r += 1
            ws.cell(row=r, column=2, value=nm).font = BOLD
            continue
        ws.cell(row=r, column=2, value=label)
        assert abs(getattr(m.Inputs(), nm) - val) < 1e-12, f"{nm} differs from dc_model.Inputs"
        c = ws.cell(row=r, column=3, value=val)
        c.font = BLUE
        c.fill = INPUT_FILL
        c.number_format = fmt
        ws.cell(row=r, column=4, value=src)
        name(wb, nm, "Assumptions", f"C{r}")
    ws.column_dimensions["B"].width = 50
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 110


def build_sources_uses(wb):
    ws = wb.create_sheet("Sources & Uses")
    ws["B1"] = "Sources & uses (GBP m)"
    ws["B1"].font = TITLE
    rows = [
        ("USES", None, None),
        ("Construction cost", "=capacity_mw*1000000*capex_usd_per_w/gbp_usd/1000000", "build_cost"),
        ("Land, design, fees and grid", "=build_cost*soft_cost_pct", "soft_cost"),
        ("Project cost before financing", "=build_cost+soft_cost", "project_cost"),
        ("Interest during construction", "=interest_rate*debt*idc_factor", "idc"),
        ("Arrangement fee", "=arrangement_fee*debt", "fee"),
        ("Total uses", "=project_cost+idc+fee", "total_uses"),
        ("SOURCES", None, None),
        ("Senior debt (from Debt Sizing)", "='Debt Sizing'!C15", "debt"),
        ("Equity", "=total_uses-debt", "equity"),
        ("Total sources", "=debt+equity", "total_sources"),
        ("Gearing (debt / total)", "=debt/total_sources", "gearing"),
        ("EQUITY TIMING (equity is spent before the loan is drawn)", None, None),
        ("Equity, year 1", "=MIN(equity,project_cost*capex_split_y1)", "equity_y1"),
        ("Equity, year 2", "=equity-equity_y1", "equity_y2"),
        ("Loan drawn, year 1", "=project_cost*capex_split_y1-equity_y1", None),
        ("Loan drawn, year 2", "=debt-(project_cost*capex_split_y1-equity_y1)", None),
        ("PER MW", None, None),
        ("Total uses per MW", "=total_uses/capacity_mw", None),
    ]
    r = 2
    for label, f, nm in rows:
        r += 1
        if f is None:
            r += 1
            ws.cell(row=r, column=2, value=label).font = BOLD
            continue
        ws.cell(row=r, column=2, value=label)
        c = ws.cell(row=r, column=3, value=f)
        c.number_format = "0.0%" if "Gearing" in label else "#,##0.0"
        if label.startswith("Total"):
            ws.cell(row=r, column=2).font = BOLD
            c.font = BOLD
            c.border = TOP
        if nm:
            name(wb, nm, "Sources & Uses", f"C{r}")
    ws.column_dimensions["B"].width = 55
    ws.column_dimensions["C"].width = 14


def build_cash_flow(wb):
    ws = wb.create_sheet("Cash Flow")
    ws["B1"] = "Operating cash flow (GBP m). Years 1-2 build, 3-17 operate; year 18 is used only for the exit value"
    ws["B1"].font = TITLE
    header(ws, 4)
    lines = [
        (5, "Phase", '=IF({c}4<=2,"Build",IF({c}4<=17,"Operate","Exit EBITDA"))', "@"),
        (6, "Years since opening", '=IF({c}4>=3,{c}4-3,"")', "0"),
        (7, "Leased share of capacity", "=IF({c}4<3,0,IF({c}4=3,occ_y3,IF({c}4=4,occ_y4,occ_stab)))", "0%"),
        (8, "Leased kW", "=capacity_mw*1000*{c}7", "#,##0"),
        (9, "Rent", "=IF({c}4<3,0,{c}8*rent_gbp_kw_month*12*(1+rent_escalation)^{c}6/1000000)", "#,##0.0"),
        (10, "Electricity price (GBP/kWh)", "=IF({c}4<3,0,power_gbp_kwh*(1+power_growth)^{c}6)", "0.000"),
        (11, "IT energy drawn (MWh)", "={c}8*utilisation*8760/1000", "#,##0"),
        (12, "Power recharged to tenants", "={c}11*1000*pue_contracted*{c}10/1000000", "#,##0.0"),
        (13, "Revenue", "={c}9+{c}12", "#,##0.0"),
        (14, "Power cost", "={c}11*1000*pue_actual*{c}10/1000000", "#,##0.0"),
        (15, "Non-power opex", "=IF({c}4<3,0,opex_gbp_m_per_mw*capacity_mw*(1+opex_growth)^{c}6)", "#,##0.0"),
        (16, "EBITDA", "={c}13-{c}14-{c}15", "#,##0.0"),
        (17, "EBITDA margin", '=IF({c}13=0,"",{c}16/{c}13)', "0.0%"),
        (18, "Maintenance capex", "=IF(AND({c}4>=3,{c}4<=17),build_cost*maint_capex_pct,0)", "#,##0.0"),
        (19, "Tax depreciation", "=IF(AND({c}4>=3,{c}4<=17),project_cost/tax_life_years,0)", "#,##0.0"),
        (20, "Tax (before interest)", "=IF(AND({c}4>=3,{c}4<=17),MAX(0,{c}16-{c}19)*tax_rate,0)", "#,##0.0"),
        (21, "Cash flow available for debt service (CFADS)", "=IF(AND({c}4>=3,{c}4<=17),{c}16-{c}18-{c}20,0)", "#,##0.0"),
        (23, "Build spend", "=IF({c}4=1,project_cost*capex_split_y1,IF({c}4=2,project_cost*(1-capex_split_y1),0))", "#,##0.0"),
        (24, "Unlevered cash flow (before financing)", "=IF({c}4<=17,-{c}23+{c}21+IF({c}4=17,sale_net,0),\"\")", "#,##0.0"),
    ]
    for row, label, f, fmt in lines:
        ws.cell(row=row, column=2, value=label)
        if row in (13, 16, 21, 24):
            ws.cell(row=row, column=2).font = BOLD
        for y in range(1, 19):
            c = ws[f"{YCOL[y]}{row}"]
            c.value = f.format(c=YCOL[y])
            c.number_format = fmt
            if row in (13, 16, 21, 24):
                c.font = BOLD
                c.border = TOP
    ws.column_dimensions["B"].width = 46
    for col in COLS:
        ws.column_dimensions[col].width = 9.5
    ws.freeze_panes = "C5"


def build_debt_sizing(wb):
    ws = wb.create_sheet("Debt Sizing")
    ws["B1"] = "Debt sizing: three lender tests, the lowest loan wins (GBP m)"
    ws["B1"].font = TITLE
    rows = [
        (3, "DSCR TEST", None, None),
        (4, "Loan repaid in years 4-17, sculpted to CFADS / target DSCR (value at end of year 3)",
         "=NPV(interest_rate,'Cash Flow'!F21:S21)/target_dscr", "debt_sculpt"),
        (5, "Year 3 is interest-only: largest loan whose interest is covered at the target DSCR",
         "='Cash Flow'!E21/(target_dscr*interest_rate)", "debt_io"),
        (6, "Loan allowed by the DSCR test (lower of the two)", "=MIN(debt_sculpt,debt_io)", "test_dscr"),
        (8, "LOAN-TO-COST TEST", None, None),
        (9, "Maximum loan to cost x project cost", "=max_ltc*project_cost", "test_ltc"),
        (11, "DEBT YIELD TEST", None, None),
        (12, "Stabilised EBITDA (year 5) / minimum debt yield", "='Cash Flow'!G16/min_debt_yield", "test_dy"),
        (14, "RESULT", None, None),
        (15, "Loan amount (lowest of the three)", "=MIN(test_dscr,test_ltc,test_dy)", None),
        (16, "Binding test", '=IF(C15=test_dscr,"DSCR",IF(C15=test_ltc,"Loan to cost","Debt yield"))', None),
        (17, "Repayment scale (1.00 = repayments exactly at the target DSCR)", "=C15/debt_sculpt", "scale"),
    ]
    for row, label, f, nm in rows:
        ws.cell(row=row, column=2, value=label)
        if f is None:
            ws.cell(row=row, column=2).font = BOLD
            continue
        c = ws.cell(row=row, column=3, value=f)
        c.number_format = "0.000" if row == 17 else "#,##0.0"
        if row in (15, 16):
            ws.cell(row=row, column=2).font = BOLD
            c.font = BOLD
        if nm:
            name(wb, nm, "Debt Sizing", f"C{row}")
    ws.column_dimensions["B"].width = 88
    ws.column_dimensions["C"].width = 14


def build_debt_schedule(wb):
    ws = wb.create_sheet("Debt Schedule")
    ws["B1"] = "Debt schedule (GBP m): interest-only in year 3, then repaid from cash flow by year 17"
    ws["B1"].font = TITLE
    header(ws, 4, range(3, 18))
    for y in range(3, 18):
        c, prev = YCOL[y], YCOL[y - 1]
        cf = "'Cash Flow'!"
        ws[f"{c}5"] = "=debt" if y == 3 else f"={prev}9"
        ws[f"{c}6"] = f"={c}5*interest_rate"
        ws[f"{c}7"] = f"={c}6" if y == 3 else f"={cf}{c}21/target_dscr*scale"
        ws[f"{c}8"] = f"={c}7-{c}6"
        ws[f"{c}9"] = f"={c}5-{c}8"
        ws[f"{c}10"] = f"={cf}{c}21/{c}7"
        ws[f"{c}11"] = (f"=MAX(0,{cf}{c}16-{cf}{c}19)*tax_rate"
                        f"-MAX(0,{cf}{c}16-{cf}{c}19-{c}6)*tax_rate")
        for row in range(5, 12):
            ws[f"{c}{row}"].number_format = "0.00x" if row == 10 else "#,##0.0"
    labels = {5: "Opening balance", 6: "Interest", 7: "Debt service", 8: "Principal repaid",
              9: "Closing balance", 10: "DSCR (CFADS / debt service)", 11: "Tax saved because interest is deductible"}
    for row, label in labels.items():
        ws.cell(row=row, column=2, value=label)
    ws["B10"].font = BOLD
    ws["B13"] = "Minimum DSCR"
    ws["C13"] = "=MIN(E10:S10)"
    ws["C13"].number_format = "0.00x"
    ws["B14"] = "Average DSCR"
    ws["C14"] = "=AVERAGE(E10:S10)"
    ws["C14"].number_format = "0.00x"
    name(wb, "min_dscr", "Debt Schedule", "C13")
    ws.column_dimensions["B"].width = 42
    for col in COLS:
        ws.column_dimensions[col].width = 9.5
    ws.freeze_panes = "C5"


def build_returns(wb):
    ws = wb.create_sheet("Returns")
    ws["B1"] = "Returns (GBP m)"
    ws["B1"].font = TITLE
    header(ws, 4, range(1, 18))
    cf, ds = "'Cash Flow'!", "'Debt Schedule'!"
    for y in range(1, 18):
        c = YCOL[y]
        if y == 1:
            ws[f"{c}5"] = "=-equity_y1"
        elif y == 2:
            ws[f"{c}5"] = "=-equity_y2"
        else:
            extra = f"+sale_net-{ds}S9" if y == 17 else ""
            ws[f"{c}5"] = f"={cf}{c}21-{ds}{c}7+{ds}{c}11{extra}"
        ws[f"{c}6"] = f"={cf}{c}24"
        ws[f"{c}5"].number_format = ws[f"{c}6"].number_format = "#,##0.0"
    ws["B5"] = "Equity cash flow"
    ws["B5"].font = BOLD
    ws["B6"] = "Unlevered (project) cash flow"
    rows = [
        (9, "EXIT", None, None, None),
        (10, "Exit value (year 18 EBITDA / exit yield)", "='Cash Flow'!T16/exit_yield", "#,##0.0", "exit_value"),
        (11, "Net sale proceeds", "=exit_value*(1-cost_of_sale)", "#,##0.0", "sale_net"),
        (13, "RETURNS", None, None, None),
        (14, "Equity IRR", "=IRR(C5:S5)", "0.0%", "equity_irr"),
        (15, "Project IRR (before financing)", "=IRR(C6:S6)", "0.0%", "project_irr"),
        (16, "Equity NPV at the equity discount rate", "=NPV(equity_hurdle,C5:S5)", "#,##0.0", "equity_npv"),
        (17, "Equity multiple (cash returned / equity in)", '=SUMIF(C5:S5,">0")/equity', "0.00x", "equity_multiple"),
        (18, "Minimum DSCR", "=min_dscr", "0.00x", None),
        (19, "Stabilised EBITDA margin (year 5)", "='Cash Flow'!G17", "0.0%", None),
        (20, "Stabilised yield on cost (year 5 EBITDA / project cost)", "='Cash Flow'!G16/project_cost", "0.0%", None),
        (21, "Share of equity value from the sale (PV of sale / PV of all cash returned)",
         "=((sale_net-'Debt Schedule'!S9)/(1+equity_hurdle)^17)/SUMPRODUCT((C5:S5>0)*C5:S5/(1+equity_hurdle)^C4:S4)",
         "0%", None),
    ]
    for row, label, f, fmt, nm in rows:
        ws.cell(row=row, column=2, value=label)
        if f is None:
            ws.cell(row=row, column=2).font = BOLD
            continue
        c = ws.cell(row=row, column=3, value=f)
        c.number_format = fmt
        if row in (14, 16):
            ws.cell(row=row, column=2).font = BOLD
            c.font = BOLD
        if nm:
            name(wb, nm, "Returns", f"C{row}")
    ws.column_dimensions["B"].width = 70
    for col in COLS:
        ws.column_dimensions[col].width = 9.5


def build_checks(wb):
    ws = wb.create_sheet("Checks")
    ws["B1"] = "Model checks (all should read OK)"
    ws["B1"].font = TITLE
    checks = [
        ("Sources equal uses", '=IF(ABS(total_sources-total_uses)<0.001,"OK","ERROR")'),
        ("Loan fully repaid by year 17", "=IF(ABS('Debt Schedule'!S9)<0.001,\"OK\",\"ERROR\")"),
        ("Minimum DSCR at or above target", '=IF(min_dscr>=target_dscr-0.0001,"OK","ERROR")'),
        ("No year repays a negative amount", "=IF(MIN('Debt Schedule'!E8:S8)>=-0.001,\"OK\",\"ERROR\")"),
        ("Loan equals the lowest lender test", '=IF(ABS(debt-MIN(test_dscr,test_ltc,test_dy))<0.001,"OK","ERROR")'),
        ("Equity timing adds up", '=IF(ABS(equity_y1+equity_y2-equity)<0.001,"OK","ERROR")'),
        ("Build cost counted once (build spend = project cost)", "=IF(ABS(SUM('Cash Flow'!C23:D23)-project_cost)<0.001,\"OK\",\"ERROR\")"),
        ("No DSCR errors (#DIV/0!)", "=IF(ISERROR(SUM('Debt Schedule'!E10:S10)),\"ERROR\",\"OK\")"),
        ("Stabilised EBITDA margin within 5 points of listed peers (40.5% to 43.6%)",
         "=IF(AND('Cash Flow'!G17>=0.355,'Cash Flow'!G17<=0.486),\"OK\",\"CHECK\")"),
    ]
    for i, (label, f) in enumerate(checks, start=3):
        ws.cell(row=i, column=2, value=label)
        ws.cell(row=i, column=3, value=f).font = BOLD
    ws.column_dimensions["B"].width = 75


def build_values_sheet(wb, title, intro, table):
    ws = wb.create_sheet(title)
    ws["B1"] = title
    ws["B1"].font = TITLE
    ws["B2"] = intro
    for r, row in enumerate(table, start=4):
        for c, v in enumerate(row, start=2):
            cell = ws.cell(row=r, column=c, value=v)
            if r == 4:
                cell.font = BOLD
                cell.fill = HEAD_FILL
    ws.column_dimensions["B"].width = 34
    return ws


def main(sensitivity_rows=None, peer_rows=None):
    wb = Workbook()
    build_assumptions(wb)
    build_sources_uses(wb)
    build_cash_flow(wb)
    build_debt_sizing(wb)
    build_debt_schedule(wb)
    build_returns(wb)
    build_checks(wb)
    if sensitivity_rows:
        build_values_sheet(wb, "Sensitivity",
                           "Equity IRR when one or two inputs change. Values computed by model/dc_model.py "
                           "(same logic as this workbook), loan re-sized in each case.", sensitivity_rows)
    if peer_rows:
        build_values_sheet(wb, "Peer Calibration",
                           "Listed data-centre owners, from SEC annual filings via SQL "
                           "(sql/calibration_queries.sql). USD-based ratios, 2021-2025 average.", peer_rows)
    wb.save(OUT)
    print(f"Saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
