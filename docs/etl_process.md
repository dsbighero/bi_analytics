# ETL Process Documentation

## Overview

The ETL (Extract, Transform, Load) process is responsible for moving data from source systems into the ODS (Operational Data Store) layer of the data warehouse. This is accomplished using AWS Glue jobs written in Python.

## ETL Architecture

### Components

1. **AWS Glue Jobs**: Python scripts that orchestrate the ETL process
2. **Database Connectors**: Utilities for connecting to PostgreSQL and DocumentDB
3. **Configuration Management**: YAML-based configuration for flexibility
4. **Logging and Monitoring**: CloudWatch integration for observability

## Source Systems

### Supported Databases

- **PostgreSQL**: Relational database
- **DocumentDB**: MongoDB-compatible document database

### Schema

All source data is located in the `AI_Data` schema.

## ETL Job: ODS Ingestion

### Job Location

`glue_jobs/ods/ingest_source_tables.py`

### Purpose

Extract data from source systems and load into the ODS layer with minimal transformation.

### Process Flow

```mermaid
flowchart TD
    A[Start Glue Job] --> B[Load Configuration]
    B --> C[Connect to Source DB]
    C --> D[Connect to Target DW]
    D --> E{Get Tables to Process}
    E --> F[For Each Table]
    F --> G{Incremental Load?}
    G -->|Yes| H[Get Last Load Timestamp]
    G -->|No| I[Extract All Data]
    H --> J[Extract New/Updated Data]
    J --> K[Add Metadata Columns]
    I --> K
    K --> L[Load to ODS]
    L --> M[Update Load Metadata]
    M --> N{More Tables?}
    N -->|Yes| F
    N -->|No| O[Close Connections]
    O --> P[End Job]
```

### Key Features

#### 1. Incremental Loading

Tables configured with `incremental: true` only load new or updated records.

**Logic**:
- Check `ods_metadata.load_history` for last successful load timestamp
- Query source table with filter: `WHERE updated_at > last_load_timestamp`
- Only new/changed records are extracted

**Benefits**:
- Reduced data volume
- Faster processing
- Lower resource consumption

#### 2. Full Loading

Tables configured with `incremental: false` perform full data refresh.

**Logic**:
- Extract entire table from source
- Replace existing ODS table

**Use Cases**:
- Small dimension tables
- Tables without update timestamps
- Initial loads

#### 3. Metadata Enrichment

Each record loaded to ODS includes metadata columns:

| Column | Description |
|--------|-------------|
| `_ods_load_timestamp` | Timestamp when record was loaded to ODS |
| `_ods_source_table` | Name of the source table |
| `_ods_source_system` | Identifier of the source system |

### Configuration

#### Table Configuration

File: `config/database_config.yaml`

```yaml
source:
  tables:
    users:
      incremental: true
      primary_key: user_id
      update_column: updated_at
    
    products:
      incremental: false
      primary_key: product_id
```

#### Job Parameters

Glue job parameters:

| Parameter | Description | Example |
|-----------|-------------|---------|
| `SOURCE_CONNECTION` | Glue connection name for source | `source-db-connection` |
| `SOURCE_DATABASE` | Source database name | `source_db` |
| `SOURCE_SCHEMA` | Source schema name | `AI_Data` |
| `SOURCE_DB_TYPE` | Database type | `postgresql` or `documentdb` |
| `TARGET_CONNECTION` | Glue connection name for target | `target-dw-connection` |
| `TARGET_DATABASE` | Target database name | `bi_analytics` |
| `TABLES_TO_INGEST` | Comma-separated table list | `users,orders,products` |

### Error Handling

#### Retry Logic

- **Job Level**: Glue job can retry up to 1 time on failure
- **Connection Level**: Database connectors implement connection pooling
- **Table Level**: Errors are logged; job continues to next table

#### Logging

All logs are sent to CloudWatch Logs:

```python
logger.info("Processing table: users")
logger.warning("No new data found for products")
logger.error("Failed to connect to source database")
```

### Monitoring

#### Metrics

Track in CloudWatch:
- Job duration
- Records processed per table
- Success/failure rate
- Data volume (bytes)

#### Alerts

Configure SNS alerts for:
- Job failures
- Long-running jobs (> 60 minutes)
- Data quality issues

## Database Connectors

### PostgreSQL Connector

Location: `glue_jobs/utils/db_connector.py`

**Features**:
- Connection pooling
- Query execution with pandas DataFrame output
- Bulk loading with `to_sql()`
- Transaction management

**Usage**:
```python
from utils.db_connector import PostgreSQLConnector

conn = PostgreSQLConnector(
    connection_name='my-connection',
    database='my_db',
    schema='public'
)

# Execute query
df = conn.execute_query("SELECT * FROM users")

# Load DataFrame
conn.load_dataframe(df, 'target_table', if_exists='append')

conn.close()
```

### DocumentDB Connector

**Features**:
- MongoDB-compatible queries
- Conversion to pandas DataFrame
- TLS/SSL support

**Usage**:
```python
from utils.db_connector import DocumentDBConnector

conn = DocumentDBConnector(
    connection_name='docdb-connection',
    database='my_db'
)

# Execute query
df = conn.execute_query(
    collection='users',
    query={'status': 'active'}
)

conn.close()
```

## Scheduling

### Cron Schedule

Configured in `config/glue_job_config.yaml`:

```yaml
schedule:
  enabled: true
  cron_expression: "cron(0 2 * * ? *)"  # Daily at 2 AM UTC
  timezone: UTC
```

### Execution Sequence

1. **2:00 AM UTC**: Glue job starts
2. **2:00 - 2:30 AM**: Data extraction and loading
3. **2:30 AM**: Job completes
4. **3:00 AM**: dbt transformations start (separate process)

## Load Metadata

### Metadata Schema

Schema: `ods_metadata`  
Table: `load_history`

| Column | Type | Description |
|--------|------|-------------|
| `load_id` | SERIAL | Auto-increment ID |
| `source_table` | VARCHAR | Source table name |
| `load_timestamp` | TIMESTAMP | Load timestamp |
| `rows_loaded` | INTEGER | Number of rows loaded |
| `status` | VARCHAR | SUCCESS or FAILED |
| `job_name` | VARCHAR | Glue job name |
| `job_run_id` | VARCHAR | Unique job run ID |

### Querying Metadata

```sql
-- Get latest load for each table
SELECT 
    source_table,
    MAX(load_timestamp) AS last_load,
    SUM(rows_loaded) AS total_rows
FROM ods_metadata.load_history
WHERE status = 'SUCCESS'
GROUP BY source_table;
```

## Troubleshooting

### Common Issues

#### 1. Connection Timeout

**Symptom**: Job fails with connection timeout error

**Solution**:
- Check security groups allow Glue to access database
- Verify database is running and accessible
- Increase timeout parameter in connection settings

#### 2. Out of Memory

**Symptom**: Job fails with OOM error

**Solution**:
- Reduce batch size in configuration
- Increase Glue worker memory (change worker type)
- Process tables in smaller batches

#### 3. Slow Performance

**Symptom**: Job takes longer than expected

**Solution**:
- Add indexes on source table update columns
- Increase number of Glue workers
- Optimize SQL queries

#### 4. Data Quality Issues

**Symptom**: Null values or unexpected data

**Solution**:
- Review source data quality
- Add data validation logic
- Implement dbt tests on ODS layer

## Best Practices

1. **Incremental Loading**: Use for large, frequently updated tables
2. **Error Handling**: Log all errors but don't fail entire job
3. **Monitoring**: Set up CloudWatch alarms for failures
4. **Testing**: Test with small data samples first
5. **Documentation**: Keep configuration files up to date
6. **Security**: Use Secrets Manager for credentials
7. **Partitioning**: Partition large ODS tables by date
8. **Cleanup**: Archive old ODS data periodically

## Deployment

### Deploying Glue Jobs

```bash
# Upload script to S3
aws s3 cp glue_jobs/ods/ingest_source_tables.py \
  s3://your-bucket/glue_jobs/ods/

# Create or update Glue job
aws glue create-job \
  --name bi-analytics-ods-ingest \
  --role GlueServiceRole \
  --command Name=pythonshell,ScriptLocation=s3://your-bucket/glue_jobs/ods/ingest_source_tables.py \
  --default-arguments file://config/glue_job_config.yaml
```

### Manual Execution

```bash
# Start job run
aws glue start-job-run --job-name bi-analytics-ods-ingest

# Check job status
aws glue get-job-run --job-name bi-analytics-ods-ingest --run-id <run-id>
```
