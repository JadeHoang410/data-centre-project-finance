"""Data-centre project-finance model (Python version).

Same logic and inputs as model/Data_Centre_Project_Finance_Model.xlsx. The Excel file is the
primary model; this version exists so the Monte Carlo can run it 10,000 times.
tests/test_parity.py checks that both give the same answers.

Timeline (years from financial close):
    year 1-2  construction (capex split by capex_split_y1)
    year 3    first operating year; debt is interest-only while the building fills
    year 4-17 debt repaid, sculpted to cash flow at the target DSCR; fully repaid by year 17
    end of year 17  sale at an exit yield on next year's EBITDA
Money in GBP millions unless stated.
"""
from dataclasses import dataclass, asdict, replace

import numpy as np

YEARS = list(range(1, 18))            # 1..17
CONSTRUCTION = [1, 2]
OPERATIONS = list(range(3, 18))       # 15 operating years


@dataclass(frozen=True)
class Inputs:
    # Size and build cost
    capacity_mw: float = 20.0             # IT capacity
    capex_usd_per_w: float = 12.0         # Turner & Townsend, London 2025
    gbp_usd: float = 1.30                 # GBP/USD, early Dec 2026
    soft_cost_pct: float = 0.10           # land, design, fees, grid (assumption)
    capex_split_y1: float = 0.50          # share of capex spent in year 1
    capex_overrun: float = 0.0            # Monte Carlo only; funded by equity
    # Revenue
    rent_gbp_kw_month: float = 130.0      # CBRE: 20MW+ London up to GBP145/kW/month in 2026
    rent_escalation: float = 0.025        # annual indexation (assumption)
    occ_y3: float = 0.70                  # leased share of capacity, first operating year
    occ_y4: float = 0.90
    occ_stab: float = 0.95                # from year 5
    # Power (passed through to tenants at the contracted PUE)
    utilisation: float = 0.70             # share of leased kW actually drawn (assumption)
    pue_contracted: float = 1.30          # PUE tenants pay for (assumption)
    pue_actual: float = 1.35              # PUE achieved; the gap is the operator's cost
    power_gbp_kwh: float = 0.18           # DESNZ: manufacturing 17.5p/kWh, Q1 2026
    power_growth: float = 0.025
    # Operating costs
    opex_gbp_m_per_mw: float = 0.30       # staff, maintenance, insurance, rates (calibrated)
    opex_growth: float = 0.025
    maint_capex_pct: float = 0.01         # of build cost, per year
    # Tax
    tax_rate: float = 0.25                # UK corporation tax
    tax_life_years: float = 20.0          # straight-line tax depreciation (simplification)
    # Debt
    interest_rate: float = 0.0725         # 15y SONIA swap ~5.0% + 2.25% margin (assumption)
    target_dscr: float = 1.30
    max_ltc: float = 0.70                 # loan to cost
    min_debt_yield: float = 0.10          # stabilised EBITDA / debt
    arrangement_fee: float = 0.015        # of debt
    idc_factor: float = 0.50              # interest during construction = rate x debt x factor
    # Exit and returns
    exit_yield: float = 0.075             # on next year's EBITDA (assumption)
    cost_of_sale: float = 0.015
    equity_hurdle: float = 0.12           # discount rate for equity NPV (assumption)


def irr(cash):
    """IRR by bisection; cash[0] is year 1. Returns nan if no sign change."""
    cash = np.asarray(cash, dtype=float)
    t = np.arange(1, len(cash) + 1)

    def npv(r):
        return np.sum(cash / (1 + r) ** t)

    lo, hi = -0.99, 1.0
    if npv(lo) * npv(hi) > 0:
        return float("nan")
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def npv_end_year0(rate, cash):
    """Excel NPV convention: first cash flow discounted one period."""
    t = np.arange(1, len(cash) + 1)
    return float(np.sum(np.asarray(cash) / (1 + rate) ** t))


def operating_lines(p: Inputs):
    """Annual operating lines for years 3-17, plus year 18 EBITDA for the exit."""
    kw = p.capacity_mw * 1000
    rows = []
    for i, year in enumerate(list(OPERATIONS) + [18]):
        k = i  # years since first operating year
        occ = p.occ_y3 if year == 3 else p.occ_y4 if year == 4 else p.occ_stab
        leased_kw = kw * occ
        rent = leased_kw * p.rent_gbp_kw_month * 12 * (1 + p.rent_escalation) ** k / 1e6
        price = p.power_gbp_kwh * (1 + p.power_growth) ** k
        it_kwh = leased_kw * p.utilisation * 8760
        power_rev = it_kwh * p.pue_contracted * price / 1e6
        power_cost = it_kwh * p.pue_actual * price / 1e6
        opex = p.opex_gbp_m_per_mw * p.capacity_mw * (1 + p.opex_growth) ** k
        ebitda = rent + power_rev - power_cost - opex
        rows.append(dict(year=year, occupancy=occ, rent=rent, power_revenue=power_rev,
                         power_cost=power_cost, opex=opex,
                         revenue=rent + power_rev, ebitda=ebitda))
    return rows


def run(p: Inputs, fixed_debt=None):
    """Run the model.

    fixed_debt: None for the normal run (the loan is sized by the lender tests).
    The Monte Carlo passes the base case's loan and repayment profile instead, because the
    loan is agreed once at financial close and the future then turns out differently.
    """
    build = p.capacity_mw * 1e6 * p.capex_usd_per_w / p.gbp_usd / 1e6   # GBP m
    soft = build * p.soft_cost_pct
    project_cost = build + soft                                          # excl. financing
    overrun = project_cost * p.capex_overrun
    maint = build * p.maint_capex_pct
    dep = project_cost / p.tax_life_years

    ops = operating_lines(p)
    op = {r["year"]: r for r in ops}
    cfads, tax_unlev = {}, {}
    for y in OPERATIONS:
        e = op[y]["ebitda"]
        tax_unlev[y] = max(0.0, e - dep) * p.tax_rate
        cfads[y] = e - maint - tax_unlev[y]

    # --- Debt sizing: three lender tests, the lowest wins ---
    # DSCR test: (a) year 3 is interest-only, so interest must be covered at the target DSCR;
    #            (b) years 4-17 repay the loan, sculpted to CFADS / target DSCR.
    repay_years = OPERATIONS[1:]
    sculpted = [cfads[y] / p.target_dscr for y in repay_years]
    debt_sculpt = npv_end_year0(p.interest_rate, sculpted)      # value at end of year 3
    debt_io = cfads[3] / (p.target_dscr * p.interest_rate)
    debt_dscr = min(debt_sculpt, debt_io)
    debt_ltc = p.max_ltc * project_cost
    debt_dy = op[5]["ebitda"] / p.min_debt_yield
    tests = {"DSCR": debt_dscr, "Loan to cost": debt_ltc, "Debt yield": debt_dy}
    binding = min(tests, key=tests.get)

    if fixed_debt is None:
        debt = tests[binding]
        scale = debt / debt_sculpt
        service = {3: debt * p.interest_rate}
        service.update({y: cfads[y] / p.target_dscr * scale for y in repay_years})
    else:
        debt, service = fixed_debt["debt"], dict(fixed_debt["service"])

    # --- Sources & uses ---
    idc = p.interest_rate * debt * p.idc_factor
    fee = p.arrangement_fee * debt
    total_uses = project_cost + idc + fee + overrun
    equity = total_uses - debt
    cost_y1 = project_cost * p.capex_split_y1
    eq_y1 = min(equity, cost_y1)
    eq_y2 = equity - eq_y1

    # --- Debt schedule and equity cash flows ---
    bal = debt
    sched, eq_cf = [], {1: -eq_y1, 2: -eq_y2}
    for y in OPERATIONS:
        interest = bal * p.interest_rate
        principal = service[y] - interest
        close = bal - principal
        e = op[y]["ebitda"]
        tax_lev = max(0.0, e - dep - interest) * p.tax_rate
        shield = tax_unlev[y] - tax_lev
        eq_cf[y] = cfads[y] - service[y] + shield
        sched.append(dict(year=y, opening=bal, interest=interest, principal=principal,
                          service=service[y], closing=close, cfads=cfads[y],
                          dscr=cfads[y] / service[y]))
        bal = close

    exit_value = op[18]["ebitda"] / p.exit_yield
    sale_net = exit_value * (1 - p.cost_of_sale)
    eq_cf[17] += sale_net - bal          # any loan left (bal ~0 in the base case) repaid at sale

    unlev = {1: -cost_y1, 2: -(project_cost - cost_y1) - overrun}
    for y in OPERATIONS:
        unlev[y] = cfads[y]
    unlev[17] += sale_net

    eq_series = [eq_cf[y] for y in YEARS]
    un_series = [unlev[y] for y in YEARS]
    dscrs = [s["dscr"] for s in sched]
    eq_npv = npv_end_year0(p.equity_hurdle, eq_series)
    inflows = [(i + 1, c) for i, c in enumerate(eq_series) if c > 0]
    pv_inflows = sum(c / (1 + p.equity_hurdle) ** t for t, c in inflows)
    pv_sale = (sale_net - bal) / (1 + p.equity_hurdle) ** 17
    return dict(
        inputs=asdict(p), build_cost=build, soft_cost=soft, project_cost=project_cost,
        overrun=overrun, idc=idc, arrangement_fee=fee, total_uses=total_uses,
        debt=debt, equity=equity, equity_y1=eq_y1, equity_y2=eq_y2,
        gearing=debt / total_uses, debt_tests=tests, debt_sculpt=debt_sculpt,
        debt_io=debt_io, binding_test=binding,
        operating=ops, schedule=sched, final_balance=bal, service=service,
        equity_cf=eq_series, unlevered_cf=un_series,
        equity_irr=irr(eq_series), project_irr=irr(un_series),
        equity_npv=eq_npv,
        equity_multiple=sum(c for c in eq_series if c > 0) / equity,
        min_dscr=min(dscrs), avg_dscr=float(np.mean(dscrs)),
        exit_value=exit_value, sale_net=sale_net,
        sale_share_of_equity_pv=pv_sale / pv_inflows,
        stab_ebitda_margin=op[5]["ebitda"] / op[5]["revenue"],
        stab_yield_on_cost=op[5]["ebitda"] / project_cost,
    )


if __name__ == "__main__":
    r = run(Inputs())
    print(f"Build cost GBP{r['build_cost']:.1f}m, project cost GBP{r['project_cost']:.1f}m, "
          f"total uses GBP{r['total_uses']:.1f}m")
    print("Debt tests:", {k: round(v, 1) for k, v in r["debt_tests"].items()}, "->", r["binding_test"],
          f"(sculpted {r['debt_sculpt']:.1f}, interest-only cover {r['debt_io']:.1f})")
    print(f"Debt GBP{r['debt']:.1f}m ({r['gearing']:.0%}), equity GBP{r['equity']:.1f}m")
    print(f"Equity IRR {r['equity_irr']:.2%}, project IRR {r['project_irr']:.2%}, "
          f"NPV@12% GBP{r['equity_npv']:.1f}m, multiple {r['equity_multiple']:.2f}x")
    print(f"Min DSCR {r['min_dscr']:.2f}x, avg {r['avg_dscr']:.2f}x, final balance {r['final_balance']:.6f}")
    print(f"Stabilised EBITDA margin {r['stab_ebitda_margin']:.1%}, yield on cost {r['stab_yield_on_cost']:.1%}")
    print(f"Exit value GBP{r['exit_value']:.1f}m; sale share of equity PV {r['sale_share_of_equity_pv']:.0%}")
    for s in r["schedule"][:3] + r["schedule"][-1:]:
        print({k: round(v, 2) for k, v in s.items()})
