-- SQL Aggregations for Food Commodity Market Analysis
-- Demonstrates INNER JOIN, LEFT JOIN, GROUP BY, HAVING, CASE WHEN, and Window Functions (LAG)

-- 1. Monthly Price Summary with Month-over-Month % Change
WITH monthly_base AS (
    SELECT
        c.commodity_name,
        c.category,
        p.year_month,
        COUNT(*) AS trading_days,
        ROUND(AVG(p.price_usd_mt), 2) AS avg_usd_mt,
        ROUND(MIN(p.price_usd_mt), 2) AS min_usd_mt,
        ROUND(MAX(p.price_usd_mt), 2) AS max_usd_mt,
        ROUND(AVG(p.price_inr_mt), 2) AS avg_inr_mt,
        ROUND(AVG(fx.usd_inr), 2) AS avg_usd_inr
    FROM fact_daily_prices p
    INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
    LEFT JOIN dim_fx_rates fx ON p.date = fx.date
    GROUP BY c.commodity_name, c.category, p.year_month
    HAVING COUNT(*) >= 10
)
SELECT
    commodity_name,
    category,
    year_month,
    trading_days,
    avg_usd_mt,
    min_usd_mt,
    max_usd_mt,
    ROUND(max_usd_mt - min_usd_mt, 2) AS monthly_spread_usd_mt,
    avg_inr_mt,
    avg_usd_inr,
    ROUND(
        (avg_usd_mt - LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY year_month))
        * 100.0 / NULLIF(LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY year_month), 0),
        2
    ) AS mom_pct_change
FROM monthly_base
ORDER BY commodity_name, year_month;

-- 2. Quarterly Price & FX Summary with Quarter-over-Quarter % Change
WITH quarterly_base AS (
    SELECT
        c.commodity_name,
        c.category,
        p.quarter,
        COUNT(*) AS trading_days,
        ROUND(AVG(p.price_usd_mt), 2) AS avg_usd_mt,
        ROUND(AVG(p.price_inr_mt), 2) AS avg_inr_mt,
        ROUND(AVG(p.price_aud_mt), 2) AS avg_aud_mt,
        SUM(p.is_return_z_outlier) AS spike_days
    FROM fact_daily_prices p
    INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
    GROUP BY c.commodity_name, c.category, p.quarter
)
SELECT
    commodity_name,
    category,
    quarter,
    trading_days,
    avg_usd_mt,
    avg_inr_mt,
    avg_aud_mt,
    spike_days,
    ROUND(
        (avg_usd_mt - LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY quarter))
        * 100.0 / NULLIF(LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY quarter), 0),
        2
    ) AS qoq_usd_pct_change
FROM quarterly_base
ORDER BY commodity_name, quarter;

-- 3. Annual Outlier & Price Regime Audit
SELECT
    c.commodity_name,
    p.year,
    COUNT(*) AS total_days,
    ROUND(AVG(p.price_usd_mt), 2) AS avg_usd_mt,
    SUM(p.is_price_iqr_outlier) AS iqr_outlier_days,
    SUM(p.is_return_z_outlier) AS return_spike_days,
    CASE
        WHEN SUM(p.is_return_z_outlier) >= 5 THEN 'Elevated Volatility'
        ELSE 'Normal Regime'
    END AS volatility_flag
FROM fact_daily_prices p
INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
GROUP BY c.commodity_name, p.year
ORDER BY c.commodity_name, p.year;
