{{
    config(
        materialized='table',
        tags=['dimension', 'product']
    )
}}

/*
    Product Dimension
    
    This model creates a product dimension with current product information.
*/

WITH source AS (
    SELECT * FROM {{ source('ods', 'ods_products') }}
),

deduplicated AS (
    SELECT
        product_id,
        product_name,
        category,
        price,
        created_at,
        updated_at,
        _ods_load_timestamp,
        ROW_NUMBER() OVER (
            PARTITION BY product_id 
            ORDER BY _ods_load_timestamp DESC
        ) AS rn
    FROM source
),

current_records AS (
    SELECT
        product_id,
        product_name,
        category,
        price,
        created_at,
        updated_at
    FROM deduplicated
    WHERE rn = 1
),

final AS (
    SELECT
        -- Surrogate key
        {{ dbt_utils.generate_surrogate_key(['product_id']) }} AS product_key,
        
        -- Natural key
        product_id,
        
        -- Attributes
        product_name,
        category,
        SPLIT_PART(category, '/', 1) AS subcategory,  -- Example: parse subcategory
        price,
        
        -- Status
        CASE 
            WHEN price > 0 THEN TRUE 
            ELSE FALSE 
        END AS is_active,
        
        -- Metadata
        created_at,
        updated_at,
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM current_records
)

SELECT * FROM final
