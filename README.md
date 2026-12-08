# Data-centre project finance: how much can you borrow, what will equity earn, and what could hurt it?

A project-finance model of a hypothetical 20MW wholesale data centre in the London area, built from public benchmarks. It sizes the senior loan with three lender tests, calculates equity and project returns, runs 10,000 futures to see how likely the return is, and ranks which assumption matters most.

![One-page summary](outputs/one_pager.png)

## The question

If you build this data centre, how much senior debt will lenders provide, what will the equity earn, and which risk could hurt the investment most?

## The answer

- **Debt:** £127.2m (61% of £209.6m total cost). The DSCR test binds: in year 3 the building is still filling, the loan is interest-only, and interest must be covered 1.30 times. That cuts the loan by £8.6m below what full sculpting would allow.
- **Base-case returns:** 14.8% equity IRR, 11.7% project IRR, £26.9m equity NPV at a 12% discount rate.
- **But the base case is optimistic.** Across 10,000 futures the median equity IRR is 11.6% (5th to 95th percentile: 8.0% to 14.9%), and 57% of futures miss the 12% hurdle. Most risks are one-sided: costs can overrun, letting cannot go above 100%, and the building can run less efficiently than designed.
- **Lender risk sits in the first operating year.** There is a 19% chance cash does not cover year-3 interest, against 8% in any later year. A debt service reserve or a pre-let condition would address it.
- **What moves returns most:** rent (22% of the effect), actual PUE (15%) and long-run letting (15%). Electricity price explains only 2%, because tenants pay for their power. The operator's real exposure is efficiency: every point of PUE above the 1.30 tenants pay for is the operator's cost.
- **The sale matters:** 62% of the equity's present value comes from selling the building in year 17.

## Dashboard (Power BI)

![Power BI dashboard](dashboard/dashboard.png)

Built in Power BI Desktop from the CSV files in `outputs/` (steps in `docs/power_bi_guide.md`). The cards show the spread of equity returns and the chance of missing the hurdle or the lender's cover ratio. The slicers on rent and actual PUE filter the cards and the histogram, so a reader can ask, for example, what happens if PUE comes in above 1.40.

## Method

| Step | What it does | Tool | File |
|---|---|---|---|
| 1. Peer calibration | Loads Digital Realty and Equinix annual SEC filings into SQLite; queries EBITDA margin, yield on cost and interest cover | SQL (SQLite) | `sql/build_peer_db.py`, `sql/calibration_queries.sql` |
| 2. Project-finance model | Build cost, letting ramp, rent, power pass-through, opex, tax, CFADS, debt sizing, sculpted repayment, sources and uses, returns | Excel, live formulas | `model/Data_Centre_Project_Finance_Model.xlsx` |
| 3. Python version | Same logic, so the model can run 10,000 times; tested against the workbook | Python | `model/dc_model.py`, `tests/test_parity.py` |
| 4. Sensitivity | Equity IRR on a rent by letting grid, and one input at a time | Python | `analysis/monte_carlo_ml.py` |
| 5. Monte Carlo | 10,000 futures; the loan is fixed at the base case, then 10 inputs are drawn from stated ranges | Python (NumPy) | same |
| 6. Driver ranking | Linear regression on standardised inputs, trained on 8,000 runs and tested on 2,000 unseen ones | scikit-learn | same |
| 7. Dashboard | IRR distribution, risk measures, driver ranking, slicers | Power BI | `docs/power_bi_guide.md` |
| 8. One-pager | Investment summary in a standard acquisition one-page format | HTML to PDF | `outputs/one_pager.pdf` |

### How the loan is sized

Three lender tests; the lowest loan wins:

1. **DSCR:** repayments in years 4 to 17 are sculpted so that each year's cash flow available for debt service (CFADS) is 1.30 times the payment. Year 3 is interest-only, and its interest must also be covered 1.30 times.
2. **Loan to cost:** at most 70% of the project cost.
3. **Debt yield:** year-5 EBITDA must be at least 10% of the loan.

### Calibration against listed peers

| | EBITDA margin | EBITDA yield on cost |
|---|---|---|
| Digital Realty, 2021-2025 average | 43.6% | 8.9% |
| Equinix, 2021-2025 average | 40.5% | 12.4% |
| This model, year 5 | 39.7% | 11.7% |

Revenue includes power recharged to customers in both the peers and the model, which is why margins look lower than rent-only margins. Non-power opex was set so the model's margin sits near the peers.

## Key assumptions and sources

| Input | Value | Source |
|---|---|---|
| Construction cost | US$12.0 per watt | Turner & Townsend Data Centre Construction Cost Index 2025-2026 (London) |
| Exchange rate | US$1.30 per £ | Market rate, early December 2026 |
| Rent | £130/kW/month, +2.5% a year | CBRE European Data Centres Q1 2026: 20MW+ London up to £145/kW/month |
| Electricity | 18p/kWh | DESNZ Quarterly Energy Prices: manufacturing 17.5p/kWh, Q1 2026 |
| PUE | 1.30 paid by tenants, 1.35 achieved | Assumption; Uptime Institute 2026 survey average 1.52 across all sites |
| Interest rate | 7.25% fixed | 15-year SONIA swap about 5.0% (September 2026) plus a 2.25% margin (assumption) |
| Target DSCR | 1.30x | Lender practice; covenants around 1.25x (BCLP), 1.30x sizing in recent deals |
| Exit yield | 7.5% | Assumption, above stabilised data-centre yields to allow for a 15-year-old building |

All inputs, with their basis, are on the Assumptions sheet. Monte Carlo ranges are in `analysis/monte_carlo_ml.py`.

## Checks

- The workbook's Checks sheet tests nine things, including sources equal uses, the loan is fully repaid, no year repays a negative amount, the loan equals the lowest lender test, and there are no #DIV/0! errors. All read OK.
- `tests/test_parity.py` writes three different input sets into the workbook, recalculates it in LibreOffice and compares seven outputs with the Python model. All match to six decimal places, including a case where loan to cost binds instead of DSCR.

## Limits

- **Hypothetical project.** Inputs are public benchmarks, not a real site, lease or term sheet.
- **Tax is simplified:** straight-line tax depreciation over 20 years stands in for UK capital allowances, and the loan is sized on CFADS after tax calculated before interest, a conservative shortcut that avoids a circular calculation.
- **Construction financing is simplified:** interest during construction is approximated as half a year of interest on the loan.
- **Year 3 is handled conservatively.** Real deals often use a debt service reserve or sponsor support during the ramp, which would allow a larger loan.
- **The driver ranking explains the model, not the market.** The regression's high test R-squared (0.99) shows the model's response is nearly linear over these ranges. It ranks assumptions inside the model and does not predict real-world returns.
- **Monte Carlo inputs are drawn independently.** In reality rent and letting are likely to move together, which would widen the spread.
- **Peer calibration uses two US-listed companies** with global, mixed portfolios, so it is a sense check, not a London benchmark.

## How to run

```
pip install -r requirements.txt
export SEC_CONTACT="Your Name your.email@example.com"   # replace with your own name and email: the SEC asks every downloader to identify themselves
bash scripts/run_all.sh
```

This downloads the SEC data, builds the peer database, runs the sensitivity, Monte Carlo and driver ranking, builds and recalculates the workbook, renders the one-pager and runs the parity test. LibreOffice (`soffice`) is needed for the recalculation and the parity test.

## How AI was used

AI (Claude) drafted the code, the workbook builder, the tests and this README, and gathered the public benchmarks, under the author's direction. The workbook and the Python model are checked against each other by the parity test.
