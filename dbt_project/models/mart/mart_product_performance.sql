{{
    config(
        materialized='table',
        tags=['mart', 'product', 'performance']
    )
}}

/*
    Product Performance Mart
    
    This mart provides product-level performance metrics for analysis.
    Used by Quicksight for product performance dashboards.
*/

WITH order_items AS (
    SELECT * FROM {{ ref('fct_order_items') }}
),

products AS (
    SELECT * FROM {{ ref('dim_product') }}
),

orders AS (
    SELECT * FROM {{ ref('fct_orders') }}
    WHERE status NOT IN ('CANCELLED', 'REFUNDED')
),

product_metrics AS (
    SELECT
        oi.product_key,
        SUM(oi.quantity) AS total_quantity_sold,
        SUM(oi.extended_amount) AS total_revenue,
        COUNT(DISTINCT oi.order_key) AS order_count,
        AVG(oi.unit_price) AS avg_unit_price,
        MAX(o.order_date) AS last_sold_date,
        COUNT(DISTINCT o.user_key) AS unique_customers
    FROM order_items oi
    INNER JOIN orders o ON oi.order_key = o.order_key
    GROUP BY oi.product_key
),

final AS (
    SELECT
        p.product_key,
        p.product_id,
        p.product_name,
        p.category,
        p.subcategory,
        p.price AS current_price,
        p.is_active,
        
        COALESCE(pm.total_quantity_sold, 0) AS total_quantity_sold,
        COALESCE(pm.total_revenue, 0) AS total_revenue,
        COALESCE(pm.order_count, 0) AS order_count,
        COALESCE(pm.avg_unit_price, 0) AS avg_unit_price,
        COALESCE(pm.unique_customers, 0) AS unique_customers,
        pm.last_sold_date,
        
        -- Derived metrics
        CASE 
            WHEN pm.order_count > 0 
            THEN pm.total_revenue / NULLIF(pm.order_count, 0)
            ELSE 0 
        END AS revenue_per_order,
        
        CASE
            WHEN pm.unique_customers > 0
            THEN pm.total_revenue / NULLIF(pm.unique_customers, 0)
            ELSE 0
        END AS revenue_per_customer,
        
        -- Rank by revenue
        RANK() OVER (ORDER BY pm.total_revenue DESC) AS revenue_rank,
        RANK() OVER (PARTITION BY p.category ORDER BY pm.total_revenue DESC) AS category_revenue_rank,
        
        CURRENT_TIMESTAMP AS dbt_updated_at
        
    FROM products p
    LEFT JOIN product_metrics pm ON p.product_key = pm.product_key
)

SELECT * FROM final
ORDER BY total_revenue DESC
