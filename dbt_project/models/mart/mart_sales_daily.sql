{{
    config(
        materialized='table',
        tags=['mart', 'sales', 'daily']
    )
}}

/*
    Daily Sales Mart
    
    This mart provides daily aggregated sales metrics for reporting and analysis.
    Used by Quicksight dashboards for daily performance tracking.
*/

WITH orders AS (
    SELECT * FROM {{ ref('fct_orders') }}
),

dates AS (
    SELECT * FROM {{ ref('dim_date') }}
),

daily_aggregates AS (
    SELECT
        o.order_date_key,
        COUNT(DISTINCT o.order_key) AS total_orders,
        SUM(o.total_amount) AS total_revenue,
        SUM(o.item_count) AS total_items,
        AVG(o.total_amount) AS avg_order_value,
        COUNT(DISTINCT o.user_key) AS unique_customers
    FROM orders o
    WHERE o.status NOT IN ('CANCELLED', 'REFUNDED')  -- Exclude cancelled/refunded orders
    GROUP BY o.order_date_key
),

final AS (
    SELECT
        d.date_key,
        d.date_actual,
        d.year,
        d.quarter,
        d.month,
        d.month_name,
        d.week,
        d.day_of_week,
        d.day_name,
        d.is_weekend,
        
        COALESCE(da.total_orders, 0) AS total_orders,
        COALESCE(da.total_revenue, 0) AS total_revenue,
        COALESCE(da.total_items, 0) AS total_items,
        COALESCE(da.avg_order_value, 0) AS avg_order_value,
        COALESCE(da.unique_customers, 0) AS unique_customers,
        
        -- Running totals (year-to-date)
        SUM(COALESCE(da.total_revenue, 0)) OVER (
            PARTITION BY d.year 
            ORDER BY d.date_actual 
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS ytd_revenue,
        
        -- Moving averages (7-day)
        AVG(COALESCE(da.total_revenue, 0)) OVER (
            ORDER BY d.date_actual 
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS ma_7d_revenue,
        
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM dates d
    LEFT JOIN daily_aggregates da ON d.date_key = da.order_date_key
    WHERE d.date_actual >= '2024-01-01'  -- Adjust as needed
)

SELECT * FROM final
ORDER BY date_actual DESC
