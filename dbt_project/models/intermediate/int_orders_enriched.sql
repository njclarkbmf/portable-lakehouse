WITH orders AS (
    SELECT *
    FROM {{ ref('stg_orders') }}
),

customers AS (
    SELECT *
    FROM {{ ref('stg_customers') }}
)

SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.country,
    c.signup_date,
    o.order_date,
    o.amount,
    o.status,
    CASE
        WHEN o.status = 'COMPLETED' THEN o.amount
        ELSE CAST(0 AS DECIMAL(12, 2))
    END AS recognized_revenue
FROM orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id
