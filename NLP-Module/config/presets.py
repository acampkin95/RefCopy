"""
Processing Presets for NLP Module
Predefined configurations for common use cases
"""

from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# PRESET DEFINITIONS
# =============================================================================

PRESETS: Dict[str, Dict[str, Any]] = {
    'quick': {
        'name': 'Quick Analysis',
        'description': 'Fast analysis with basic features (1-2 sec per conversation)',
        'passes': [1, 2, 3, 4, 7],
        'parallel_groups': 1,
        'cache_results': True,
        'enable_crisis_detection': True,
        'output_format': 'standard',
        'performance_target': 'speed',
        'features': {
            'sentiment_analysis': True,
            'emotional_dynamics': True,
            'grooming_detection': True,
            'intent_classification': True,
            'risk_assessment': False,
            'clinical_analysis': False,
        }
    },

    'deep': {
        'name': 'Deep Analysis',
        'description': 'Thorough analysis with all 36 passes (5-15 sec per conversation)',
        'passes': list(range(1, 37)),  # All passes 1-36
        'parallel_groups': 6,
        'cache_results': True,
        'enable_crisis_detection': True,
        'output_format': 'comprehensive',
        'performance_target': 'accuracy',
        'features': {
            'sentiment_analysis': True,
            'emotional_dynamics': True,
            'grooming_detection': True,
            'manipulation_detection': True,
            'deception_analysis': True,
            'intent_classification': True,
            'risk_assessment': True,
            'timeline_analysis': True,
            'person_analysis': True,
            'clinical_analysis': True,
            'advanced_linguistic': True,
            'recommendations': True,
        }
    },

    'clinical': {
        'name': 'Clinical Analysis',
        'description': 'Safety-focused clinical psychology analysis',
        'passes': [1, 2, 3, 7, 8, 21, 22, 23, 24, 25, 36],
        'parallel_groups': 3,
        'cache_results': True,
        'enable_crisis_detection': True,
        'output_format': 'clinical',
        'performance_target': 'balanced',
        'features': {
            'sentiment_analysis': True,
            'emotional_dynamics': True,
            'intent_classification': True,
            'risk_assessment': True,
            'cognitive_distortion': True,
            'attachment_style': True,
            'emotional_regulation': True,
            'trauma_language': True,
            'stress_indicators': True,
            'recommendations': True,
        },
        'thresholds': {
            'crisis_score': 0.7,
            'risk_threshold_critical': 0.8,
            'confidence_minimum': 0.6,
        }
    },

    'sentiment_only': {
        'name': 'Sentiment Analysis Only',
        'description': 'Just sentiment and emotional analysis (< 1 sec)',
        'passes': [1, 2, 3],
        'parallel_groups': 1,
        'cache_results': True,
        'enable_crisis_detection': False,
        'output_format': 'minimal',
        'performance_target': 'speed',
        'features': {
            'sentiment_analysis': True,
            'emotional_dynamics': True,
        }
    },

    'behavioral': {
        'name': 'Behavioral Analysis',
        'description': 'Focus on behavioral patterns (grooming, manipulation, deception)',
        'passes': [1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15],
        'parallel_groups': 3,
        'cache_results': True,
        'enable_crisis_detection': True,
        'output_format': 'standard',
        'performance_target': 'balanced',
        'features': {
            'sentiment_analysis': True,
            'grooming_detection': True,
            'manipulation_detection': True,
            'deception_analysis': True,
            'intent_classification': True,
            'risk_assessment': True,
            'person_analysis': True,
            'gaslighting_detection': True,
        }
    },

    'linguistic': {
        'name': 'Linguistic Analysis',
        'description': 'Advanced linguistic patterns and communication styles',
        'passes': [1, 2, 3, 16, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35],
        'parallel_groups': 4,
        'cache_results': True,
        'enable_crisis_detection': False,
        'output_format': 'standard',
        'performance_target': 'balanced',
        'features': {
            'sentiment_analysis': True,
            'language_patterns': True,
            'conflict_resolution': True,
            'topic_modeling': True,
            'cultural_context': True,
            'temporal_patterns': True,
            'politeness_analysis': True,
            'power_dynamics': True,
            'linguistic_complexity': True,
            'mirroring_detection': True,
            'reciprocity_balance': True,
        }
    },

    'research': {
        'name': 'Research Analysis',
        'description': 'Comprehensive analysis for research purposes',
        'passes': list(range(1, 37)),
        'parallel_groups': 6,
        'cache_results': True,
        'enable_crisis_detection': True,
        'output_format': 'comprehensive',
        'performance_target': 'accuracy',
        'include_confidence_scores': True,
        'include_raw_features': True,
        'include_explainability': True,
        'features': {
            'all': True,
        }
    },

    'legal': {
        'name': 'Legal Analysis',
        'description': 'Evidence-focused analysis for legal contexts',
        'passes': [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20],
        'parallel_groups': 4,
        'cache_results': True,
        'enable_crisis_detection': True,
        'output_format': 'legal',
        'performance_target': 'accuracy',
        'include_confidence_scores': True,
        'include_evidence_chain': True,
        'features': {
            'sentiment_analysis': True,
            'grooming_detection': True,
            'manipulation_detection': True,
            'deception_analysis': True,
            'timeline_analysis': True,
            'person_analysis': True,
            'gaslighting_detection': True,
            'pattern_correlation': True,
            'anomaly_detection': True,
            'cross_validation': True,
        },
        'thresholds': {
            'confidence_minimum': 0.7,
            'evidence_weight_minimum': 0.6,
        }
    },
}


# =============================================================================
# PRESET UTILITIES
# =============================================================================

def get_preset(preset_name: str) -> Dict[str, Any]:
    """
    Get a preset configuration by name

    Args:
        preset_name: Name of the preset ('quick', 'deep', 'clinical', etc.)

    Returns:
        Dict with preset configuration

    Raises:
        ValueError: If preset name is not found
    """
    if preset_name not in PRESETS:
        available = ', '.join(PRESETS.keys())
        raise ValueError(
            f"Unknown preset: '{preset_name}'. "
            f"Available presets: {available}"
        )

    return PRESETS[preset_name].copy()


def list_presets() -> List[Dict[str, str]]:
    """
    List all available presets with their descriptions

    Returns:
        List of dicts with 'name' and 'description' keys
    """
    return [
        {
            'name': name,
            'display_name': config['name'],
            'description': config['description'],
            'passes_count': len(config['passes']),
            'performance_target': config.get('performance_target', 'balanced'),
        }
        for name, config in PRESETS.items()
    ]


def merge_preset_with_overrides(
    preset_name: str,
    overrides: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Get a preset and merge it with custom overrides

    Args:
        preset_name: Name of the preset
        overrides: Dictionary of configuration overrides

    Returns:
        Merged configuration dict
    """
    config = get_preset(preset_name)

    if overrides:
        # Deep merge overrides
        for key, value in overrides.items():
            if key in config and isinstance(config[key], dict) and isinstance(value, dict):
                # Merge nested dicts
                config[key] = {**config[key], **value}
            else:
                # Override directly
                config[key] = value

    return config


def validate_preset_config(config: Dict[str, Any]) -> List[str]:
    """
    Validate a preset configuration

    Args:
        config: Configuration dictionary to validate

    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []

    # Required fields
    required_fields = ['passes', 'parallel_groups', 'cache_results']
    for field in required_fields:
        if field not in config:
            errors.append(f"Missing required field: '{field}'")

    # Validate passes
    if 'passes' in config:
        passes = config['passes']
        if not isinstance(passes, list):
            errors.append("'passes' must be a list")
        elif not all(isinstance(p, int) and 1 <= p <= 36 for p in passes):
            errors.append("'passes' must contain integers between 1 and 36")

    # Validate parallel_groups
    if 'parallel_groups' in config:
        pg = config['parallel_groups']
        if not isinstance(pg, int) or pg < 1 or pg > 6:
            errors.append("'parallel_groups' must be an integer between 1 and 6")

    # Validate performance_target
    if 'performance_target' in config:
        pt = config['performance_target']
        valid_targets = ['speed', 'balanced', 'accuracy']
        if pt not in valid_targets:
            errors.append(
                f"'performance_target' must be one of: {', '.join(valid_targets)}"
            )

    # Validate output_format
    if 'output_format' in config:
        of = config['output_format']
        valid_formats = ['minimal', 'standard', 'comprehensive', 'clinical', 'legal']
        if of not in valid_formats:
            errors.append(
                f"'output_format' must be one of: {', '.join(valid_formats)}"
            )

    return errors


def get_pass_dependencies() -> Dict[int, List[int]]:
    """
    Get the dependency map for all passes

    Returns:
        Dict mapping pass number to list of required pass numbers
    """
    return {
        1: [],  # No dependencies
        2: [],
        3: [2],
        4: [],
        5: [],
        6: [],
        7: [],
        8: [4, 5, 6, 7],
        9: [8],
        10: [2, 9],
        11: [],
        12: [11],
        13: [5, 11],
        14: [11],
        15: [8, 11, 13, 14],
        16: [2, 11],
        17: [4, 5, 6, 13],
        18: [3, 4, 9],
        19: [2, 9],
        20: [8, 17, 18],
        21: [],
        22: [],
        23: [],
        24: [],
        25: [],
        26: [],
        27: [],
        28: [],
        29: [],
        30: [],
        31: [26, 30],
        32: [30],
        33: [32],
        34: [33],
        35: [26, 27, 28, 29, 30, 31, 32, 33, 34],
        36: list(range(1, 36)),  # Depends on all previous passes
    }


def validate_pass_order(passes: List[int]) -> Tuple[bool, List[str]]:
    """
    Validate that passes are in a valid order (dependencies met)

    Args:
        passes: List of pass numbers to validate

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    dependencies = get_pass_dependencies()
    errors = []
    processed = set()

    for pass_num in passes:
        if pass_num not in dependencies:
            errors.append(f"Invalid pass number: {pass_num}")
            continue

        required = dependencies[pass_num]
        missing = [p for p in required if p not in processed]

        if missing:
            errors.append(
                f"Pass {pass_num} requires passes {missing} to run first"
            )

        processed.add(pass_num)

    return len(errors) == 0, errors


# =============================================================================
# PRESET RECOMMENDATIONS
# =============================================================================

def recommend_preset(
    input_size: Optional[int] = None,
    time_budget: Optional[float] = None,
    use_case: Optional[str] = None
) -> str:
    """
    Recommend a preset based on input characteristics

    Args:
        input_size: Number of messages in the conversation
        time_budget: Maximum processing time in seconds
        use_case: Use case ('clinical', 'legal', 'research', 'general')

    Returns:
        Name of recommended preset
    """
    # Use case takes priority
    if use_case:
        use_case = use_case.lower()
        if use_case in PRESETS:
            return use_case
        if use_case == 'general':
            return 'deep'

    # Time budget considerations
    if time_budget is not None:
        if time_budget < 2:
            return 'quick'
        elif time_budget < 5:
            return 'behavioral'
        elif time_budget < 10:
            return 'clinical'
        else:
            return 'deep'

    # Input size considerations
    if input_size is not None:
        if input_size < 50:
            return 'deep'  # Small dataset, can afford deep analysis
        elif input_size < 200:
            return 'clinical'
        elif input_size < 500:
            return 'behavioral'
        else:
            return 'quick'  # Large dataset, use quick analysis

    # Default recommendation
    return 'deep'
