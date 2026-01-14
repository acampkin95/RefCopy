"""
Configuration Manager for Standalone NLP Module
Handles loading, validation, and management of configuration files
Supports YAML, JSON, and dict-based configuration
"""

import json
import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, asdict, field
import logging
from copy import deepcopy

logger = logging.getLogger(__name__)


@dataclass
class NLPConfig:
    """NLP processing configuration"""
    # Basic features
    enable_vader: bool = True
    enable_nrclex: bool = True
    enable_nltk: bool = True

    # Advanced features
    enable_grooming_detection: bool = True
    enable_manipulation_detection: bool = True
    enable_deception_markers: bool = True
    enable_intent_classification: bool = True

    # Clinical features
    enable_cognitive_distortion: bool = True
    enable_attachment_style: bool = True
    enable_emotional_regulation: bool = True
    enable_trauma_detection: bool = True
    enable_stress_indicators: bool = True

    # Advanced linguistic
    enable_topic_modeling: bool = True
    enable_cultural_context: bool = True
    enable_politeness_analysis: bool = True
    enable_power_dynamics: bool = True

    # Topic modeling settings
    topic_modeling_num_topics: int = 15
    topic_modeling_algorithm: str = "lda"  # lda, nmf

    # Risk scoring weights
    risk_weight_grooming: float = 0.3
    risk_weight_manipulation: float = 0.3
    risk_weight_hostility: float = 0.2
    risk_weight_deception: float = 0.2

    # Risk thresholds
    risk_threshold_low: float = 0.3
    risk_threshold_moderate: float = 0.5
    risk_threshold_high: float = 0.7
    risk_threshold_critical: float = 0.85

    # Pattern detection thresholds
    min_pattern_confidence: float = 0.5
    min_pattern_severity: float = 0.3

    # Crisis detection
    enable_crisis_detection: bool = True
    crisis_threshold: float = 0.7

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return asdict(self)


@dataclass
class ProcessingConfig:
    """Processing pipeline configuration"""
    # Performance
    workers: int = 4
    batch_size: int = 100
    cache_results: bool = True
    parallel_execution: bool = True

    # Pass selection
    enabled_passes: Optional[List[int]] = None  # None = all passes
    parallel_groups: int = 6

    # Output
    output_format: str = "standard"  # minimal, standard, comprehensive, clinical, legal
    include_confidence_scores: bool = True
    include_raw_features: bool = False
    include_explainability: bool = False

    # Performance tuning
    lazy_loading: bool = True
    model_caching: bool = True
    circuit_breaker_enabled: bool = True
    graceful_degradation: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return asdict(self)


@dataclass
class AudioConfig:
    """Audio transcription configuration"""
    # Transcription backend
    backend: str = "whisper"  # whisper, google, azure, aws, vosk

    # Whisper settings
    whisper_model: str = "base"  # tiny, base, small, medium, large
    whisper_device: str = "cpu"  # cpu, cuda
    whisper_language: Optional[str] = None  # Auto-detect if None

    # Quality settings
    sample_rate: int = 16000
    auto_enhance: bool = True
    noise_reduction: bool = True

    # Cloud API settings (if using cloud backends)
    google_api_key: Optional[str] = None
    azure_api_key: Optional[str] = None
    aws_access_key: Optional[str] = None
    aws_secret_key: Optional[str] = None

    # Post-processing
    auto_punctuation: bool = True
    speaker_diarization: bool = True
    timestamp_granularity: str = "word"  # word, segment

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return asdict(self)


@dataclass
class Configuration:
    """Complete NLP Module configuration"""
    version: str = "2.0"
    nlp: NLPConfig = field(default_factory=NLPConfig)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return {
            'version': self.version,
            'nlp': self.nlp.to_dict(),
            'processing': self.processing.to_dict(),
            'audio': self.audio.to_dict()
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert configuration to JSON string"""
        return json.dumps(self.to_dict(), indent=indent)

    def to_yaml(self) -> str:
        """Convert configuration to YAML string"""
        return yaml.dump(self.to_dict(), default_flow_style=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Configuration':
        """Create configuration from dictionary"""
        config = cls()

        if 'version' in data:
            config.version = data['version']

        if 'nlp' in data:
            config.nlp = NLPConfig(**data['nlp'])

        if 'processing' in data:
            config.processing = ProcessingConfig(**data['processing'])

        if 'audio' in data:
            config.audio = AudioConfig(**data['audio'])

        return config


class ConfigManager:
    """Manages configuration loading, saving, and validation"""

    DEFAULT_CONFIG_DIR = Path(__file__).parent
    DEFAULT_CONFIG_FILE = "default_config.yaml"

    def __init__(self, config_dir: Optional[Union[str, Path]] = None):
        """
        Initialize configuration manager

        Args:
            config_dir: Configuration directory path
        """
        self.config_dir = Path(config_dir) if config_dir else self.DEFAULT_CONFIG_DIR
        self.config_dir.mkdir(parents=True, exist_ok=True)

        # Ensure default config exists
        self._ensure_default_config()

    def _ensure_default_config(self):
        """Ensure default configuration exists"""
        default_path = self.config_dir / self.DEFAULT_CONFIG_FILE

        if not default_path.exists():
            default_config = Configuration()
            self.save_config(default_config, default_path, format='yaml')
            logger.info(f"Created default configuration at {default_path}")

    def load_config(
        self,
        config_path: Optional[Union[str, Path]] = None,
        format: Optional[str] = None
    ) -> Configuration:
        """
        Load configuration from file

        Args:
            config_path: Path to configuration file (defaults to default config)
            format: File format ('yaml' or 'json'), auto-detected if None

        Returns:
            Configuration object
        """
        if config_path is None:
            config_path = self.config_dir / self.DEFAULT_CONFIG_FILE
        else:
            config_path = Path(config_path)

        if not config_path.exists():
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return Configuration()

        # Auto-detect format from extension
        if format is None:
            ext = config_path.suffix.lower()
            if ext in ['.yaml', '.yml']:
                format = 'yaml'
            elif ext == '.json':
                format = 'json'
            else:
                raise ValueError(f"Unknown config file format: {ext}")

        try:
            with open(config_path, 'r') as f:
                if format == 'yaml':
                    data = yaml.safe_load(f)
                elif format == 'json':
                    data = json.load(f)
                else:
                    raise ValueError(f"Unsupported format: {format}")

                config = Configuration.from_dict(data)
                logger.info(f"Loaded configuration from {config_path}")
                return config

        except Exception as e:
            logger.error(f"Failed to load configuration from {config_path}: {e}")
            logger.info("Using default configuration")
            return Configuration()

    def save_config(
        self,
        config: Configuration,
        config_path: Optional[Union[str, Path]] = None,
        format: str = 'yaml'
    ):
        """
        Save configuration to file

        Args:
            config: Configuration to save
            config_path: Path to save to (defaults to default config)
            format: File format ('yaml' or 'json')
        """
        if config_path is None:
            ext = 'yaml' if format == 'yaml' else 'json'
            config_path = self.config_dir / f"config.{ext}"
        else:
            config_path = Path(config_path)

        try:
            with open(config_path, 'w') as f:
                if format == 'yaml':
                    f.write(config.to_yaml())
                elif format == 'json':
                    f.write(config.to_json())
                else:
                    raise ValueError(f"Unsupported format: {format}")

                logger.info(f"Saved configuration to {config_path}")

        except Exception as e:
            logger.error(f"Failed to save configuration to {config_path}: {e}")
            raise

    def load_from_dict(self, config_dict: Dict[str, Any]) -> Configuration:
        """
        Create configuration from dictionary

        Args:
            config_dict: Configuration dictionary

        Returns:
            Configuration object
        """
        return Configuration.from_dict(config_dict)

    def merge_configs(
        self,
        base: Configuration,
        override: Dict[str, Any]
    ) -> Configuration:
        """
        Merge configuration with overrides

        Args:
            base: Base configuration
            override: Dictionary of overrides

        Returns:
            Merged configuration
        """
        # Convert base to dictionary
        config_dict = base.to_dict()

        # Deep merge with overrides
        config_dict = self._deep_merge(config_dict, override)

        # Create new configuration
        return Configuration.from_dict(config_dict)

    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """
        Deep merge two dictionaries

        Args:
            base: Base dictionary
            override: Override dictionary

        Returns:
            Merged dictionary
        """
        result = deepcopy(base)

        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value

        return result

    def validate_config(self, config: Configuration) -> List[str]:
        """
        Validate configuration for issues

        Args:
            config: Configuration to validate

        Returns:
            List of validation issues (empty if valid)
        """
        issues = []

        # Validate workers
        if config.processing.workers < 1 or config.processing.workers > 32:
            issues.append(
                f"Invalid worker count: {config.processing.workers} (must be 1-32)"
            )

        # Validate batch size
        if config.processing.batch_size < 1 or config.processing.batch_size > 10000:
            issues.append(
                f"Invalid batch size: {config.processing.batch_size} (must be 1-10000)"
            )

        # Validate parallel groups
        if config.processing.parallel_groups < 1 or config.processing.parallel_groups > 6:
            issues.append(
                f"Invalid parallel groups: {config.processing.parallel_groups} (must be 1-6)"
            )

        # Validate risk weights sum to 1.0
        weight_sum = (
            config.nlp.risk_weight_grooming +
            config.nlp.risk_weight_manipulation +
            config.nlp.risk_weight_hostility +
            config.nlp.risk_weight_deception
        )
        if abs(weight_sum - 1.0) > 0.01:
            issues.append(f"Risk weights must sum to 1.0 (current: {weight_sum})")

        # Validate thresholds
        thresholds = [
            config.nlp.risk_threshold_low,
            config.nlp.risk_threshold_moderate,
            config.nlp.risk_threshold_high,
            config.nlp.risk_threshold_critical
        ]
        if not all(0 <= t <= 1 for t in thresholds):
            issues.append("Risk thresholds must be between 0 and 1")
        if thresholds != sorted(thresholds):
            issues.append("Risk thresholds must be in ascending order")

        # Validate output format
        valid_formats = ['minimal', 'standard', 'comprehensive', 'clinical', 'legal']
        if config.processing.output_format not in valid_formats:
            issues.append(
                f"Invalid output format: {config.processing.output_format} "
                f"(must be one of: {', '.join(valid_formats)})"
            )

        # Validate audio backend
        valid_backends = ['whisper', 'google', 'azure', 'aws', 'vosk']
        if config.audio.backend not in valid_backends:
            issues.append(
                f"Invalid audio backend: {config.audio.backend} "
                f"(must be one of: {', '.join(valid_backends)})"
            )

        # Validate whisper model
        valid_whisper_models = ['tiny', 'base', 'small', 'medium', 'large']
        if config.audio.whisper_model not in valid_whisper_models:
            issues.append(
                f"Invalid whisper model: {config.audio.whisper_model} "
                f"(must be one of: {', '.join(valid_whisper_models)})"
            )

        return issues


def get_config(
    config_path: Optional[Union[str, Path]] = None,
    overrides: Optional[Dict] = None,
    preset: Optional[str] = None
) -> Configuration:
    """
    Convenience function to get configuration

    Args:
        config_path: Path to config file
        overrides: Dictionary of overrides
        preset: Preset name to use as base

    Returns:
        Loaded and validated configuration
    """
    manager = ConfigManager()

    # Load base config
    if preset:
        from .presets import get_preset
        preset_config = get_preset(preset)
        config = manager.load_from_dict(preset_config)
    elif config_path:
        config = manager.load_config(config_path)
    else:
        config = Configuration()

    # Apply overrides
    if overrides:
        config = manager.merge_configs(config, overrides)

    # Validate
    issues = manager.validate_config(config)
    if issues:
        logger.warning(f"Configuration validation issues: {issues}")

    return config


def create_config_from_preset(
    preset_name: str,
    overrides: Optional[Dict] = None
) -> Configuration:
    """
    Create configuration from a preset

    Args:
        preset_name: Name of the preset
        overrides: Optional overrides

    Returns:
        Configuration object
    """
    from .presets import merge_preset_with_overrides

    preset_dict = merge_preset_with_overrides(preset_name, overrides)

    # Convert preset to Configuration
    # Presets focus on processing settings, use defaults for nlp and audio
    config = Configuration()

    # Apply preset processing settings
    if 'passes' in preset_dict:
        config.processing.enabled_passes = preset_dict['passes']
    if 'parallel_groups' in preset_dict:
        config.processing.parallel_groups = preset_dict['parallel_groups']
    if 'cache_results' in preset_dict:
        config.processing.cache_results = preset_dict['cache_results']
    if 'output_format' in preset_dict:
        config.processing.output_format = preset_dict['output_format']
    if 'enable_crisis_detection' in preset_dict:
        config.nlp.enable_crisis_detection = preset_dict['enable_crisis_detection']

    # Apply threshold overrides if present
    if 'thresholds' in preset_dict:
        for key, value in preset_dict['thresholds'].items():
            if hasattr(config.nlp, key):
                setattr(config.nlp, key, value)

    return config
