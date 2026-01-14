"""
Configuration Module - Settings and configuration management

This package provides configuration utilities for:
- Loading YAML/JSON configuration files
- Environment variable support
- Default configuration templates
- Configuration validation

Example:
    >>> from config import load_config, ConfigManager
    >>> config = load_config('default_config.yaml')
    >>> manager = ConfigManager(config)
"""

__version__ = "1.0.0"
__package__ = "config"

__all__ = [
    'default_config',
    'config_manager',
    'config_loader',
]
