-- P33 — 05_top_products.sql: the products that carry the year.
-- Top products by annual net revenue, then first half vs second
-- half for each of the top 5 — so the Tableau dashboard's
-- "Category Mix" worksheet and the report's top-5 chart both read
-- the same table. A product that falls in H2 after the August dip
-- is shown falling, not hidden.

-- top 10 products by annual net revenue
SELECT
    p.product_name,
    p.category,
    COUNT(*) AS sale_lines,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 2)
        AS net_revenue_pkr,
    ROUND(100.0 * SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END)
          / (SELECT SUM(net_revenue_pkr) FROM monthly_kpi), 2)
        AS share_pct,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.gross_profit_pkr ELSE 0 END), 2)
        AS gross_profit_pkr
FROM fact_sales f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product_name, p.category
ORDER BY net_revenue_pkr DESC
LIMIT 10;

-- top 5 products, first half vs second half
SELECT
    p.product_name,
    p.category,
    ROUND(SUM(CASE WHEN f.returned = 0 AND f.month < (SELECT month FROM monthly_kpi ORDER BY month LIMIT 1 OFFSET (SELECT COUNT(*) / 2 FROM monthly_kpi))
                   THEN f.line_amount_pkr ELSE 0 END), 2) AS h1_revenue_pkr,
    ROUND(SUM(CASE WHEN f.returned = 0 AND f.month >= (SELECT month FROM monthly_kpi ORDER BY month LIMIT 1 OFFSET (SELECT COUNT(*) / 2 FROM monthly_kpi))
                   THEN f.line_amount_pkr ELSE 0 END), 2) AS h2_revenue_pkr,
    ROUND(SUM(CASE WHEN f.returned = 0 THEN f.line_amount_pkr ELSE 0 END), 2)
        AS annual_revenue_pkr,
    ROUND(100.0 * (SUM(CASE WHEN f.returned = 0 AND f.month >= (SELECT month FROM monthly_kpi ORDER BY month LIMIT 1 OFFSET (SELECT COUNT(*) / 2 FROM monthly_kpi))
                            THEN f.line_amount_pkr ELSE 0 END)
                   - SUM(CASE WHEN f.returned = 0 AND f.month < (SELECT month FROM monthly_kpi ORDER BY month LIMIT 1 OFFSET (SELECT COUNT(*) / 2 FROM monthly_kpi))
                              THEN f.line_amount_pkr ELSE 0 END))
          / NULLIF(SUM(CASE WHEN f.returned = 0 AND f.month < (SELECT month FROM monthly_kpi ORDER BY month LIMIT 1 OFFSET (SELECT COUNT(*) / 2 FROM monthly_kpi))
                             THEN f.line_amount_pkr ELSE 0 END), 0), 1)
        AS h2_vs_h1_pct
FROM fact_sales f
JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product_name, p.category
ORDER BY annual_revenue_pkr DESC
LIMIT 5;
