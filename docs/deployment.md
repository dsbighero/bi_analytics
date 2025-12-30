# Deployment Guide

## Overview

This guide covers the deployment of the BI Analytics platform from development to production environments.

## Prerequisites

### AWS Account Setup
- AWS account with appropriate permissions
- IAM roles configured for Glue
- VPC and security groups configured
- Database instances provisioned

### Required Permissions
- AWS Glue: Create/update jobs, connections
- AWS S3: Read/write to bucket
- AWS Secrets Manager: Read database credentials
- CloudWatch: Create log groups, put logs
- IAM: Pass role to Glue

### Infrastructure Requirements
- PostgreSQL database (source)
- PostgreSQL database (data warehouse)
- S3 bucket for Glue scripts
- AWS Glue environment

## Environment Setup

### 1. Database Setup

#### Create Schemas

```sql
-- Connect to target data warehouse
psql -h your-dw-host -U admin -d bi_analytics

-- Create schemas
CREATE SCHEMA IF NOT EXISTS ods;
CREATE SCHEMA IF NOT EXISTS dwd;
CREATE SCHEMA IF NOT EXISTS mart;
CREATE SCHEMA IF NOT EXISTS ods_metadata;

-- Create metadata table
CREATE TABLE IF NOT EXISTS ods_metadata.load_history (
    load_id SERIAL PRIMARY KEY,
    source_table VARCHAR(255),
    load_timestamp TIMESTAMP,
    rows_loaded INTEGER,
    status VARCHAR(50),
    job_name VARCHAR(255),
    job_run_id VARCHAR(255),
    error_message TEXT
);

-- Create indexes
CREATE INDEX idx_load_history_table ON ods_metadata.load_history(source_table);
CREATE INDEX idx_load_history_timestamp ON ods_metadata.load_history(load_timestamp);
```

#### Grant Permissions

```sql
-- Create ETL user
CREATE USER etl_user WITH PASSWORD 'secure_password';

-- Grant schema permissions
GRANT USAGE ON SCHEMA ods TO etl_user;
GRANT USAGE ON SCHEMA dwd TO etl_user;
GRANT USAGE ON SCHEMA mart TO etl_user;
GRANT USAGE ON SCHEMA ods_metadata TO etl_user;

-- Grant table permissions
GRANT ALL ON ALL TABLES IN SCHEMA ods TO etl_user;
GRANT ALL ON ALL TABLES IN SCHEMA dwd TO etl_user;
GRANT ALL ON ALL TABLES IN SCHEMA mart TO etl_user;
GRANT ALL ON ALL TABLES IN SCHEMA ods_metadata TO etl_user;

-- Grant sequence permissions (for auto-increment)
GRANT ALL ON ALL SEQUENCES IN SCHEMA ods_metadata TO etl_user;

-- Set default privileges
ALTER DEFAULT PRIVILEGES IN SCHEMA ods GRANT ALL ON TABLES TO etl_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA dwd GRANT ALL ON TABLES TO etl_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA mart GRANT ALL ON TABLES TO etl_user;
```

### 2. AWS Secrets Manager

Store database credentials securely:

```bash
# Source database credentials
aws secretsmanager create-secret \
  --name source-db-credentials \
  --description "Source database credentials" \
  --secret-string '{"username":"source_user","password":"source_password"}'

# Target data warehouse credentials
aws secretsmanager create-secret \
  --name dw-credentials \
  --description "Data warehouse credentials" \
  --secret-string '{"username":"etl_user","password":"secure_password"}'
```

### 3. AWS Glue Connections

#### Create Source Connection

```bash
aws glue create-connection \
  --connection-input '{
    "Name": "source-db-connection",
    "ConnectionType": "JDBC",
    "ConnectionProperties": {
      "USERNAME": "{{resolve:secretsmanager:source-db-credentials:SecretString:username}}",
      "PASSWORD": "{{resolve:secretsmanager:source-db-credentials:SecretString:password}}",
      "JDBC_CONNECTION_URL": "jdbc:postgresql://source-host:5432/source_db"
    },
    "PhysicalConnectionRequirements": {
      "SubnetId": "subnet-xxxxx",
      "SecurityGroupIdList": ["sg-xxxxx"],
      "AvailabilityZone": "us-east-1a"
    }
  }'
```

#### Create Target Connection

```bash
aws glue create-connection \
  --connection-input '{
    "Name": "target-dw-connection",
    "ConnectionType": "JDBC",
    "ConnectionProperties": {
      "USERNAME": "{{resolve:secretsmanager:dw-credentials:SecretString:username}}",
      "PASSWORD": "{{resolve:secretsmanager:dw-credentials:SecretString:password}}",
      "JDBC_CONNECTION_URL": "jdbc:postgresql://dw-host:5432/bi_analytics"
    },
    "PhysicalConnectionRequirements": {
      "SubnetId": "subnet-xxxxx",
      "SecurityGroupIdList": ["sg-xxxxx"],
      "AvailabilityZone": "us-east-1a"
    }
  }'
```

### 4. S3 Bucket Setup

```bash
# Create bucket
aws s3 mb s3://bi-analytics-glue-artifacts

# Create folder structure
aws s3api put-object --bucket bi-analytics-glue-artifacts --key glue_jobs/
aws s3api put-object --bucket bi-analytics-glue-artifacts --key glue_jobs/ods/
aws s3api put-object --bucket bi-analytics-glue-artifacts --key glue_jobs/utils/
aws s3api put-object --bucket bi-analytics-glue-artifacts --key glue_jobs/config/
aws s3api put-object --bucket bi-analytics-glue-artifacts --key glue/temp/

# Enable versioning
aws s3api put-bucket-versioning \
  --bucket bi-analytics-glue-artifacts \
  --versioning-configuration Status=Enabled
```

## Deployment Steps

### Step 1: Deploy Glue Scripts

```bash
# Navigate to project directory
cd /Users/tanxf/Documents/github/bi_analytics

# Upload Glue job scripts
aws s3 sync glue_jobs/ s3://bi-analytics-glue-artifacts/glue_jobs/ \
  --exclude "*.pyc" \
  --exclude "__pycache__/*"

# Upload configuration
aws s3 cp config/database_config.yaml s3://bi-analytics-glue-artifacts/config/
aws s3 cp config/glue_job_config.yaml s3://bi-analytics-glue-artifacts/config/
```

### Step 2: Create IAM Role for Glue

```bash
# Create trust policy
cat > trust-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "glue.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

# Create role
aws iam create-role \
  --role-name GlueServiceRole \
  --assume-role-policy-document file://trust-policy.json

# Attach AWS managed policy
aws iam attach-role-policy \
  --role-name GlueServiceRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole

# Create custom policy for S3 and Secrets Manager
cat > glue-custom-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::bi-analytics-glue-artifacts/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue"
      ],
      "Resource": [
        "arn:aws:secretsmanager:*:*:secret:source-db-credentials-*",
        "arn:aws:secretsmanager:*:*:secret:dw-credentials-*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:log-group:/aws-glue/*"
    }
  ]
}
EOF

# Create and attach custom policy
aws iam create-policy \
  --policy-name GlueCustomPolicy \
  --policy-document file://glue-custom-policy.json

aws iam attach-role-policy \
  --role-name GlueServiceRole \
  --policy-arn arn:aws:iam::123456789012:policy/GlueCustomPolicy
```

### Step 3: Create Glue Job

```bash
# Create ODS ingestion job
aws glue create-job \
  --name bi-analytics-ods-ingest \
  --role GlueServiceRole \
  --command Name=pythonshell,ScriptLocation=s3://bi-analytics-glue-artifacts/glue_jobs/ods/ingest_source_tables.py,PythonVersion=3.9 \
  --default-arguments '{
    "--TempDir":"s3://bi-analytics-glue-artifacts/glue/temp/",
    "--enable-metrics":"true",
    "--enable-continuous-cloudwatch-log":"true",
    "--SOURCE_CONNECTION":"source-db-connection",
    "--SOURCE_DATABASE":"source_db",
    "--SOURCE_SCHEMA":"AI_Data",
    "--SOURCE_DB_TYPE":"postgresql",
    "--TARGET_CONNECTION":"target-dw-connection",
    "--TARGET_DATABASE":"bi_analytics",
    "--TABLES_TO_INGEST":"users,orders,products,order_items",
    "--additional-python-modules":"pandas==2.1.4,psycopg2-binary==2.9.9,pymongo==4.6.1,pyyaml==6.0.1"
  }' \
  --max-capacity 1.0 \
  --timeout 2880 \
  --max-retries 1 \
  --connections ConnectionsList=source-db-connection,target-dw-connection \
  --tags Environment=production,Project=bi-analytics
```

### Step 4: Create Glue Trigger (Schedule)

```bash
# Create daily trigger at 2 AM UTC
aws glue create-trigger \
  --name bi-analytics-daily-trigger \
  --type SCHEDULED \
  --schedule "cron(0 2 * * ? *)" \
  --actions JobName=bi-analytics-ods-ingest \
  --start-on-creation
```

### Step 5: Deploy dbt Project

#### Local Development Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Install dbt packages
cd dbt_project
dbt deps

# Configure profile
cp profiles.yml.example ~/.dbt/profiles.yml
vim ~/.dbt/profiles.yml  # Update with actual credentials

# Test connection
dbt debug

# Run initial load
dbt run
dbt test
```

#### Production Deployment

For production, you can:
1. **Manual Execution**: Run dbt from a server after Glue completes
2. **Scheduled Execution**: cron job or AWS Lambda
3. **Orchestration**: Use AWS Step Functions or Airflow

**Example: Lambda Function for dbt**

```python
import subprocess
import boto3

def lambda_handler(event, context):
    # Download dbt project from S3
    s3 = boto3.client('s3')
    s3.download_file('bi-analytics-artifacts', 'dbt_project.zip', '/tmp/dbt_project.zip')
    
    # Extract and run dbt
    subprocess.run(['unzip', '/tmp/dbt_project.zip', '-d', '/tmp/'])
    subprocess.run(['dbt', 'run', '--project-dir', '/tmp/dbt_project'])
    subprocess.run(['dbt', 'test', '--project-dir', '/tmp/dbt_project'])
    
    return {'statusCode': 200, 'body': 'dbt run completed'}
```

### Step 6: Configure Quicksight

1. **Create Data Source**:
   - Go to AWS Quicksight console
   - Add new data source → PostgreSQL
   - Connection: Target data warehouse
   - Schema: `mart`

2. **Create Datasets**:
   - `mart_sales_daily`
   - `mart_product_performance`
   - `mart_customer_summary`

3. **Create Dashboards**:
   - Sales Performance Dashboard
   - Product Analytics Dashboard
   - Customer Insights Dashboard

## Monitoring Setup

### CloudWatch Alarms

```bash
# Glue job failure alarm
aws cloudwatch put-metric-alarm \
  --alarm-name bi-analytics-glue-failure \
  --alarm-description "Alert on Glue job failure" \
  --metric-name FailedJobs \
  --namespace AWS/Glue \
  --statistic Sum \
  --period 300 \
  --threshold 1 \
  --comparison-operator GreaterThanOrEqualToThreshold \
  --evaluation-periods 1 \
  --dimensions Name=JobName,Value=bi-analytics-ods-ingest \
  --alarm-actions arn:aws:sns:us-east-1:123456789012:alerts
```

### SNS Topic for Notifications

```bash
# Create SNS topic
aws sns create-topic --name bi-analytics-alerts

# Subscribe email
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:123456789012:bi-analytics-alerts \
  --protocol email \
  --notification-endpoint your-email@example.com
```

## Verification

### 1. Test Glue Job

```bash
# Start job manually
aws glue start-job-run --job-name bi-analytics-ods-ingest

# Monitor job
aws glue get-job-run \
  --job-name bi-analytics-ods-ingest \
  --run-id jr_xxxxx

# Check CloudWatch logs
aws logs tail /aws-glue/jobs/output --follow
```

### 2. Verify ODS Data

```sql
-- Check ODS tables loaded
SELECT 
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
FROM pg_tables
WHERE schemaname = 'ods';

-- Check load metadata
SELECT * FROM ods_metadata.load_history
ORDER BY load_timestamp DESC
LIMIT 10;
```

### 3. Test dbt Models

```bash
# Run dbt
cd dbt_project
dbt run

# Run tests
dbt test

# Check results
dbt run-operation list_models
```

### 4. Verify Marts

```sql
-- Check mart data
SELECT COUNT(*) FROM mart.mart_sales_daily;
SELECT COUNT(*) FROM mart.mart_product_performance;
SELECT COUNT(*) FROM mart.mart_customer_summary;
```

## Rollback Procedures

### Glue Job Rollback

```bash
# Update job with previous script version
aws glue update-job \
  --job-name bi-analytics-ods-ingest \
  --job-update ScriptLocation=s3://bi-analytics-glue-artifacts/glue_jobs/ods/ingest_source_tables.py?versionId=previous_version
```

### dbt Rollback

```bash
# Revert to previous commit
git revert HEAD
dbt run
```

### Data Rollback

```sql
-- Restore from backup (if available)
pg_restore -h dw-host -U admin -d bi_analytics backup_file.dump

-- Or delete bad data and rerun
TRUNCATE TABLE ods.ods_users;
-- Rerun Glue job
```

## Maintenance

### Regular Tasks

1. **Weekly**:
   - Review Glue job logs
   - Check dbt test results
   - Monitor CloudWatch metrics

2. **Monthly**:
   - Vacuum and analyze tables
   - Archive old ODS data
   - Review and optimize slow queries

3. **Quarterly**:
   - Update dependencies
   - Review and update documentation
   - Capacity planning

### Commands

```bash
# Update Glue job
./deploy.sh glue

# Update dbt models
./deploy.sh dbt

# Full deployment
./deploy.sh all
```

## Troubleshooting

### Common Issues

1. **Glue Job Timeout**: Increase timeout or optimize query
2. **Connection Failure**: Check security groups and VPC
3. **Out of Memory**: Increase Glue worker capacity
4. **dbt Test Failures**: Review data quality and fix source issues

## Security Best Practices

1. **Use Secrets Manager** for all credentials
2. **Enable VPC** for database connections
3. **Restrict S3 bucket** access with IAM policies
4. **Enable CloudTrail** for audit logging
5. **Rotate credentials** regularly
6. **Use least privilege** IAM policies

## Cost Optimization

1. **Glue**: Use Python Shell for small data (cheaper than Spark)
2. **S3**: Enable lifecycle policies for old scripts
3. **RDS**: Use appropriate instance size
4. **Quicksight**: Pay-per-session pricing for occasional users
