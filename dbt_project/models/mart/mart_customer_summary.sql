{{
    config(
        materialized='table',
        tags=['mart', 'customer', 'summary']
    )
}}

/*
    Customer Summary Mart
    
    This mart provides customer-level summary metrics for analysis.
    Used by Quicksight for customer analytics dashboards.
*/

WITH orders AS (
    SELECT * FROM {{ ref('fct_orders') }}
    WHERE status NOT IN ('CANCELLED', 'REFUNDED')
),

users AS (
    SELECT * FROM {{ ref('dim_user') }}
    WHERE is_current = TRUE
),

customer_metrics AS (
    SELECT
        o.user_key,
        MIN(o.order_date) AS first_order_date,
        MAX(o.order_date) AS last_order_date,
        COUNT(DISTINCT o.order_key) AS total_orders,
        SUM(o.total_amount) AS total_revenue,
        AVG(o.total_amount) AS avg_order_value,
        SUM(o.item_count) AS total_items_purchased
    FROM orders o
    GROUP BY o.user_key
),

final AS (
    SELECT
        u.user_key,
        u.user_id,
        u.full_name,
        u.email,
        u.created_at AS user_created_at,
        
        cm.first_order_date,
        cm.last_order_date,
        COALESCE(cm.total_orders, 0) AS total_orders,
        COALESCE(cm.total_revenue, 0) AS total_revenue,
        COALESCE(cm.avg_order_value, 0) AS avg_order_value,
        COALESCE(cm.total_items_purchased, 0) AS total_items_purchased,
        
        -- Customer lifetime value (same as total revenue in this simple model)
        COALESCE(cm.total_revenue, 0) AS customer_lifetime_value,
        
        -- Customer segmentation
        CASE
            WHEN cm.total_orders IS NULL THEN 'New'
            WHEN cm.total_orders = 1 THEN 'One-time'
            WHEN cm.total_orders BETWEEN 2 AND 5 THEN 'Occasional'
            WHEN cm.total_orders BETWEEN 6 AND 10 THEN 'Regular'
            WHEN cm.total_orders > 10 THEN 'VIP'
            ELSE 'Unknown'
        END AS customer_segment,
        
        -- Recency (days since last order)
        CASE
            WHEN cm.last_order_date IS NOT NULL
            THEN CURRENT_DATE - cm.last_order_date::DATE
            ELSE NULL
        END AS days_since_last_order,
        
        -- Active status
        CASE
            WHEN cm.last_order_date IS NULL THEN FALSE
            WHEN CURRENT_DATE - cm.last_order_date::DATE <= 90 THEN TRUE
            ELSE FALSE
        END AS is_active_customer,
        
        -- Rank by revenue
        RANK() OVER (ORDER BY cm.total_revenue DESC) AS revenue_rank,
        
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM users u
    LEFT JOIN customer_metrics cm ON u.user_key = cm.user_key
)

SELECT * FROM final
ORDER BY total_revenue DESC
