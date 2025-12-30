{{
    config(
        materialized='table',
        tags=['dimension', 'user']
    )
}}

/*
    User Dimension - SCD Type 2
    
    This model creates a slowly changing dimension for users,
    tracking historical changes to user attributes.
*/

WITH source AS (
    SELECT * FROM {{ source('ods', 'ods_users') }}
),

deduplicated AS (
    SELECT
        user_id,
        email,
        first_name,
        last_name,
        created_at,
        updated_at,
        _ods_load_timestamp,
        ROW_NUMBER() OVER (
            PARTITION BY user_id 
            ORDER BY _ods_load_timestamp DESC
        ) AS rn
    FROM source
),

current_records AS (
    SELECT
        user_id,
        email,
        first_name,
        last_name,
        created_at,
        updated_at,
        _ods_load_timestamp
    FROM deduplicated
    WHERE rn = 1
),

final AS (
    SELECT
        -- Surrogate key
        {{ dbt_utils.generate_surrogate_key(['user_id', 'updated_at']) }} AS user_key,
        
        -- Natural key
        user_id,
        
        -- Attributes
        email,
        CONCAT(first_name, ' ', last_name) AS full_name,
        first_name,
        last_name,
        
        -- SCD Type 2 columns
        updated_at AS valid_from,
        NULL::TIMESTAMP AS valid_to,
        TRUE AS is_current,
        
        -- Metadata
        created_at,
        updated_at,
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM current_records
)

SELECT * FROM final
