"""
Utilities Module - Helper functions and utilities

This package provides utility functions for:
- Performance monitoring and profiling
- Result caching and management
- Custom exception definitions
- Logging configuration

Example:
    >>> from utils.performance_monitor import monitor_performance
    >>> @monitor_performance
    ... def my_analysis(text):
    ...     return analyze(text)
"""

__version__ = "1.0.0"
__package__ = "utils"

__all__ = [
    'performance_monitor',
    'cache_manager',
    'error_handlers',
    'logging_config',
]
