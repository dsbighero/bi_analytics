# BI Analytics Project

A modern BI analytics pipeline built on AWS infrastructure with PostgreSQL data warehousing, dbt transformations, and Quicksight reporting.

## Architecture Overview

This project implements a three-layer data warehouse architecture:

```
Source (PostgreSQL/DocDB) → AWS Glue ETL → ODS → dbt → DWD → dbt → Data Mart → Quicksight
```

### Components

- **Source Systems**: PostgreSQL or DocumentDB databases with `AI_Data` schema
- **ETL Layer**: AWS Glue jobs written in Python (no Spark)
- **Data Warehouse**: PostgreSQL with three layers:
  - **ODS (Operational Data Store)**: Raw data replicated from sources
  - **DWD (Data Warehouse Detail)**: Cleaned, conformed, and integrated data
  - **Mart (Data Mart)**: Business-specific aggregated views for reporting
- **Transformation Engine**: dbt.core for SQL-based transformations
- **Reporting**: AWS Quicksight dashboards

## Project Structure

```
bi_analytics/
├── glue_jobs/              # AWS Glue ETL scripts
│   ├── ods/                # ODS layer ingestion jobs
│   ├── utils/              # Shared utilities
│   └── config/             # Configuration files
├── dbt_project/            # dbt transformations
│   ├── models/             # dbt models
│   │   ├── ods/            # ODS layer (sources)
│   │   ├── dwd/            # Data Warehouse Detail layer
│   │   └── mart/           # Data Mart layer
│   ├── macros/             # dbt macros
│   ├── tests/              # Data quality tests
│   └── dbt_project.yml     # dbt configuration
├── config/                 # Global configurations
├── docs/                   # Documentation
└── README.md
```

## Quick Start

### Prerequisites

- Python 3.9+
- dbt-core
- dbt-postgres
- AWS CLI configured
- Access to source and target PostgreSQL databases

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd bi_analytics
```

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Configure dbt profile:
```bash
cd dbt_project
cp profiles.yml ~/.dbt/profiles.yml
# Edit ~/.dbt/profiles.yml with your database credentials
```

4. Test dbt connection:
```bash
dbt debug
```

### Development Workflow

#### 1. AWS Glue Jobs (ODS Layer)

Glue jobs extract data from source systems and load into the ODS layer:

```bash
# Deploy Glue job
aws glue create-job --name ingest-source-tables \
  --role <glue-role-arn> \
  --command "Name=pythonshell,ScriptLocation=s3://<bucket>/glue_jobs/ods/ingest_source_tables.py"

# Run job
aws glue start-job-run --job-name ingest-source-tables
```

#### 2. dbt Transformations (DWD & Mart Layers)

Use dbt to transform data through DWD and Mart layers:

```bash
cd dbt_project

# Run all models
dbt run

# Run specific layer
dbt run --models ods.*
dbt run --models dwd.*
dbt run --models mart.*

# Test data quality
dbt test

# Generate documentation
dbt docs generate
dbt docs serve
```

#### 3. Incremental Development

```bash
# Develop and test a single model
dbt run --models my_model
dbt test --models my_model

# Run downstream models
dbt run --models my_model+

# Run upstream models
dbt run --models +my_model
```

## Configuration

### Database Connections

Configure database connections in:
- `config/database_config.yaml` - Central database configuration
- `dbt_project/profiles.yml` - dbt-specific profiles

### Glue Job Configuration

Configure Glue jobs in:
- `config/glue_job_config.yaml` - Job parameters and schedules
- `glue_jobs/config/job_config.py` - Python-based job configuration

## Data Layers

### ODS (Operational Data Store)

- **Purpose**: Store raw data as-is from source systems
- **Loading**: AWS Glue Python jobs
- **Naming**: `ods_<source_system>_<table_name>`
- **Materialization**: Tables
- **Refresh**: Incremental or full load based on source

### DWD (Data Warehouse Detail)

- **Purpose**: Cleaned, conformed, standardized data
- **Loading**: dbt models
- **Naming**: 
  - Dimensions: `dim_<entity>`
  - Facts: `fct_<process>`
- **Materialization**: Tables or incremental
- **Refresh**: Daily or as needed

### Mart (Data Mart)

- **Purpose**: Business-specific aggregations and denormalized views
- **Loading**: dbt models
- **Naming**: `mart_<business_area>_<purpose>`
- **Materialization**: Tables or views
- **Refresh**: Daily or as needed

## Deployment

See [docs/deployment.md](docs/deployment.md) for detailed deployment instructions.

### Quick Deploy

1. Deploy Glue jobs to AWS
2. Set up Glue job schedules
3. Run initial data load
4. Deploy dbt models
5. Connect Quicksight to Mart layer

## Testing

### dbt Tests

```bash
# Run all tests
dbt test

# Run tests for specific model
dbt test --models my_model

# Run specific test types
dbt test --data  # data tests only
dbt test --schema  # schema tests only
```

### Data Quality Checks

Data quality tests are defined in:
- `dbt_project/models/*/schema.yml` - Schema tests
- `dbt_project/tests/` - Custom data tests

## Monitoring

- **Glue Jobs**: Monitor via AWS Glue Console or CloudWatch
- **dbt Runs**: Check dbt logs and run results
- **Data Quality**: Review dbt test results
- **Quicksight**: Monitor dashboard usage and performance

## Documentation

- [Architecture](docs/architecture.md) - Detailed architecture design
- [ETL Process](docs/etl_process.md) - ETL job documentation
- [Data Model](docs/data_model.md) - Data warehouse model details
- [Deployment](docs/deployment.md) - Deployment and operations guide

## Contributing

1. Create a feature branch
2. Make changes
3. Test thoroughly (dbt test, local validation)
4. Submit pull request
5. Code review and merge

## Support

For questions or issues, please contact the BI Analytics team.

## License

[Your License Here]
