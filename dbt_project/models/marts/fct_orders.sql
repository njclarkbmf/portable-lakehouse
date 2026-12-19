WITH enriched AS (
    SELECT *
    FROM {{ ref('int_orders_enriched') }}
)

SELECT
    order_date,
    COUNT(*) AS order_count,
    CAST(ROUND(SUM(recognized_revenue), 2) AS DECIMAL(12, 2)) AS revenue,
    CAST(ROUND(AVG(amount), 2) AS DECIMAL(12, 2)) AS avg_order_value
FROM enriched
GROUP BY order_date
ORDER BY order_date
