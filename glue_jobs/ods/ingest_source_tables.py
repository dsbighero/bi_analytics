"""
AWS Glue Job: Ingest Source Tables to ODS Layer

This script extracts data from source PostgreSQL/DocumentDB databases
and loads them into the ODS (Operational Data Store) layer in the target
PostgreSQL data warehouse.

Author: BI Analytics Team
Version: 1.0
"""

import sys
import logging
from datetime import datetime
from typing import Dict, List, Optional

import boto3
import pandas as pd
from awsglue.utils import getResolvedOptions

# Import custom utilities
sys.path.append('/glue/lib')
from utils.db_connector import PostgreSQLConnector, DocumentDBConnector
from utils.logger import setup_logger
from config.job_config import JobConfig

# Initialize logger
logger = setup_logger(__name__)


class ODSIngestion:
    """Main class for ODS data ingestion"""
    
    def __init__(self, job_params: Dict):
        """
        Initialize ODS ingestion job
        
        Args:
            job_params: Dictionary of job parameters
        """
        self.job_params = job_params
        self.config = JobConfig()
        self.source_conn = None
        self.target_conn = None
        
        logger.info(f"Initializing ODS Ingestion job: {job_params.get('JOB_NAME')}")
    
    def connect_to_databases(self):
        """Establish connections to source and target databases"""
        try:
            # Connect to source
            source_type = self.job_params.get('SOURCE_DB_TYPE', 'postgresql')
            
            if source_type == 'postgresql':
                self.source_conn = PostgreSQLConnector(
                    connection_name=self.job_params['SOURCE_CONNECTION'],
                    database=self.job_params['SOURCE_DATABASE'],
                    schema=self.job_params.get('SOURCE_SCHEMA', 'AI_Data')
                )
            elif source_type == 'documentdb':
                self.source_conn = DocumentDBConnector(
                    connection_name=self.job_params['SOURCE_CONNECTION'],
                    database=self.job_params['SOURCE_DATABASE']
                )
            else:
                raise ValueError(f"Unsupported source database type: {source_type}")
            
            logger.info(f"Connected to source database: {source_type}")
            
            # Connect to target (PostgreSQL data warehouse)
            self.target_conn = PostgreSQLConnector(
                connection_name=self.job_params['TARGET_CONNECTION'],
                database=self.job_params['TARGET_DATABASE'],
                schema='ods'
            )
            
            logger.info("Connected to target ODS database")
            
        except Exception as e:
            logger.error(f"Failed to connect to databases: {str(e)}")
            raise
    
    def get_tables_to_ingest(self) -> List[str]:
        """
        Get list of tables to ingest
        
        Returns:
            List of table names
        """
        # Can be specified via job parameter or config file
        tables_param = self.job_params.get('TABLES_TO_INGEST')
        
        if tables_param:
            # Tables specified as comma-separated string
            tables = [t.strip() for t in tables_param.split(',')]
        else:
            # Load from config
            tables = self.config.get_source_tables()
        
        logger.info(f"Tables to ingest: {tables}")
        return tables
    
    def extract_data(self, table_name: str, incremental: bool = False) -> pd.DataFrame:
        """
        Extract data from source table
        
        Args:
            table_name: Name of the source table
            incremental: Whether to perform incremental extraction
            
        Returns:
            DataFrame containing extracted data
        """
        try:
            logger.info(f"Extracting data from table: {table_name}")
            
            if incremental:
                # Get last load timestamp from metadata
                last_load_ts = self._get_last_load_timestamp(table_name)
                
                if last_load_ts:
                    # Incremental load with filter
                    query = f"""
                        SELECT * FROM {table_name}
                        WHERE updated_at > '{last_load_ts}'
                        OR created_at > '{last_load_ts}'
                    """
                else:
                    # First load, get all data
                    query = f"SELECT * FROM {table_name}"
            else:
                # Full load
                query = f"SELECT * FROM {table_name}"
            
            df = self.source_conn.execute_query(query)
            logger.info(f"Extracted {len(df)} rows from {table_name}")
            
            return df
            
        except Exception as e:
            logger.error(f"Failed to extract data from {table_name}: {str(e)}")
            raise
    
    def transform_for_ods(self, df: pd.DataFrame, table_name: str) -> pd.DataFrame:
        """
        Apply minimal transformations for ODS layer
        
        Args:
            df: Source DataFrame
            table_name: Source table name
            
        Returns:
            Transformed DataFrame
        """
        # Add metadata columns
        df['_ods_load_timestamp'] = datetime.now()
        df['_ods_source_table'] = table_name
        df['_ods_source_system'] = self.job_params.get('SOURCE_DATABASE')
        
        return df
    
    def load_to_ods(self, df: pd.DataFrame, table_name: str, mode: str = 'append'):
        """
        Load data into ODS layer
        
        Args:
            df: DataFrame to load
            table_name: Target table name (will be prefixed with ods_)
            mode: Load mode ('append' or 'replace')
        """
        try:
            ods_table_name = f"ods_{table_name}"
            
            logger.info(f"Loading {len(df)} rows to ODS table: {ods_table_name}")
            
            # Load data
            self.target_conn.load_dataframe(
                df=df,
                table_name=ods_table_name,
                if_exists=mode
            )
            
            # Update metadata
            self._update_load_metadata(table_name, len(df))
            
            logger.info(f"Successfully loaded data to {ods_table_name}")
            
        except Exception as e:
            logger.error(f"Failed to load data to ODS: {str(e)}")
            raise
    
    def process_table(self, table_name: str):
        """
        Process a single table through the ETL pipeline
        
        Args:
            table_name: Name of the table to process
        """
        try:
            logger.info(f"Processing table: {table_name}")
            
            # Determine if incremental load
            incremental = self.config.is_incremental_table(table_name)
            load_mode = 'append' if incremental else 'replace'
            
            # Extract
            df = self.extract_data(table_name, incremental=incremental)
            
            if df.empty:
                logger.info(f"No data to load for {table_name}")
                return
            
            # Transform
            df = self.transform_for_ods(df, table_name)
            
            # Load
            self.load_to_ods(df, table_name, mode=load_mode)
            
            logger.info(f"Successfully processed table: {table_name}")
            
        except Exception as e:
            logger.error(f"Failed to process table {table_name}: {str(e)}")
            # Depending on error handling strategy, might raise or continue
            raise
    
    def _get_last_load_timestamp(self, table_name: str) -> Optional[str]:
        """Get the last successful load timestamp for a table"""
        query = f"""
            SELECT MAX(load_timestamp) as last_load
            FROM ods_metadata.load_history
            WHERE source_table = '{table_name}'
            AND status = 'SUCCESS'
        """
        
        result = self.target_conn.execute_query(query)
        
        if not result.empty and result['last_load'].iloc[0]:
            return result['last_load'].iloc[0]
        
        return None
    
    def _update_load_metadata(self, table_name: str, rows_loaded: int):
        """Update load metadata table"""
        metadata = {
            'source_table': table_name,
            'load_timestamp': datetime.now(),
            'rows_loaded': rows_loaded,
            'status': 'SUCCESS',
            'job_name': self.job_params.get('JOB_NAME'),
            'job_run_id': self.job_params.get('JOB_RUN_ID')
        }
        
        self.target_conn.insert_dict(
            table_name='load_history',
            schema='ods_metadata',
            data=metadata
        )
    
    def run(self):
        """Main execution method"""
        try:
            logger.info("Starting ODS ingestion job")
            
            # Connect to databases
            self.connect_to_databases()
            
            # Get tables to process
            tables = self.get_tables_to_ingest()
            
            # Process each table
            success_count = 0
            failed_tables = []
            
            for table in tables:
                try:
                    self.process_table(table)
                    success_count += 1
                except Exception as e:
                    logger.error(f"Failed to process {table}: {str(e)}")
                    failed_tables.append(table)
            
            # Log summary
            logger.info(f"ODS Ingestion completed: {success_count}/{len(tables)} tables successful")
            
            if failed_tables:
                logger.warning(f"Failed tables: {failed_tables}")
                # Optionally raise exception if any table failed
                # raise Exception(f"Some tables failed to load: {failed_tables}")
            
        except Exception as e:
            logger.error(f"ODS ingestion job failed: {str(e)}")
            raise
        
        finally:
            # Close connections
            if self.source_conn:
                self.source_conn.close()
            if self.target_conn:
                self.target_conn.close()
            
            logger.info("Database connections closed")


def main():
    """Main entry point for Glue job"""
    
    # Get job parameters
    args = getResolvedOptions(sys.argv, [
        'JOB_NAME',
        'SOURCE_CONNECTION',
        'SOURCE_DATABASE',
        'SOURCE_SCHEMA',
        'SOURCE_DB_TYPE',
        'TARGET_CONNECTION',
        'TARGET_DATABASE',
        'TABLES_TO_INGEST'
    ])
    
    # Add job run ID
    args['JOB_RUN_ID'] = args.get('JOB_RUN_ID', datetime.now().strftime('%Y%m%d_%H%M%S'))
    
    # Initialize and run job
    job = ODSIngestion(args)
    job.run()
    
    logger.info("ODS ingestion job completed successfully")


if __name__ == '__main__':
    main()
