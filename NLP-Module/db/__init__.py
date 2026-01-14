"""
Database Module for NLP Pipeline
Provides database connectivity, connection pooling, and data persistence
"""

from .connector import DBConnector
from .postgresql_adapter import PostgreSQLAdapter, DatabaseConfig

__all__ = [
    'DBConnector',
    'PostgreSQLAdapter',
    'DatabaseConfig',
]
