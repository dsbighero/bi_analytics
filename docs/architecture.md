# BI Analytics Architecture

## Overview

The BI Analytics platform is a modern data warehouse solution built on AWS infrastructure, designed to transform raw operational data into actionable business insights.

## Architecture Diagram

```mermaid
graph TB
    subgraph "Source Systems"
        A1[PostgreSQL<br/>AI_Data Schema]
        A2[DocumentDB<br/>AI_Data Schema]
    end
    
    subgraph "ETL Layer - AWS Glue"
        B1[Glue Job<br/>ODS Ingestion]
        B2[Glue Connections]
        B3[Glue Scheduler]
    end
    
    subgraph "Data Warehouse - PostgreSQL"
        C1[ODS Layer<br/>Raw Data]
        C2[DWD Layer<br/>Dimensions & Facts]
        C3[Mart Layer<br/>Aggregations]
    end
    
    subgraph "Transformation Engine"
        D1[dbt Core<br/>SQL Models]
        D2[dbt Tests<br/>Data Quality]
    end
    
    subgraph "Reporting Layer"
        E1[AWS Quicksight<br/>Dashboards]
        E2[Ad-hoc Analysis]
    end
    
    A1 --> B1
    A2 --> B1
    B2 -.connection.-> B1
    B3 -.schedule.-> B1
    B1 --> C1
    C1 --> D1
    D1 --> C2
    C2 --> D1
    D1 --> C3
    D2 -.validate.-> C2
    D2 -.validate.-> C3
    C3 --> E1
    C3 --> E2
```

## Component Details

### 1. Source Systems

**Type**: PostgreSQL / DocumentDB  
**Schema**: AI_Data

Source systems contain operational data from business applications. Data is extracted using AWS Glue Python jobs.

**Key Characteristics**:
- Transactional databases optimized for OLTP
- Real-time operational data
- Multiple source tables with varying update frequencies

### 2. ETL Layer (AWS Glue)

**Technology**: AWS Glue with Python (not Spark)  
**Purpose**: Extract, transform, and load data from sources to ODS

**Components**:
- **Glue Jobs**: Python scripts for data ingestion
- **Glue Connections**: Secure database connections
- **Glue Scheduler**: Automated job orchestration
- **CloudWatch**: Logging and monitoring

**Features**:
- Incremental and full load strategies
- Metadata tracking
- Error handling and retry logic
- Connection pooling

### 3. Data Warehouse (PostgreSQL)

**Technology**: PostgreSQL  
**Purpose**: Centralized analytical data store

#### 3.1 ODS Layer (Operational Data Store)

**Purpose**: Raw data replica from source systems  
**Materialization**: Tables  
**Refresh**: Scheduled via Glue jobs

**Characteristics**:
- Minimal transformation
- Preserves source data structure
- Includes metadata columns:
  - `_ods_load_timestamp`: Load time
  - `_ods_source_table`: Source table name
  - `_ods_source_system`: Source system identifier

**Naming Convention**: `ods_<table_name>`

#### 3.2 DWD Layer (Data Warehouse Detail)

**Purpose**: Cleaned, conformed, and integrated data  
**Materialization**: Tables (dimensions), Incremental (facts)  
**Refresh**: dbt transformations

**Components**:
- **Dimensions**: Business entities (users, products, dates)
  - Naming: `dim_<entity>`
  - Examples: `dim_user`, `dim_product`, `dim_date`
  - May implement SCD Type 2 for historical tracking
- **Facts**: Business events (orders, order items)
  - Naming: `fct_<process>`
  - Examples: `fct_orders`, `fct_order_items`
  - Incremental loading for efficiency

**Characteristics**:
- Conformed dimensions across fact tables
- Referential integrity enforced
- Surrogate keys for all dimensions
- Comprehensive data quality tests

#### 3.3 Mart Layer (Data Marts)

**Purpose**: Business-specific aggregations and denormalized views  
**Materialization**: Tables or Views  
**Refresh**: dbt transformations

**Components**:
- `mart_sales_daily`: Daily sales aggregations
- `mart_product_performance`: Product metrics
- `mart_customer_summary`: Customer analytics

**Characteristics**:
- Optimized for reporting performance
- Pre-aggregated metrics
- Denormalized for query simplicity
- Includes derived KPIs

**Naming Convention**: `mart_<business_area>_<purpose>`

### 4. Transformation Engine (dbt)

**Technology**: dbt.core  
**Purpose**: SQL-based transformations from ODS to DWD to Mart

**Features**:
- **Modularity**: Reusable SQL models
- **Testing**: Built-in data quality tests
- **Documentation**: Auto-generated data dictionary
- **Lineage**: Visual data lineage graphs
- **Version Control**: All transformations in Git

**Workflow**:
1. Source definitions (`sources.yml`)
2. DWD models (dimensions and facts)
3. Mart models (aggregations)
4. Tests and documentation
5. CI/CD integration

### 5. Reporting Layer (AWS Quicksight)

**Technology**: AWS Quicksight  
**Purpose**: Business intelligence and visualization

**Features**:
- Interactive dashboards
- Ad-hoc analysis
- Drill-down capabilities
- Scheduled reports
- Mobile access

**Data Source**: Mart layer tables

## Data Flow

```mermaid
sequenceDiagram
    participant S as Source DB
    participant G as AWS Glue
    participant O as ODS Layer
    participant D as dbt
    participant W as DWD Layer
    participant M as Mart Layer
    participant Q as Quicksight
    
    Note over G: Scheduled Daily at 2 AM
    G->>S: Connect & Extract
    S-->>G: Source Data
    G->>O: Load to ODS
    
    Note over D: Triggered after Glue
    D->>O: Read ODS tables
    D->>W: Transform to DWD
    D->>W: Run tests
    D->>M: Aggregate to Marts
    D->>M: Run tests
    
    Note over Q: Real-time queries
    Q->>M: Query Mart tables
    M-->>Q: Return results
    Q->>Q: Render dashboards
```

## Scalability Considerations

### Horizontal Scaling
- **Glue**: Increase worker count for large data volumes
- **PostgreSQL**: Read replicas for query load distribution
- **dbt**: Parallel model execution

### Performance Optimization
- **Incremental Models**: Reduce processing time
- **Partitioning**: Table partitioning by date
- **Indexing**: Strategic indexes on Mart tables
- **Materialization**: Pre-compute expensive aggregations

## Security

### Data Security
- **Encryption at Rest**: PostgreSQL encryption
- **Encryption in Transit**: SSL/TLS connections
- **Access Control**: IAM roles for Glue
- **Secrets Management**: AWS Secrets Manager

### Network Security
- **VPC**: Isolated network environment
- **Security Groups**: Restricted access
- **Private Subnets**: Database instances

## Monitoring and Observability

### Metrics
- **Glue Jobs**: CloudWatch metrics
  - Job duration
  - Success/failure rate
  - Data volume processed
- **dbt**: Run statistics
  - Model execution time
  - Test pass/fail rates
- **Database**: PostgreSQL metrics
  - Query performance
  - Connection pool usage
  - Storage utilization

### Logging
- **Glue**: CloudWatch Logs
- **dbt**: Local and remote logs
- **Application**: Structured logging

### Alerting
- **Job Failures**: SNS notifications
- **Data Quality**: dbt test failures
- **Performance**: Slow query alerts

## Disaster Recovery

### Backup Strategy
- **Database**: Automated PostgreSQL backups
- **Code**: Git version control
- **Configuration**: Infrastructure as Code

### Recovery Procedures
- Point-in-time recovery for database
- Code rollback via Git
- Infrastructure recreation via IaC

## Future Enhancements

1. **Real-time Streaming**: Add Kinesis for real-time data
2. **ML Integration**: SageMaker for predictive analytics
3. **Data Catalog**: AWS Glue Data Catalog
4. **Data Quality**: Great Expectations integration
5. **Orchestration**: Airflow for complex workflows
