WITH source_orders AS (
    SELECT *
    FROM {{ source('bronze', 'orders') }}
)

SELECT
    CAST(order_id AS VARCHAR) AS order_id,
    CAST(customer_id AS VARCHAR) AS customer_id,
    CAST(order_date AS DATE) AS order_date,
    CAST(amount AS DECIMAL(12, 2)) AS amount,
    UPPER(TRIM(CAST(status AS VARCHAR))) AS status
FROM source_orders
