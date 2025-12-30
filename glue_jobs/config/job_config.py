"""
Job Configuration Module

Manages configuration for AWS Glue jobs including source table
mappings, incremental load settings, and job parameters.

Author: BI Analytics Team
"""

import yaml
import os
from typing import List, Dict, Optional


class JobConfig:
    """Job configuration manager"""
    
    def __init__(self, config_file: Optional[str] = None):
        """
        Initialize configuration
        
        Args:
            config_file: Path to configuration file (optional)
        """
        self.config_file = config_file or self._get_default_config_file()
        self.config = self._load_config()
    
    def _get_default_config_file(self) -> str:
        """Get default configuration file path"""
        # In Glue, this might be in S3 or bundled with the job
        return os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            '..', 'config', 'database_config.yaml'
        )
    
    def _load_config(self) -> Dict:
        """Load configuration from YAML file"""
        try:
            # For local development
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    return yaml.safe_load(f)
            else:
                # Return default configuration if file doesn't exist
                return self._get_default_config()
        except Exception as e:
            print(f"Failed to load config file: {str(e)}")
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict:
        """Return default configuration"""
        return {
            'source_tables': {
                # Example configuration
                'users': {
                    'incremental': True,
                    'primary_key': 'user_id',
                    'update_column': 'updated_at'
                },
                'orders': {
                    'incremental': True,
                    'primary_key': 'order_id',
                    'update_column': 'updated_at'
                },
                'products': {
                    'incremental': False,
                    'primary_key': 'product_id'
                }
            },
            'load_settings': {
                'batch_size': 1000,
                'max_connections': 5,
                'timeout_seconds': 300
            }
        }
    
    def get_source_tables(self) -> List[str]:
        """
        Get list of all source tables to ingest
        
        Returns:
            List of table names
        """
        return list(self.config.get('source_tables', {}).keys())
    
    def is_incremental_table(self, table_name: str) -> bool:
        """
        Check if a table should use incremental loading
        
        Args:
            table_name: Name of the table
            
        Returns:
            True if incremental, False if full load
        """
        table_config = self.config.get('source_tables', {}).get(table_name, {})
        return table_config.get('incremental', False)
    
    def get_table_config(self, table_name: str) -> Dict:
        """
        Get configuration for a specific table
        
        Args:
            table_name: Name of the table
            
        Returns:
            Table configuration dictionary
        """
        return self.config.get('source_tables', {}).get(table_name, {})
    
    def get_primary_key(self, table_name: str) -> Optional[str]:
        """
        Get primary key column for a table
        
        Args:
            table_name: Name of the table
            
        Returns:
            Primary key column name or None
        """
        table_config = self.get_table_config(table_name)
        return table_config.get('primary_key')
    
    def get_update_column(self, table_name: str) -> Optional[str]:
        """
        Get update timestamp column for incremental loads
        
        Args:
            table_name: Name of the table
            
        Returns:
            Update column name or None
        """
        table_config = self.get_table_config(table_name)
        return table_config.get('update_column')
    
    def get_load_settings(self) -> Dict:
        """
        Get general load settings
        
        Returns:
            Load settings dictionary
        """
        return self.config.get('load_settings', {
            'batch_size': 1000,
            'max_connections': 5,
            'timeout_seconds': 300
        })
