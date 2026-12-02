-- SQL Aggregations for Food Commodity Market Analysis
-- Covers: Monthly Trends, Quarterly FX Impact Attribution, Annual Regimes, Top Spike Shocks, and Global Production/Trade

-- 1. Monthly Price, Macro/Freight Proxy & MoM % Change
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
        ROUND(AVG(fx.usd_inr), 2) AS avg_usd_inr,
        ROUND(AVG(fx.crude_oil_usd_bbl), 2) AS avg_crude_usd_bbl,
        ROUND(AVG(p.roll_vol_30d_ann_pct), 2) AS avg_ann_vol_pct
    FROM fact_daily_prices p
    INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
    LEFT JOIN dim_fx_macro fx ON p.date = fx.date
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
    avg_crude_usd_bbl,
    avg_ann_vol_pct,
    ROUND(
        (avg_usd_mt - LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY year_month))
        * 100.0 / NULLIF(LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY year_month), 0),
        2
    ) AS mom_usd_pct_change
FROM monthly_base
ORDER BY commodity_name, year_month;

-- 2. Quarterly Price Summary & FX Impact Attribution (USD Move vs INR Local Move)
WITH quarterly_base AS (
    SELECT
        c.commodity_name,
        c.category,
        p.quarter,
        COUNT(*) AS trading_days,
        ROUND(AVG(p.price_usd_mt), 2) AS avg_usd_mt,
        ROUND(AVG(p.price_inr_mt), 2) AS avg_inr_mt,
        ROUND(AVG(p.price_aud_mt), 2) AS avg_aud_mt,
        ROUND(AVG(p.price_brl_mt), 2) AS avg_brl_mt,
        SUM(p.is_return_z_outlier) AS spike_days
    FROM fact_daily_prices p
    INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
    GROUP BY c.commodity_name, c.category, p.quarter
),
with_lags AS (
    SELECT
        *,
        ROUND(
            (avg_usd_mt - LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY quarter))
            * 100.0 / NULLIF(LAG(avg_usd_mt) OVER (PARTITION BY commodity_name ORDER BY quarter), 0),
            2
        ) AS qoq_usd_pct,
        ROUND(
            (avg_inr_mt - LAG(avg_inr_mt) OVER (PARTITION BY commodity_name ORDER BY quarter))
            * 100.0 / NULLIF(LAG(avg_inr_mt) OVER (PARTITION BY commodity_name ORDER BY quarter), 0),
            2
        ) AS qoq_inr_pct
    FROM quarterly_base
)
SELECT
    commodity_name,
    category,
    quarter,
    trading_days,
    avg_usd_mt,
    avg_inr_mt,
    avg_aud_mt,
    avg_brl_mt,
    spike_days,
    qoq_usd_pct,
    qoq_inr_pct,
    ROUND(qoq_inr_pct - qoq_usd_pct, 2) AS fx_inr_impact_pp
FROM with_lags
ORDER BY commodity_name, quarter;

-- 3. Annual Price & Volatility Regime Audit
SELECT
    c.commodity_name,
    p.year,
    COUNT(*) AS total_days,
    ROUND(AVG(p.price_usd_mt), 2) AS avg_usd_mt,
    ROUND(AVG(p.roll_vol_30d_ann_pct), 2) AS avg_ann_vol_pct,
    SUM(p.is_price_iqr_outlier) AS iqr_outlier_days,
    SUM(p.is_return_z_outlier) AS return_spike_days,
    CASE
        WHEN AVG(p.roll_vol_30d_ann_pct) >= 30.0 OR SUM(p.is_return_z_outlier) >= 5 THEN 'High Volatility'
        WHEN AVG(p.roll_vol_30d_ann_pct) >= 20.0 THEN 'Moderate Volatility'
        ELSE 'Low Volatility'
    END AS volatility_regime
FROM fact_daily_prices p
INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
GROUP BY c.commodity_name, p.year
ORDER BY c.commodity_name, p.year;

-- 4. Top 3 Daily Return Shocks per Commodity (Window RANK)
WITH ranked_shocks AS (
    SELECT
        c.commodity_name,
        p.date,
        p.price_usd_mt,
        p.daily_return_pct,
        p.return_zscore,
        RANK() OVER (PARTITION BY c.commodity_name ORDER BY ABS(p.return_zscore) DESC) AS shock_rank
    FROM fact_daily_prices p
    INNER JOIN dim_commodities c ON p.commodity_id = c.commodity_id
    WHERE p.daily_return_pct IS NOT NULL
)
SELECT
    commodity_name,
    shock_rank,
    date,
    price_usd_mt,
    daily_return_pct,
    return_zscore
FROM ranked_shocks
WHERE shock_rank <= 3
ORDER BY commodity_name, shock_rank;

-- 5. Latest Production & Food Trade Balance by Major Country (World Bank Data)
WITH latest_prod AS (
    SELECT
        country_iso3,
        MAX(CASE WHEN cereal_production_mmt IS NOT NULL THEN year END) AS latest_prod_year,
        MAX(CASE WHEN net_food_trade_balance_pp IS NOT NULL THEN year END) AS latest_trade_year
    FROM fact_production_trade
    GROUP BY country_iso3
)
SELECT
    dc.country_iso3,
    dc.country_name,
    dc.market_role,
    lp.latest_prod_year,
    fp.cereal_production_mmt,
    ROUND(fp.cereal_yield_kg_per_ha, 0) AS cereal_yield_kg_ha,
    lp.latest_trade_year,
    ROUND(ft.food_exports_pct_merchandise, 2) AS food_exports_pct,
    ROUND(ft.food_imports_pct_merchandise, 2) AS food_imports_pct,
    ft.net_food_trade_balance_pp
FROM dim_countries dc
INNER JOIN latest_prod lp ON dc.country_iso3 = lp.country_iso3
LEFT JOIN fact_production_trade fp
    ON dc.country_iso3 = fp.country_iso3 AND fp.year = lp.latest_prod_year
LEFT JOIN fact_production_trade ft
    ON dc.country_iso3 = ft.country_iso3 AND ft.year = lp.latest_trade_year
ORDER BY fp.cereal_production_mmt DESC;
