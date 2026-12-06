-- Peer calibration for the data-centre model.
-- Run: sqlite3 data/peers.db < sql/calibration_queries.sql
-- All money figures in USD millions, from annual SEC filings.

-- 1. Coverage: which metrics each company reports, and from which XBRL concept
SELECT company, metric, concept FROM concept_map ORDER BY company, metric;

-- 2. EBITDA margin by company and year (EBITDA = operating income + D&A).
--    Revenue includes power recharged to customers, which lowers the margin.
SELECT company, year,
       ROUND(revenue, 0)                                   AS revenue,
       ROUND(operating_income + d_and_a, 0)                AS ebitda,
       ROUND((operating_income + d_and_a) * 100.0 / revenue, 1) AS ebitda_margin_pct
FROM v_peer_metrics
WHERE year BETWEEN 2021 AND 2025
ORDER BY company, year;

-- 3. Yield on cost: EBITDA / gross real estate at the start of the year.
--    Compares with the model's stabilised EBITDA / total project cost.
WITH m AS (
    SELECT company, year, operating_income + d_and_a AS ebitda, gross_real_estate,
           LAG(gross_real_estate) OVER (PARTITION BY company ORDER BY year) AS gre_open
    FROM v_peer_metrics
)
SELECT company, year,
       ROUND(ebitda * 100.0 / gre_open, 1) AS ebitda_yield_on_cost_pct
FROM m
WHERE year BETWEEN 2021 AND 2025 AND gre_open IS NOT NULL
ORDER BY company, year;

-- 4. Interest cover: EBITDA / interest expense
SELECT company, year,
       ROUND((operating_income + d_and_a) / interest, 1) AS interest_cover_x
FROM v_peer_metrics
WHERE year BETWEEN 2021 AND 2025 AND interest > 0
ORDER BY company, year;

-- 5. Summary used in the model: five-year average per company, 2021 to 2025
WITH m AS (
    SELECT company, year,
           (operating_income + d_and_a) / revenue AS ebitda_margin,
           (operating_income + d_and_a) / interest AS interest_cover,
           (operating_income + d_and_a) /
               LAG(gross_real_estate) OVER (PARTITION BY company ORDER BY year) AS yield_on_cost
    FROM v_peer_metrics
)
SELECT company,
       ROUND(AVG(ebitda_margin) * 100, 1)  AS avg_ebitda_margin_pct,
       ROUND(AVG(yield_on_cost) * 100, 1)  AS avg_yield_on_cost_pct,
       ROUND(AVG(interest_cover), 1)       AS avg_interest_cover_x
FROM m
WHERE year BETWEEN 2021 AND 2025
GROUP BY company;
