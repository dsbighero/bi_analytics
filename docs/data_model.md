# Data Model Documentation

## Overview

The BI Analytics data warehouse implements a dimensional modeling approach with three distinct layers: ODS, DWD, and Mart. This document describes the data models in each layer.

## Layer Architecture

```mermaid
graph LR
    A[ODS Layer<br/>Raw Data] --> B[DWD Layer<br/>Dimensions & Facts]
    B --> C[Mart Layer<br/>Aggregations]
    C --> D[Quicksight<br/>Dashboards]
```

## ODS Layer (Operational Data Store)

### Purpose
Store raw data as-is from source systems with minimal transformation.

### Tables

#### ods_users
Source user data from operational system.

| Column | Type | Description |
|--------|------|-------------|
| user_id | INTEGER | Primary key |
| email | VARCHAR | User email |
| first_name | VARCHAR | First name |
| last_name | VARCHAR | Last name |
| created_at | TIMESTAMP | Account creation time |
| updated_at | TIMESTAMP | Last update time |
| _ods_load_timestamp | TIMESTAMP | ODS load time |
| _ods_source_table | VARCHAR | Source table name |
| _ods_source_system | VARCHAR | Source system ID |

#### ods_products
Source product data.

| Column | Type | Description |
|--------|------|-------------|
| product_id | INTEGER | Primary key |
| product_name | VARCHAR | Product name |
| category | VARCHAR | Product category |
| price | DECIMAL | Product price |
| created_at | TIMESTAMP | Record creation time |
| updated_at | TIMESTAMP | Last update time |
| _ods_load_timestamp | TIMESTAMP | ODS load time |
| _ods_source_table | VARCHAR | Source table name |
| _ods_source_system | VARCHAR | Source system ID |

#### ods_orders
Source order data.

| Column | Type | Description |
|--------|------|-------------|
| order_id | INTEGER | Primary key |
| user_id | INTEGER | Foreign key to users |
| order_date | TIMESTAMP | Order date |
| total_amount | DECIMAL | Total order amount |
| status | VARCHAR | Order status |
| created_at | TIMESTAMP | Record creation time |
| updated_at | TIMESTAMP | Last update time |
| _ods_load_timestamp | TIMESTAMP | ODS load time |
| _ods_source_table | VARCHAR | Source table name |
| _ods_source_system | VARCHAR | Source system ID |

#### ods_order_items
Source order line items.

| Column | Type | Description |
|--------|------|-------------|
| order_item_id | INTEGER | Primary key |
| order_id | INTEGER | Foreign key to orders |
| product_id | INTEGER | Foreign key to products |
| quantity | INTEGER | Quantity ordered |
| unit_price | DECIMAL | Price per unit |
| created_at | TIMESTAMP | Record creation time |
| _ods_load_timestamp | TIMESTAMP | ODS load time |
| _ods_source_table | VARCHAR | Source table name |
| _ods_source_system | VARCHAR | Source system ID |

## DWD Layer (Data Warehouse Detail)

### Purpose
Cleaned, conformed, and integrated data in dimensional model format.

### Entity Relationship Diagram

```mermaid
erDiagram
    dim_user ||--o{ fct_orders : "places"
    dim_product ||--o{ fct_order_items : "contains"
    dim_date ||--o{ fct_orders : "ordered_on"
    fct_orders ||--o{ fct_order_items : "has"
    
    dim_user {
        varchar user_key PK
        int user_id NK
        varchar email
        varchar full_name
        timestamp valid_from
        timestamp valid_to
        boolean is_current
    }
    
    dim_product {
        varchar product_key PK
        int product_id NK
        varchar product_name
        varchar category
        decimal price
    }
    
    dim_date {
        int date_key PK
        date date_actual
        int year
        int month
        varchar month_name
    }
    
    fct_orders {
        varchar order_key PK
        int order_id NK
        varchar user_key FK
        int order_date_key FK
        decimal total_amount
        int item_count
    }
    
    fct_order_items {
        varchar order_item_key PK
        int order_item_id NK
        varchar order_key FK
        varchar product_key FK
        int quantity
        decimal extended_amount
    }
```

### Dimensions

#### dim_user
User dimension with SCD Type 2 tracking.

**dbt Model**: `models/dwd/dimensions/dim_user.sql`

| Column | Type | Description | Key Type |
|--------|------|-------------|----------|
| user_key | VARCHAR | Surrogate key | PK |
| user_id | INTEGER | Natural key | NK |
| email | VARCHAR | User email | |
| full_name | VARCHAR | Full name | |
| first_name | VARCHAR | First name | |
| last_name | VARCHAR | Last name | |
| valid_from | TIMESTAMP | SCD start date | |
| valid_to | TIMESTAMP | SCD end date | |
| is_current | BOOLEAN | Current version flag | |
| created_at | TIMESTAMP | Record creation | |
| updated_at | TIMESTAMP | Last update | |
| dbt_updated_at | TIMESTAMP | dbt refresh time | |

**Business Rules**:
- Tracks historical changes to user attributes
- `is_current = TRUE` for latest version
- Surrogate key format: MD5(user_id || updated_at)

#### dim_product
Product dimension.

**dbt Model**: `models/dwd/dimensions/dim_product.sql`

| Column | Type | Description | Key Type |
|--------|------|-------------|----------|
| product_key | VARCHAR | Surrogate key | PK |
| product_id | INTEGER | Natural key | NK |
| product_name | VARCHAR | Product name | |
| category | VARCHAR | Product category | |
| subcategory | VARCHAR | Product subcategory | |
| price | DECIMAL | Current price | |
| is_active | BOOLEAN | Active status | |
| created_at | TIMESTAMP | Record creation | |
| updated_at | TIMESTAMP | Last update | |
| dbt_updated_at | TIMESTAMP | dbt refresh time | |

**Business Rules**:
- Current snapshot only (no history)
- `is_active` based on price > 0
- Subcategory parsed from category field

#### dim_date
Date dimension for time-based analysis.

**dbt Model**: `models/dwd/dimensions/dim_date.sql`

| Column | Type | Description |
|--------|------|-------------|
| date_key | INTEGER | Surrogate key (YYYYMMDD) |
| date_actual | DATE | Actual date |
| year | INTEGER | Year |
| quarter | INTEGER | Quarter (1-4) |
| month | INTEGER | Month (1-12) |
| month_name | VARCHAR | Month name |
| week | INTEGER | Week of year |
| day_of_month | INTEGER | Day of month |
| day_of_week | INTEGER | Day of week (1=Mon) |
| day_name | VARCHAR | Day name |
| is_weekend | BOOLEAN | Weekend flag |
| is_holiday | BOOLEAN | Holiday flag |
| fiscal_year | INTEGER | Fiscal year |
| fiscal_month | INTEGER | Fiscal month |

**Business Rules**:
- Covers 2020-01-01 to 2030-12-31
- Fiscal year starts in April
- Weekend: Saturday & Sunday

### Facts

#### fct_orders
Order fact table with incremental loading.

**dbt Model**: `models/dwd/facts/fct_orders.sql`

| Column | Type | Description | Key Type |
|--------|------|-------------|----------|
| order_key | VARCHAR | Surrogate key | PK |
| order_id | INTEGER | Natural key | NK |
| user_key | VARCHAR | User dimension FK | FK |
| order_date_key | INTEGER | Date dimension FK | FK |
| order_date | TIMESTAMP | Order timestamp | |
| total_amount | DECIMAL | Total order amount | Measure |
| item_count | INTEGER | Number of items | Measure |
| status | VARCHAR | Order status | Degenerate |
| created_at | TIMESTAMP | Record creation | |
| updated_at | TIMESTAMP | Last update | |
| dbt_updated_at | TIMESTAMP | dbt refresh time | |

**Business Rules**:
- Incremental loading based on `_ods_load_timestamp`
- Excludes CANCELLED and REFUNDED status in marts
- One row per order

#### fct_order_items
Order line items fact table.

**dbt Model**: `models/dwd/facts/fct_order_items.sql`

| Column | Type | Description | Key Type |
|--------|------|-------------|----------|
| order_item_key | VARCHAR | Surrogate key | PK |
| order_item_id | INTEGER | Natural key | NK |
| order_key | VARCHAR | Order fact FK | FK |
| product_key | VARCHAR | Product dimension FK | FK |
| quantity | INTEGER | Quantity ordered | Measure |
| unit_price | DECIMAL | Price per unit | Measure |
| extended_amount | DECIMAL | Total line amount | Measure |
| created_at | TIMESTAMP | Record creation | |
| dbt_updated_at | TIMESTAMP | dbt refresh time | |

**Business Rules**:
- Incremental loading
- `extended_amount = quantity * unit_price`
- One row per order line item

## Mart Layer (Data Marts)

### Purpose
Business-specific aggregations optimized for reporting.

### Marts

#### mart_sales_daily
Daily sales performance metrics.

**dbt Model**: `models/mart/mart_sales_daily.sql`

| Column | Type | Description |
|--------|------|-------------|
| date_key | INTEGER | Date dimension FK (PK) |
| date_actual | DATE | Actual date |
| year | INTEGER | Year |
| quarter | INTEGER | Quarter |
| month | INTEGER | Month |
| month_name | VARCHAR | Month name |
| total_orders | INTEGER | Number of orders |
| total_revenue | DECIMAL | Total revenue |
| total_items | INTEGER | Total items sold |
| avg_order_value | DECIMAL | Average order value |
| unique_customers | INTEGER | Unique customers |
| ytd_revenue | DECIMAL | Year-to-date revenue |
| ma_7d_revenue | DECIMAL | 7-day moving average |

**Business Logic**:
- Excludes cancelled/refunded orders
- Window functions for YTD and MA
- Left join to dates for zero-sales days

**Quicksight Usage**:
- Daily sales dashboard
- Trend analysis
- YoY comparisons

#### mart_product_performance
Product performance analytics.

**dbt Model**: `models/mart/mart_product_performance.sql`

| Column | Type | Description |
|--------|------|-------------|
| product_key | VARCHAR | Product dimension FK (PK) |
| product_id | INTEGER | Natural product ID |
| product_name | VARCHAR | Product name |
| category | VARCHAR | Product category |
| total_quantity_sold | INTEGER | Total quantity sold |
| total_revenue | DECIMAL | Total revenue |
| order_count | INTEGER | Number of orders |
| avg_unit_price | DECIMAL | Average selling price |
| unique_customers | INTEGER | Unique customers |
| revenue_per_order | DECIMAL | Revenue per order |
| revenue_per_customer | DECIMAL | Revenue per customer |
| revenue_rank | INTEGER | Overall revenue rank |
| category_revenue_rank | INTEGER | Category revenue rank |

**Business Logic**:
- Lifetime metrics per product
- Rankings by revenue
- Left join to products for zero-sales products

**Quicksight Usage**:
- Product performance dashboard
- Category analysis
- Top sellers reports

####mart_customer_summary
Customer analytics and segmentation.

**dbt Model**: `models/mart/mart_customer_summary.sql`

| Column | Type | Description |
|--------|------|-------------|
| user_key | VARCHAR | User dimension FK (PK) |
| user_id | INTEGER | Natural user ID |
| full_name | VARCHAR | Full name |
| email | VARCHAR | Email |
| first_order_date | DATE | First order date |
| last_order_date | DATE | Most recent order date |
| total_orders | INTEGER | Total orders |
| total_revenue | DECIMAL | Total revenue |
| avg_order_value | DECIMAL | Average order value |
| customer_lifetime_value | DECIMAL | CLV |
| customer_segment | VARCHAR | Segment (New/VIP/etc) |
| days_since_last_order | INTEGER | Recency |
| is_active_customer | BOOLEAN | Active if < 90 days |
| revenue_rank | INTEGER | Revenue ranking |

**Business Logic**:
- **Segmentation**:
  - New: No orders
  - One-time: 1 order
  - Occasional: 2-5 orders
  - Regular: 6-10 orders
  - VIP: 10+ orders
- **Active**: Last order within 90 days

**Quicksight Usage**:
- Customer analytics dashboard
- Segmentation analysis
- Retention reports

## Data Quality

### dbt Tests

#### Source Tests
- Unique: Primary keys
- Not null: Required fields
- Freshness: Data within 48 hours

#### Model Tests
- Referential integrity: FK relationships
- Accepted values: Status fields
- Custom tests: Business rules

### Test Execution

```bash
# Run all tests
dbt test

# Run tests for specific model
dbt test --models mart_sales_daily

# Run only schema tests
dbt test --schema
```

## Naming Conventions

### General Rules
- Lowercase with underscores
- Descriptive names
- Consistent prefixes

### Prefixes
- `ods_`: ODS layer tables
- `dim_`: Dimension tables
- `fct_`: Fact tables
- `mart_`: Mart tables

### Keys
- `*_key`: Surrogate keys (PK/FK)
- `*_id`: Natural keys from source

## Lineage

### Data Lineage Graph

```mermaid
graph TD
    A1[ods_users] --> B1[dim_user]
    A2[ods_products] --> B2[dim_product]
    B3[dim_date] --> C1[mart_sales_daily]
    A3[ods_orders] --> B4[fct_orders]
    A4[ods_order_items] --> B5[fct_order_items]
    B1 --> B4
    B3 --> B4
    B4 --> C1
    B4 --> C2[mart_customer_summary]
    B5 --> C3[mart_product_performance]
    B2 --> C3
    B1 --> C2
```

View complete lineage:
```bash
dbt docs generate
dbt docs serve
```

## Performance Optimization

### Indexing Strategy

```sql
-- ODS layer
CREATE INDEX idx_ods_users_updated_at ON ods_users(updated_at);
CREATE INDEX idx_ods_orders_user_id ON ods_orders(user_id);

-- DWD layer
CREATE INDEX idx_fct_orders_user_key ON fct_orders(user_key);
CREATE INDEX idx_fct_orders_date_key ON fct_orders(order_date_key);
CREATE INDEX idx_fct_order_items_product_key ON fct_order_items(product_key);

-- Mart layer (typically not needed for pre-aggregated tables)
```

### Materialization Strategy

| Layer | Model Type | Materialization | Rationale |
|-------|-----------|-----------------|-----------|
| ODS | Sources | Table | Direct from Glue |
| DWD | Dimensions | Table | Lookups |
| DWD | Facts | Incremental | Large volume |
| Mart | Aggregations | Table | Fast queries |

## Maintenance

### Regular Tasks

1. **Vacuum**: Weekly on fact tables
2. **Analyze**: After each dbt run
3. **Archive**: Monthly for old ODS data
4. **Audit**: Quarterly data quality review

### Commands

```sql
-- Vacuum and analyze
VACUUM ANALYZE dwd.fct_orders;

-- Check table size
SELECT pg_size_pretty(pg_total_relation_size('dwd.fct_orders'));
```
