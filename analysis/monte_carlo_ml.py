"""Sensitivity, Monte Carlo and driver ranking for the data-centre model.

1. Sensitivity: equity IRR on a grid of rent x occupancy, loan re-sized each time.
2. Monte Carlo: 10,000 futures. The loan and its repayment profile are fixed at the base
   case (they are agreed at financial close); rent, occupancy, power, PUE, opex, build-cost
   overrun, indexation and exit yield are then drawn at random.
3. Machine learning: a linear regression on standardised inputs, trained on 8,000 runs and
   tested on 2,000 it has not seen, ranks which input moves the equity IRR most.

Outputs (outputs/): mc_runs.csv, driver_ranking.csv, sensitivity_rent_occupancy.csv,
tornado.csv, base_case_annual.csv, summary.json, and charts in outputs/charts/.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score, mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
import dc_model as m  # noqa: E402

OUT = ROOT / "outputs"
CHARTS = OUT / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)
N_RUNS = 10_000
SEED = 42
LOCK_UP_DSCR = 1.10   # common level below which lenders stop payments to equity (assumption)

# (low, most likely, high) for triangular draws, with the basis for each range
RANGES = {
    "rent_gbp_kw_month": (110, 130, 145, "CBRE: London 20MW+ up to GBP145/kW/month"),
    "occ_y3": (0.50, 0.70, 0.85, "Slower or faster first-year letting"),
    "occ_y4": (0.75, 0.90, 1.00, "Second-year letting"),
    "occ_stab": (0.80, 0.95, 1.00, "Long-run letting; London vacancy 8.6% in Q1 2026 (CBRE)"),
    "power_gbp_kwh": (0.14, 0.18, 0.25, "DESNZ: manufacturing 17.5p, all non-domestic 24.5p (2026)"),
    "pue_actual": (1.25, 1.35, 1.50, "Efficient new build to the global average of about 1.5"),
    "opex_gbp_m_per_mw": (0.25, 0.30, 0.38, "Plus or minus about a quarter"),
    "capex_overrun": (0.00, 0.05, 0.20, "Build-cost overrun, paid by equity"),
    "rent_escalation": (0.015, 0.025, 0.035, "Indexation"),
    "exit_yield": (0.065, 0.075, 0.090, "Exit pricing in year 17"),
}

LABELS = {
    "rent_gbp_kw_month": "Rent per kW",
    "occ_y3": "Year-3 letting",
    "occ_y4": "Year-4 letting",
    "occ_stab": "Long-run letting",
    "power_gbp_kwh": "Electricity price",
    "pue_actual": "Actual PUE",
    "opex_gbp_m_per_mw": "Non-power opex",
    "capex_overrun": "Build-cost overrun",
    "rent_escalation": "Rent indexation",
    "exit_yield": "Exit yield",
}


def sensitivity(base_inputs):
    rents = [110, 120, 130, 140, 145]
    occs = [0.85, 0.90, 0.95, 1.00]
    rows = []
    for occ in occs:
        row = {"long_run_letting": occ}
        for rent in rents:
            p = replace(base_inputs, rent_gbp_kw_month=rent, occ_stab=occ,
                        occ_y4=min(base_inputs.occ_y4, occ))
            row[f"rent_{rent}"] = round(m.run(p)["equity_irr"], 4)
        rows.append(row)
    return pd.DataFrame(rows)


def tornado(base_inputs, base_irr):
    rows = []
    for k, (lo, _, hi, _) in RANGES.items():
        out = {}
        for tag, v in (("low", lo), ("high", hi)):
            p = replace(base_inputs, **{k: v})
            if k == "occ_stab":
                p = replace(p, occ_y4=min(p.occ_y4, v))
            out[tag] = m.run(p)["equity_irr"]   # loan re-sized: the deal as it would be agreed
        rows.append(dict(input=LABELS[k], low_value=lo, high_value=hi,
                         irr_at_low=out["low"], irr_at_high=out["high"],
                         swing=abs(out["high"] - out["low"])))
    df = pd.DataFrame(rows).sort_values("swing", ascending=False)
    df["base_irr"] = base_irr
    return df


def monte_carlo(base_inputs, base):
    rng = np.random.default_rng(SEED)
    draws = {k: rng.triangular(lo, mode, hi, N_RUNS) for k, (lo, mode, hi, _) in RANGES.items()}
    draws["occ_y4"] = np.minimum(draws["occ_y4"], draws["occ_stab"])
    draws["occ_y3"] = np.minimum(draws["occ_y3"], draws["occ_y4"])
    fixed = {"debt": base["debt"], "service": base["service"]}
    rows = []
    for i in range(N_RUNS):
        p = replace(base_inputs, **{k: float(v[i]) for k, v in draws.items()})
        r = m.run(p, fixed_debt=fixed)
        rows.append({**{k: float(v[i]) for k, v in draws.items()},
                     "equity_irr": r["equity_irr"], "equity_npv": r["equity_npv"],
                     "min_dscr": r["min_dscr"], "equity_in": r["equity"],
                     "min_dscr_year": min(r["schedule"], key=lambda s: s["dscr"])["year"],
                     "dscr_year3": r["schedule"][0]["dscr"],
                     "min_dscr_after_year3": min(s["dscr"] for s in r["schedule"][1:])})
    df = pd.DataFrame(rows)
    df.insert(0, "run", range(1, N_RUNS + 1))
    df["below_lock_up"] = (df["min_dscr"] < LOCK_UP_DSCR).astype(int)
    df["below_1x"] = (df["min_dscr"] < 1.0).astype(int)
    df["below_hurdle"] = (df["equity_irr"] < base_inputs.equity_hurdle).astype(int)
    return df


def drivers(df):
    features = list(RANGES)
    data = df.dropna(subset=["equity_irr"])
    X, y = data[features], data["equity_irr"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=SEED)
    scaler = StandardScaler().fit(X_tr)
    model = LinearRegression().fit(scaler.transform(X_tr), y_tr)
    pred = model.predict(scaler.transform(X_te))
    # baseline: always predict the training mean
    base_mae = mean_absolute_error(y_te, np.full(len(y_te), y_tr.mean()))
    coef = pd.DataFrame({"input": [LABELS[f] for f in features], "feature": features,
                         "irr_change_per_1sd": model.coef_})
    coef["abs_effect"] = coef["irr_change_per_1sd"].abs()
    coef["share_of_effect"] = coef["abs_effect"] / coef["abs_effect"].sum()
    coef = coef.sort_values("abs_effect", ascending=False)
    metrics = dict(train_rows=len(X_tr), test_rows=len(X_te), test_r2=r2_score(y_te, pred),
                   test_mae=mean_absolute_error(y_te, pred), baseline_mae=base_mae)
    return coef, metrics


def charts(df, coef, base):
    irr = df["equity_irr"].dropna() * 100
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.hist(irr, bins=60, color="#4C72B0", alpha=0.85)
    for q, ls in ((5, ":"), (50, "-"), (95, ":")):
        ax.axvline(np.percentile(irr, q), color="#333333", ls=ls, lw=1)
    ax.axvline(12, color="#C44E52", lw=1.5, label="12% equity hurdle")
    ax.set_xlabel("Equity IRR (%)")
    ax.set_ylabel("Number of runs")
    ax.set_title("Equity IRR across 10,000 futures (lines: 5th, median, 95th percentile)")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(CHARTS / "irr_distribution.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.6))
    c = coef.iloc[::-1]
    colors = ["#55A868" if v > 0 else "#C44E52" for v in c["irr_change_per_1sd"]]
    ax.barh(c["input"], c["irr_change_per_1sd"] * 100, color=colors)
    ax.axvline(0, color="#333333", lw=0.8)
    ax.set_xlabel("Change in equity IRR for a one-standard-deviation move (percentage points)")
    ax.set_title("What moves the equity return most")
    fig.tight_layout()
    fig.savefig(CHARTS / "driver_ranking.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.hist(df["min_dscr"], bins=60, color="#8172B2", alpha=0.85)
    ax.axvline(LOCK_UP_DSCR, color="#C44E52", lw=1.5, label=f"{LOCK_UP_DSCR:.2f}x lock-up")
    ax.axvline(1.0, color="#000000", lw=1.5, label="1.00x: cash does not cover debt service")
    ax.set_xlabel("Lowest DSCR in any year")
    ax.set_ylabel("Number of runs")
    ax.set_title("Lender view: lowest annual DSCR across 10,000 futures")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(CHARTS / "min_dscr_distribution.png", dpi=160)
    plt.close(fig)

    years = [s["year"] for s in base["schedule"]]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.bar(years, [s["cfads"] for s in base["schedule"]], color="#4C72B0", label="CFADS")
    ax.plot(years, [s["service"] for s in base["schedule"]], color="#C44E52", marker="o",
            ms=3, label="Debt service")
    ax.set_xlabel("Year")
    ax.set_ylabel("GBP m")
    ax.set_title("Base case: cash available versus debt service")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(CHARTS / "cfads_vs_debt_service.png", dpi=160)
    plt.close(fig)


def main():
    base_inputs = m.Inputs()
    base = m.run(base_inputs)

    annual = pd.DataFrame([{**o, **next((s for s in base["schedule"] if s["year"] == o["year"]), {})}
                           for o in base["operating"] if o["year"] <= 17])
    annual.to_csv(OUT / "base_case_annual.csv", index=False)

    sens = sensitivity(base_inputs)
    sens.to_csv(OUT / "sensitivity_rent_occupancy.csv", index=False)
    torn = tornado(base_inputs, base["equity_irr"])
    torn.to_csv(OUT / "tornado.csv", index=False)

    df = monte_carlo(base_inputs, base)
    df.to_csv(OUT / "mc_runs.csv", index=False)
    coef, metrics = drivers(df)
    coef.to_csv(OUT / "driver_ranking.csv", index=False)
    charts(df, coef, base)

    irr = df["equity_irr"].dropna()
    summary = dict(
        base=dict(equity_irr=base["equity_irr"], project_irr=base["project_irr"],
                  equity_npv=base["equity_npv"], equity_multiple=base["equity_multiple"],
                  debt=base["debt"], equity=base["equity"], gearing=base["gearing"],
                  binding_test=base["binding_test"], min_dscr=base["min_dscr"],
                  avg_dscr=base["avg_dscr"], total_uses=base["total_uses"],
                  project_cost=base["project_cost"], exit_value=base["exit_value"],
                  sale_share_of_equity_pv=base["sale_share_of_equity_pv"],
                  stab_ebitda_margin=base["stab_ebitda_margin"],
                  stab_yield_on_cost=base["stab_yield_on_cost"],
                  debt_tests=base["debt_tests"]),
        monte_carlo=dict(runs=N_RUNS, irr_nan=int(df["equity_irr"].isna().sum()),
                         irr_p5=float(irr.quantile(0.05)), irr_p50=float(irr.median()),
                         irr_p95=float(irr.quantile(0.95)),
                         p_below_hurdle=float(df["below_hurdle"].mean()),
                         p_npv_negative=float((df["equity_npv"] < 0).mean()),
                         p_min_dscr_below_lock_up=float(df["below_lock_up"].mean()),
                         p_min_dscr_below_1x=float(df["below_1x"].mean()),
                         min_dscr_p5=float(df["min_dscr"].quantile(0.05)),
                         share_min_in_year3=float((df["min_dscr_year"] == 3).mean()),
                         p_year3_below_1x=float((df["dscr_year3"] < 1.0).mean()),
                         p_after_year3_below_1x=float((df["min_dscr_after_year3"] < 1.0).mean()),
                         p_after_year3_below_lock_up=float((df["min_dscr_after_year3"] < LOCK_UP_DSCR).mean()),
                         mean_inputs={k: float(df[k].mean()) for k in RANGES}),
        ml=dict(**metrics, top_driver=coef.iloc[0]["input"],
                ranking=coef[["input", "irr_change_per_1sd", "share_of_effect"]].to_dict("records")),
    )
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(json.dumps(summary, indent=2, default=float))
    print(sens.to_string(index=False))
    print(torn.to_string(index=False))
    return sens, torn


if __name__ == "__main__":
    main()
