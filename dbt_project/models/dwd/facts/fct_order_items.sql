{{
    config(
        materialized='incremental',
        unique_key='order_item_key',
        tags=['fact', 'order_items']
    )
}}

/*
    Order Items Fact Table
    
    This model creates a fact table for order line items with incremental loading.
    Links to order, product dimensions.
*/

WITH source AS (
    SELECT * FROM {{ source('ods', 'ods_order_items') }}
    
    {% if is_incremental() %}
    -- Only load new or updated records
    WHERE _ods_load_timestamp > (SELECT MAX(dbt_updated_at) FROM {{ this }})
    {% endif %}
),

final AS (
    SELECT
        -- Surrogate key
        {{ dbt_utils.generate_surrogate_key(['order_item_id']) }} AS order_item_key,
        
        -- Natural key
        order_item_id,
        
        -- Foreign keys
        {{ dbt_utils.generate_surrogate_key(['order_id']) }} AS order_key,
        {{ dbt_utils.generate_surrogate_key(['product_id']) }} AS product_key,
        
        -- Measures
        quantity,
        unit_price,
        quantity * unit_price AS extended_amount,
        
        -- Metadata
        created_at,
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM source
)

SELECT * FROM final
