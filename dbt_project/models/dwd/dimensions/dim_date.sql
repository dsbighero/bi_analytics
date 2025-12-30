{{
    config(
        materialized='table',
        tags=['dimension', 'date']
    )
}}

/*
    Date Dimension
    
    This model creates a comprehensive date dimension table for time-based analysis.
    Generates dates from start to end date with various calendar attributes.
*/

WITH date_spine AS (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2020-01-01' as date)",
        end_date="cast('2030-12-31' as date)"
    )}}
),

final AS (
    SELECT
        -- Surrogate key (YYYYMMDD format)
        TO_CHAR(date_day, 'YYYYMMDD')::INTEGER AS date_key,
        
        -- Actual date
        date_day AS date_actual,
        
        -- Year attributes
        EXTRACT(YEAR FROM date_day) AS year,
        EXTRACT(QUARTER FROM date_day) AS quarter,
        
        -- Month attributes
        EXTRACT(MONTH FROM date_day) AS month,
        TO_CHAR(date_day, 'Month') AS month_name,
        TO_CHAR(date_day, 'Mon') AS month_name_short,
        
        -- Week attributes
        EXTRACT(WEEK FROM date_day) AS week,
        EXTRACT(ISOYEAR FROM date_day) AS iso_year,
        EXTRACT(WEEK FROM date_day) AS iso_week,
        
        -- Day attributes
        EXTRACT(DAY FROM date_day) AS day_of_month,
        EXTRACT(DOY FROM date_day) AS day_of_year,
        EXTRACT(ISODOW FROM date_day) AS day_of_week,  -- 1 = Monday, 7 = Sunday
        TO_CHAR(date_day, 'Day') AS day_name,
        TO_CHAR(date_day, 'Dy') AS day_name_short,
        
        -- Flags
        CASE WHEN EXTRACT(ISODOW FROM date_day) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend,
        FALSE AS is_holiday,  -- Placeholder, can be enhanced with holiday logic
        
        -- Fiscal calendar (example: fiscal year starts in Apr)
        CASE 
            WHEN EXTRACT(MONTH FROM date_day) >= 4 
            THEN EXTRACT(YEAR FROM date_day)
            ELSE EXTRACT(YEAR FROM date_day) - 1
        END AS fiscal_year,
        
        CASE
            WHEN EXTRACT(MONTH FROM date_day) >= 4 
            THEN EXTRACT(MONTH FROM date_day) - 3
            ELSE EXTRACT(MONTH FROM date_day) + 9
        END AS fiscal_month
        
    FROM date_spine
)

SELECT * FROM final
