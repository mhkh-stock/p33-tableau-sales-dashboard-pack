-- P33 — 03_channel.sql: the channel AND region story, per month and
-- first half vs second half. Builds channel_monthly and region_monthly
-- (the workbook's Channels & Regions sheet reads them, and the Tableau
-- "Channel & Region" worksheet shows the same numbers).
-- Conversion % = orders / sessions, computed here from the loaded lines
-- and the sessions table — never typed.
-- The story these queries must show: Online conversion collapses in
-- August (1.6%) while sessions peak, September stays soft, Online +
-- Lahore drive the Q4 recovery, and Lahore is the biggest region but
-- the lowest-margin one.

DROP TABLE IF EXISTS channel_monthly;
DROP TABLE IF EXISTS region_monthly;

CREATE TABLE channel_monthly AS
SELECT
    f.month,
    f.channel,
    COUNT(DISTINCT f.order_id) AS orders,
    COUNT(*) AS sale_lines,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 2)
        AS net_revenue_pkr,
    ROUND(100.0 * SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END)
          / (SELECT net_revenue_pkr FROM monthly_kpi k
             WHERE k.month = f.month), 2) AS share_pct,
    mc.sessions,
    ROUND(100.0 * COUNT(DISTINCT f.order_id) / NULLIF(mc.sessions, 0), 2)
        AS conversion_pct
FROM fact_sales f
JOIN monthly_channels mc
    ON mc.month = f.month AND mc.channel = f.channel
GROUP BY f.month, f.channel
ORDER BY f.month, net_revenue_pkr DESC;

CREATE TABLE region_monthly AS
SELECT
    f.month,
    rg.region_name AS region,
    COUNT(DISTINCT f.order_id) AS orders,
    COUNT(*) AS sale_lines,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 2)
        AS net_revenue_pkr,
    ROUND(100.0 * SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END)
          / (SELECT net_revenue_pkr FROM monthly_kpi k
             WHERE k.month = f.month), 2) AS share_pct,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.gross_profit_pkr ELSE 0 END), 2)
        AS gross_profit_pkr,
    ROUND(100.0 * SUM(CASE WHEN f.returned = 0 THEN f.gross_profit_pkr ELSE 0 END)
          / NULLIF(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 0), 2)
        AS margin_pct,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END)
          / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value_pkr
FROM fact_sales f
JOIN dim_region rg ON rg.region_key = f.region_key
GROUP BY f.month, rg.region_name
ORDER BY f.month, net_revenue_pkr DESC;

-- monthly channel share (one row per month per channel)
SELECT month, channel, orders, net_revenue_pkr, share_pct,
       sessions, conversion_pct
FROM channel_monthly
ORDER BY month, net_revenue_pkr DESC;

-- annual mix by region: the counter-intuitive finding
SELECT
    rg.region_name AS region,
    COUNT(*) AS sale_lines,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 2)
        AS net_revenue_pkr,
    ROUND(100.0 * SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END)
          / (SELECT SUM(net_revenue_pkr) FROM monthly_kpi), 2)
        AS share_pct,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.gross_profit_pkr ELSE 0 END), 2)
        AS gross_profit_pkr,
    ROUND(100.0 * SUM(CASE WHEN f.returned = 0 THEN f.gross_profit_pkr ELSE 0 END)
          / NULLIF(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 0), 2)
        AS margin_pct
FROM fact_sales f
JOIN dim_region rg ON rg.region_key = f.region_key
GROUP BY rg.region_name
ORDER BY net_revenue_pkr DESC;

-- first half vs second half, by channel: the recovery driver
WITH half_totals AS (
    SELECT
        CASE WHEN month < '2026-07' THEN 'H1' ELSE 'H2' END AS half,
        SUM(net_revenue_pkr) AS half_revenue
    FROM monthly_kpi
    GROUP BY half
)
SELECT
    CASE WHEN c.month < '2026-07' THEN 'H1 (Jan–Jun)'
         ELSE 'H2 (Jul–Dec)' END AS half,
    c.channel,
    SUM(c.orders) AS orders,
    ROUND(SUM(c.net_revenue_pkr), 2) AS net_revenue_pkr,
    ROUND(100.0 * SUM(c.net_revenue_pkr) / h.half_revenue, 2) AS share_pct,
    SUM(c.sessions) AS sessions,
    ROUND(100.0 * SUM(c.orders) / NULLIF(SUM(c.sessions), 0), 2)
        AS conversion_pct
FROM channel_monthly c
JOIN half_totals h
    ON h.half = CASE WHEN c.month < '2026-07' THEN 'H1' ELSE 'H2' END
GROUP BY half, c.channel
ORDER BY half, net_revenue_pkr DESC;

-- first half vs second half, by region: Lahore's recovery
SELECT
    CASE WHEN r.month < '2026-07' THEN 'H1 (Jan–Jun)'
         ELSE 'H2 (Jul–Dec)' END AS half,
    r.region,
    SUM(r.orders) AS orders,
    ROUND(SUM(r.net_revenue_pkr), 2) AS net_revenue_pkr,
    ROUND(100.0 * SUM(r.gross_profit_pkr)
          / NULLIF(SUM(r.net_revenue_pkr), 0), 2) AS margin_pct
FROM region_monthly r
GROUP BY half, r.region
ORDER BY half, net_revenue_pkr DESC;

-- the dip, month by month: July vs August vs September, by channel
SELECT month, channel, orders, net_revenue_pkr, conversion_pct
FROM channel_monthly
WHERE month IN ('2026-07', '2026-08', '2026-09')
ORDER BY month, net_revenue_pkr DESC;
