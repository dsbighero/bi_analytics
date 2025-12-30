{{
    config(
        materialized='incremental',
        unique_key='order_key',
        tags=['fact', 'orders']
    )
}}

/*
    Order Fact Table
    
    This model creates a fact table for orders with incremental loading.
    Links to user and date dimensions.
*/

WITH source AS (
    SELECT * FROM {{ source('ods', 'ods_orders') }}
    
    {% if is_incremental() %}
    -- Only load new or updated records
    WHERE _ods_load_timestamp > (SELECT MAX(dbt_updated_at) FROM {{ this }})
    {% endif %}
),

order_items_agg AS (
    SELECT
        order_id,
        COUNT(*) AS item_count
    FROM {{ source('ods', 'ods_order_items') }}
    GROUP BY order_id
),

final AS (
    SELECT
        -- Surrogate key
        {{ dbt_utils.generate_surrogate_key(['s.order_id']) }} AS order_key,
        
        -- Natural key
        s.order_id,
        
        -- Foreign keys
        {{ dbt_utils.generate_surrogate_key(['s.user_id']) }} AS user_key,
        TO_CHAR(s.order_date, 'YYYYMMDD')::INTEGER AS order_date_key,
        
        -- Degenerate dimensions
        s.status,
        
        -- Measures
        s.order_date,
        s.total_amount,
        COALESCE(oi.item_count, 0) AS item_count,
        
        -- Metadata
        s.created_at,
        s.updated_at,
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM source s
    LEFT JOIN order_items_agg oi ON s.order_id = oi.order_id
)

SELECT * FROM final
