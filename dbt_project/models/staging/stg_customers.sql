WITH source_customers AS (
    SELECT
        CAST(customer_id AS VARCHAR) AS customer_id,
        TRIM(CAST(customer_name AS VARCHAR)) AS customer_name,
        CAST(signup_date AS DATE) AS signup_date,
        UPPER(TRIM(CAST(country AS VARCHAR))) AS country,
        CAST(updated_at AS DATE) AS updated_at
    FROM {{ source('bronze', 'customers') }}
),

ranked AS (
    SELECT
        customer_id,
        customer_name,
        signup_date,
        country,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC, signup_date DESC
        ) AS row_num
    FROM source_customers
)

SELECT
    customer_id,
    customer_name,
    signup_date,
    country,
    updated_at
FROM ranked
WHERE row_num = 1
