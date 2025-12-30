"""
Logging utilities for AWS Glue jobs

Provides consistent logging configuration across all Glue jobs.

Author: BI Analytics Team
"""

import logging
import sys
from typing import Optional


def setup_logger(
    name: str,
    level: str = 'INFO',
    log_format: Optional[str] = None
) -> logging.Logger:
    """
    Set up a logger with consistent formatting
    
    Args:
        name: Logger name (typically __name__)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_format: Custom log format string (optional)
        
    Returns:
        Configured logger instance
    """
    # Default format if not provided
    if log_format is None:
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers = []
    
    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper()))
    
    # Create formatter
    formatter = logging.Formatter(log_format)
    console_handler.setFormatter(formatter)
    
    # Add handler to logger
    logger.addHandler(console_handler)
    
    return logger


class JobLogger:
    """
    Context manager for job-level logging
    
    Usage:
        with JobLogger('my_job') as logger:
            logger.info('Job started')
            # ... job logic ...
            logger.info('Job completed')
    """
    
    def __init__(self, job_name: str, level: str = 'INFO'):
        """
        Initialize job logger
        
        Args:
            job_name: Name of the job
            level: Logging level
        """
        self.job_name = job_name
        self.level = level
        self.logger = None
    
    def __enter__(self):
        """Enter context - set up logger"""
        self.logger = setup_logger(self.job_name, self.level)
        self.logger.info(f"Job started: {self.job_name}")
        return self.logger
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context - log completion or error"""
        if exc_type is not None:
            self.logger.error(
                f"Job failed: {self.job_name}",
                exc_info=(exc_type, exc_val, exc_tb)
            )
        else:
            self.logger.info(f"Job completed: {self.job_name}")
        
        # Don't suppress exceptions
        return False
