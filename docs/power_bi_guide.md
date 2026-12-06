# Power BI dashboard: build guide (one page, about 2 hours)

Build this in Power BI Desktop (Windows) from the CSV files in `outputs/`. Save the file as
`dashboard/Data_Centre_Risk.pbix`, then export a screenshot to `dashboard/dashboard.png` for the README.

## 1. Load the data (15 minutes)

Home → Get data → Text/CSV. Load these four files:

| File | One row per | Use |
|---|---|---|
| `mc_runs.csv` | Monte Carlo run (10,000) | IRR distribution, risk measures, slicers |
| `driver_ranking.csv` | Input (10) | What moves the return |
| `base_case_annual.csv` | Operating year (15) | Cash flow versus debt service |
| `tornado.csv` | Input (10) | One-at-a-time sensitivity |

In Power Query, check that `equity_irr`, `min_dscr` and the input columns are typed as Decimal Number.
The tables are independent, so no relationships are needed.

## 2. Measures (20 minutes)

Select `mc_runs`, then New measure, one at a time:

```
Runs = COUNTROWS(mc_runs)
Median IRR = MEDIAN(mc_runs[equity_irr])
IRR P5 = PERCENTILEX.INC(mc_runs, mc_runs[equity_irr], 0.05)
IRR P95 = PERCENTILEX.INC(mc_runs, mc_runs[equity_irr], 0.95)
Chance below hurdle = AVERAGE(mc_runs[below_hurdle])
Chance DSCR below 1x = AVERAGE(mc_runs[below_1x])
Chance DSCR below lock-up = AVERAGE(mc_runs[below_lock_up])
```

Format the IRR and chance measures as percentages with one decimal place.

Add a calculated column for the histogram bins:

```
IRR bin = ROUNDDOWN(mc_runs[equity_irr] * 200, 0) / 200
```

(This groups runs into half-point IRR buckets.)

## 3. Page layout (60 minutes)

Title: **20MW London data centre: how likely is the return, and what drives it?**

Top row, five Card visuals: Median IRR, IRR P5, IRR P95, Chance below hurdle, Chance DSCR below 1x.

Middle left, **Clustered column chart**: X axis `IRR bin`, Y axis `Runs`. Add a constant line at 0.12
(Analytics pane) labelled "12% hurdle".

Middle right, **Clustered bar chart** from `driver_ranking`: Y axis `input`, X axis `irr_change_per_1sd`.
Sort by `abs_effect` descending. Conditional colours: green above 0, red below 0.

Bottom left, **Line and clustered column chart** from `base_case_annual`: X axis `year`,
columns `cfads`, line `service`. Title: "Base case: cash available versus debt service".

Bottom right, two **Slicers** on `mc_runs`: `rent_gbp_kw_month` (between) and `pue_actual` (between).
Moving them filters the cards and the histogram, so you can show, for example, what happens when PUE
is above 1.40.

## 4. Check before saving (10 minutes)

With no slicer applied, the cards should read the same as `outputs/summary.json`:
median IRR 11.6%, P5 8.0%, P95 14.9%, chance below hurdle 57%, chance DSCR below 1x 23%.
If a card differs, check the column type in Power Query.

## What to say about it in an interview

"The dashboard shows the spread of equity returns across 10,000 futures, the chance of missing the
hurdle and breaching the lender's cover ratio, and which assumption drives returns most. The slicers
let an investment committee ask 'what if PUE comes in at 1.45?' and see the answer straight away."
