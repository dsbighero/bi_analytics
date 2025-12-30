"""
Database Connection Utilities for AWS Glue Jobs

Provides connector classes for PostgreSQL and DocumentDB databases
with connection pooling and error handling.

Author: BI Analytics Team
"""

import logging
from typing import Optional, Dict, Any
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
from pymongo import MongoClient
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class PostgreSQLConnector:
    """PostgreSQL database connector with connection pooling"""
    
    def __init__(self, connection_name: str, database: str, schema: str = 'public'):
        """
        Initialize PostgreSQL connector
        
        Args:
            connection_name: AWS Glue connection name
            database: Database name
            schema: Schema name (default: public)
        """
        self.connection_name = connection_name
        self.database = database
        self.schema = schema
        self.connection = None
        self.cursor = None
        
        self._connect()
    
    def _get_connection_properties(self) -> Dict[str, str]:
        """Retrieve connection properties from AWS Glue connection"""
        try:
            glue_client = boto3.client('glue')
            response = glue_client.get_connection(Name=self.connection_name)
            
            connection_properties = response['Connection']['ConnectionProperties']
            
            return {
                'host': connection_properties.get('JDBC_CONNECTION_URL', '').split('//')[1].split(':')[0],
                'port': int(connection_properties.get('JDBC_CONNECTION_URL', '').split(':')[-1].split('/')[0]),
                'username': connection_properties.get('USERNAME'),
                'password': connection_properties.get('PASSWORD')
            }
        except ClientError as e:
            logger.error(f"Failed to get Glue connection: {str(e)}")
            raise
    
    def _connect(self):
        """Establish connection to PostgreSQL"""
        try:
            conn_props = self._get_connection_properties()
            
            self.connection = psycopg2.connect(
                host=conn_props['host'],
                port=conn_props['port'],
                database=self.database,
                user=conn_props['username'],
                password=conn_props['password']
            )
            
            self.cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            
            # Set default schema
            if self.schema:
                self.cursor.execute(f"SET search_path TO {self.schema}")
            
            logger.info(f"Connected to PostgreSQL: {conn_props['host']}/{self.database}")
            
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {str(e)}")
            raise
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> pd.DataFrame:
        """
        Execute a SELECT query and return results as DataFrame
        
        Args:
            query: SQL query string
            params: Query parameters (optional)
            
        Returns:
            DataFrame with query results
        """
        try:
            df = pd.read_sql_query(query, self.connection, params=params)
            logger.debug(f"Query executed successfully: {len(df)} rows returned")
            return df
        except Exception as e:
            logger.error(f"Query execution failed: {str(e)}")
            raise
    
    def execute_command(self, command: str, params: Optional[tuple] = None):
        """
        Execute a non-SELECT SQL command
        
        Args:
            command: SQL command string
            params: Command parameters (optional)
        """
        try:
            self.cursor.execute(command, params)
            self.connection.commit()
            logger.debug("Command executed successfully")
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Command execution failed: {str(e)}")
            raise
    
    def load_dataframe(self, df: pd.DataFrame, table_name: str, 
                       if_exists: str = 'append', chunksize: int = 1000):
        """
        Load DataFrame into PostgreSQL table
        
        Args:
            df: DataFrame to load
            table_name: Target table name
            if_exists: How to behave if table exists ('fail', 'replace', 'append')
            chunksize: Number of rows per batch
        """
        try:
            df.to_sql(
                name=table_name,
                con=self.connection,
                schema=self.schema,
                if_exists=if_exists,
                index=False,
                chunksize=chunksize,
                method='multi'
            )
            logger.info(f"Loaded {len(df)} rows to {self.schema}.{table_name}")
        except Exception as e:
            logger.error(f"Failed to load DataFrame: {str(e)}")
            raise
    
    def insert_dict(self, table_name: str, schema: str, data: Dict[str, Any]):
        """
        Insert a dictionary as a row
        
        Args:
            table_name: Target table name
            schema: Schema name
            data: Dictionary of column-value pairs
        """
        try:
            columns = ', '.join(data.keys())
            placeholders = ', '.join(['%s'] * len(data))
            query = f"INSERT INTO {schema}.{table_name} ({columns}) VALUES ({placeholders})"
            
            self.cursor.execute(query, tuple(data.values()))
            self.connection.commit()
            
            logger.debug(f"Inserted row into {schema}.{table_name}")
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Failed to insert data: {str(e)}")
            raise
    
    def close(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
        logger.info("PostgreSQL connection closed")


class DocumentDBConnector:
    """DocumentDB (MongoDB) connector"""
    
    def __init__(self, connection_name: str, database: str):
        """
        Initialize DocumentDB connector
        
        Args:
            connection_name: AWS Glue connection name
            database: Database name
        """
        self.connection_name = connection_name
        self.database = database
        self.client = None
        self.db = None
        
        self._connect()
    
    def _get_connection_properties(self) -> Dict[str, str]:
        """Retrieve connection properties from AWS Glue connection"""
        try:
            glue_client = boto3.client('glue')
            response = glue_client.get_connection(Name=self.connection_name)
            
            connection_properties = response['Connection']['ConnectionProperties']
            
            return {
                'uri': connection_properties.get('CONNECTION_URL'),
                'username': connection_properties.get('USERNAME'),
                'password': connection_properties.get('PASSWORD')
            }
        except ClientError as e:
            logger.error(f"Failed to get Glue connection: {str(e)}")
            raise
    
    def _connect(self):
        """Establish connection to DocumentDB"""
        try:
            conn_props = self._get_connection_properties()
            
            # For DocumentDB, you may need to specify TLS/SSL options
            self.client = MongoClient(
                conn_props['uri'],
                username=conn_props['username'],
                password=conn_props['password'],
                tls=True,
                tlsAllowInvalidCertificates=True  # For development; use proper certs in production
            )
            
            self.db = self.client[self.database]
            
            logger.info(f"Connected to DocumentDB: {self.database}")
            
        except Exception as e:
            logger.error(f"Failed to connect to DocumentDB: {str(e)}")
            raise
    
    def execute_query(self, collection: str, query: Dict = None, 
                      projection: Dict = None) -> pd.DataFrame:
        """
        Execute a query and return results as DataFrame
        
        Args:
            collection: Collection name
            query: MongoDB query filter (optional)
            projection: Fields to include/exclude (optional)
            
        Returns:
            DataFrame with query results
        """
        try:
            query = query or {}
            cursor = self.db[collection].find(query, projection)
            
            df = pd.DataFrame(list(cursor))
            
            # Convert ObjectId to string if present
            if '_id' in df.columns:
                df['_id'] = df['_id'].astype(str)
            
            logger.debug(f"Query executed successfully: {len(df)} documents returned")
            return df
        except Exception as e:
            logger.error(f"Query execution failed: {str(e)}")
            raise
    
    def close(self):
        """Close database connection"""
        if self.client:
            self.client.close()
        logger.info("DocumentDB connection closed")
