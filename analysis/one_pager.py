"""Build the one-page investment summary (outputs/one_pager.html, .pdf and .png).

Every number is read from the model run and outputs/summary.json, so the page always
matches the model. Layout follows the real estate acquisition one-pager format.
"""
import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
import dc_model as m  # noqa: E402

OUT = ROOT / "outputs"


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def gbp(x, d=1):
    return f"£{x:,.{d}f}m"


def img(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def table(rows):
    return "<table>" + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows) + "</table>"


def main():
    p = m.Inputs()
    r = m.run(p)
    s = json.loads((OUT / "summary.json").read_text())
    mc, ml = s["monte_carlo"], s["ml"]
    op = {o["year"]: o for o in r["operating"]}
    top3 = ml["ranking"][:3]
    power = next(d for d in ml["ranking"] if d["input"] == "Electricity price")
    pue = next(d for d in ml["ranking"] if d["input"] == "Actual PUE")
    from dataclasses import replace
    lo, hi = 80.0, 145.0   # rent at which the base-case equity IRR equals the hurdle
    for _ in range(60):
        mid = (lo + hi) / 2
        if m.run(replace(p, rent_gbp_kw_month=mid))["equity_irr"] < p.equity_hurdle:
            lo = mid
        else:
            hi = mid
    breakeven_rent = hi

    capitalisation = table([
        ("IT capacity", f"{p.capacity_mw:.0f} MW"),
        ("Build cost (US$12.0/W at 1.30)", gbp(r["build_cost"])),
        ("Land, design, fees, grid", gbp(r["soft_cost"])),
        ("Financing costs", gbp(r["idc"] + r["arrangement_fee"])),
        ("Total uses", gbp(r["total_uses"])),
        ("Senior debt", f"{gbp(r['debt'])} ({pct(r['gearing'], 0)})"),
        ("Equity", gbp(r["equity"])),
    ])
    debt = table([
        ("DSCR test (binding)", gbp(r["debt_tests"]["DSCR"])),
        ("Loan-to-cost test (70%)", gbp(r["debt_tests"]["Loan to cost"])),
        ("Debt yield test (10%)", gbp(r["debt_tests"]["Debt yield"])),
        ("Fixed rate / tenor", f"{pct(p.interest_rate, 2)} / 15 years"),
        ("Minimum / average DSCR", f"{r['min_dscr']:.2f}x / {r['avg_dscr']:.2f}x"),
    ])
    operating = table([
        ("Rent", f"£{p.rent_gbp_kw_month:.0f}/kW/month, +{pct(p.rent_escalation)} a year"),
        ("Letting", f"{pct(p.occ_y3, 0)} → {pct(p.occ_y4, 0)} → {pct(p.occ_stab, 0)}"),
        ("Electricity", f"{p.power_gbp_kwh * 100:.0f}p/kWh, passed through"),
        ("PUE contracted / actual", f"{p.pue_contracted:.2f} / {p.pue_actual:.2f}"),
        ("Year 5 revenue / EBITDA", f"{gbp(op[5]['revenue'])} / {gbp(op[5]['ebitda'])}"),
        ("EBITDA margin (peers 40-44%)", pct(r["stab_ebitda_margin"])),
    ])
    returns = table([
        ("Equity IRR (base case)", pct(r["equity_irr"])),
        ("Project IRR", pct(r["project_irr"])),
        ("Equity NPV at 12%", gbp(r["equity_npv"])),
        ("Equity multiple", f"{r['equity_multiple']:.1f}x"),
        ("Yield on cost (year 5)", pct(r["stab_yield_on_cost"])),
    ])
    risk = table([
        ("Equity IRR, 5th-95th pct", f"{pct(mc['irr_p5'])} to {pct(mc['irr_p95'])}"),
        ("Median equity IRR", pct(mc["irr_p50"])),
        ("Chance below 12% hurdle", pct(mc["p_below_hurdle"], 0)),
        ("Chance DSCR < 1.00x in year 3", pct(mc["p_year3_below_1x"], 0)),
        ("Chance DSCR < 1.00x in years 4-17", pct(mc["p_after_year3_below_1x"], 0)),
    ])
    exit_tbl = table([
        ("Exit yield on year 18 EBITDA", pct(p.exit_yield)),
        ("Exit value", gbp(r["exit_value"])),
        ("Share of equity value from sale", pct(r["sale_share_of_equity_pv"], 0)),
    ])

    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Data-centre project finance one-pager</title>
<style>
@page {{ size: A4 landscape; margin: 9mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: Inter, Arial, sans-serif; color: #1d2433; margin: 0; font-size: 8.6pt; line-height: 1.32; background: #fff; }}
h1 {{ font-family: Georgia, serif; font-weight: normal; font-size: 19pt; margin: 0 0 3px; color: #172b4d; }}
.thesis {{ font-size: 9.4pt; margin: 0 0 7px; }}
.cols {{ display: grid; grid-template-columns: 1.05fr 1fr; gap: 14px; }}
.left {{ border-right: 1.5px solid #333; padding-right: 12px; }}
h2 {{ font-family: Georgia, serif; font-weight: normal; font-size: 11.5pt; margin: 6px 0 3px; color: #172b4d; }}
ul {{ margin: 0; padding-left: 14px; }} li {{ margin: 1px 0; }}
.grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4px 12px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 8pt; }}
td {{ border: 1px solid #c9ced8; padding: 1.6px 5px; }}
td:first-child {{ background: #f3f5f9; width: 58%; }}
td:last-child {{ text-align: right; font-weight: 600; }}
img {{ width: 100%; }}
.note {{ font-size: 7pt; color: #5a6275; margin-top: 4px; }}
</style></head><body>
<h1>20MW London Data Centre: Development and Project Finance Case</h1>
<p class="thesis">Build a {p.capacity_mw:.0f}MW wholesale data centre in the London area, let it on a 15-year lease with power passed through to tenants,
and finance it with sculpted senior debt. The base case clears a 12% equity hurdle, but most risks are one-sided: across 10,000 futures the
median return is {pct(mc['irr_p50'])}, and the lender's weakest point is the first operating year.</p>
<div class="cols"><div class="left">
<h2>Investment Summary</h2>
<ul>
<li><b>Business plan:</b> two-year build at {gbp(r['total_uses'], 0)} all-in, operations years 3-17, sale at the end of the lease at a {pct(p.exit_yield)} yield.
Funded with {gbp(r['debt'], 0)} of senior debt ({pct(r['gearing'], 0)}) and {gbp(r['equity'], 0)} of equity. Base case: {pct(r['equity_irr'])} equity IRR, {gbp(r['equity_npv'])} NPV at 12%.</li>
<li><b>How the loan is sized:</b> three lender tests, lowest wins. The DSCR test binds: year 3 is interest-only and must cover interest at 1.30x while the building fills,
so the loan is {gbp(r['debt_sculpt'] - r['debt'])} smaller than full sculpting would allow.</li>
<li><b>Key bets:</b>
<ul><li>London rents hold near £{p.rent_gbp_kw_month:.0f}/kW/month (CBRE: up to £145 for 20MW+ in 2026).</li>
<li>The building runs at PUE {p.pue_actual:.2f} or better, close to the {p.pue_contracted:.2f} tenants pay for.</li>
<li>Letting reaches {pct(p.occ_stab, 0)} by year 5 (London vacancy 8.6%, CBRE Q1 2026).</li></ul></li>
<li><b>What moves returns most (regression on 10,000 runs, test R² {ml['test_r2']:.2f}):</b>
{top3[0]['input']} ({pct(top3[0]['share_of_effect'], 0)} of the effect), {top3[1]['input']} ({pct(top3[1]['share_of_effect'], 0)}), {top3[2]['input']} ({pct(top3[2]['share_of_effect'], 0)}).
Electricity price explains only {pct(power['share_of_effect'], 0)}, because tenants pay for power: the operator's real exposure is efficiency (PUE, {pct(pue['share_of_effect'], 0)}).</li>
<li><b>Key risks:</b>
<ul><li>Slow first-year letting: {pct(mc['p_year3_below_1x'], 0)} chance cash does not cover year-3 interest. Mitigate with a debt service reserve or a pre-let condition.</li>
<li>Rent below £{breakeven_rent:.0f}/kW/month takes the base-case equity IRR under the 12% hurdle.</li>
<li>Build-cost overrun up to 20%, paid by equity.</li>
<li>{pct(r['sale_share_of_equity_pv'], 0)} of equity value comes from the sale in year 17, which depends on a 15-year-old building.</li></ul></li>
</ul>
<h2>Equity IRR Across 10,000 Futures</h2>
<img src="{img(OUT / 'charts' / 'irr_distribution.png')}">
</div><div>
<div class="grid">
<div><h2>Capitalisation</h2>{capitalisation}</div>
<div><h2>Debt Sizing</h2>{debt}</div>
<div><h2>Operating Assumptions</h2>{operating}</div>
<div><h2>Returns</h2>{returns}</div>
<div><h2>Risk (Monte Carlo)</h2>{risk}</div>
<div><h2>Exit Assumptions</h2>{exit_tbl}</div>
</div>
<h2>What Moves the Equity Return</h2>
<img src="{img(OUT / 'charts' / 'driver_ranking.png')}" style="width:86%">
<p class="note">Illustrative model of a hypothetical project built from public benchmarks (Turner &amp; Townsend 2025-26, CBRE Q1 2026, DESNZ 2026,
SONIA swaps Sep 2026, SEC filings of Digital Realty and Equinix). Not a real asset. Model: Excel with live formulas, checked against a Python version.</p>
</div></div></body></html>"""
    (OUT / "one_pager.html").write_text(html)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 1400, "height": 990}, device_scale_factor=1.5)
        page.goto((OUT / "one_pager.html").as_uri())
        page.pdf(path=str(OUT / "one_pager.pdf"), format="A4", landscape=True, print_background=True, scale=0.8)
        page.emulate_media(media="print")
        page.screenshot(path=str(OUT / "one_pager.png"), full_page=True)
        pages = page.evaluate("() => document.body.scrollHeight")
        b.close()
    print("One-pager written; page height px:", pages)


if __name__ == "__main__":
    main()
