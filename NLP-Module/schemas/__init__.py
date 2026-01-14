"""
NLP Schemas Package

This package provides the unified NLP output schema and adapters for
converting existing analyzer outputs to a standardized format.

Components:
- unified_output.py: Core data classes and UnifiedNLPOutput
- adapters.py: Adapter classes for each analyzer type
- unified_nlp_output_v1.json: JSON Schema for validation

Usage:
    from nlp.schemas import (
        UnifiedNLPOutput,
        DetectedPattern,
        RiskAssessment,
        convert_to_unified,
        validate_nlp_output
    )

    # Create unified output directly
    output = UnifiedNLPOutput(
        analyzer_type="my_analyzer",
        processing_metadata=ProcessingMetadata(...),
        findings=Findings(...),
        risk_assessment=RiskAssessment(...)
    )

    # Or convert from existing analyzer output
    unified = convert_to_unified(
        "cognitive_distortion_detector",
        detector.detect_distortions(messages)
    )

    # Validate against schema
    is_valid = validate_nlp_output(unified)

    # Convert for report generation
    report_data = unified.to_report_format()

Version: 1.0.0
"""

from .unified_output import (
    # Core classes
    UnifiedNLPOutput,
    DetectedPattern,
    RiskAssessment,
    ProcessingMetadata,
    Findings,
    InputSummary,
    # Clinical structures
    ClinicalIndicators,
    ClinicalScales,
    RelationshipDynamics,
    LinguisticAnalysis,
    Recommendations,
    SpeakerProfile,
    ConversationAnalysis,
    # Supporting classes
    RiskFactor,
    ProtectiveFactor,
    CrisisResource,
    ClinicalReferral,
    TherapeuticIntervention,
    # Utilities
    validate_nlp_output,
    normalize_risk_level,
    normalize_severity_to_score,
    # Constants
    DEFAULT_CRISIS_RESOURCES
)

from .adapters import (
    BaseAdapter,
    # Clinical/Safety adapters
    CognitiveDistortionAdapter,
    TraumaLanguageAdapter,
    SelfHarmIndicatorAdapter,
    SentimentAnalyzerAdapter,
    AttachmentStyleAdapter,
    EmotionalRegulationAdapter,
    # Linguistic adapters
    LinguisticComplexityAdapter,
    LinguisticMirroringAdapter,
    PolitenessAdapter,
    TopicModelingAdapter,
    CulturalContextAdapter,
    EmpathAdapter,
    # Behavioral/Contextual adapters
    SocialNetworkAdapter,
    DigitalFootprintAdapter,
    SubstanceReferenceAdapter,
    StressIndicatorAdapter,
    # Relationship/Interpersonal adapters
    ConflictResolutionAdapter,
    ReciprocityAdapter,
    CoercionTacticsAdapter,
    BoundaryViolationAdapter,
    LoveBombingAdapter,
    PowerDynamicsAdapter,
    # Core analysis adapters
    ManipulationDetectorAdapter,
    DeceptionAnalyzerAdapter,
    GroomingDetectorAdapter,
    IntentClassifierAdapter,
    RiskScorerAdapter,
    # Utility/Support adapters
    PersonAnalyzerAdapter,
    AIContentDetectorAdapter,
    TemporalAnalyzerAdapter,
    ConfidenceScorerAdapter,
    PsychologyAgentAdapter,
    LongitudinalTrackerAdapter,
    # Registry and utilities
    ADAPTER_REGISTRY,
    get_adapter,
    convert_to_unified
)

__version__ = "1.0.0"

__all__ = [
    # Core classes
    "UnifiedNLPOutput",
    "DetectedPattern",
    "RiskAssessment",
    "ProcessingMetadata",
    "Findings",
    "InputSummary",
    # Clinical structures
    "ClinicalIndicators",
    "ClinicalScales",
    "RelationshipDynamics",
    "LinguisticAnalysis",
    "Recommendations",
    "SpeakerProfile",
    "ConversationAnalysis",
    # Supporting classes
    "RiskFactor",
    "ProtectiveFactor",
    "CrisisResource",
    "ClinicalReferral",
    "TherapeuticIntervention",
    # Adapters - Clinical/Safety
    "BaseAdapter",
    "CognitiveDistortionAdapter",
    "TraumaLanguageAdapter",
    "SelfHarmIndicatorAdapter",
    "SentimentAnalyzerAdapter",
    "AttachmentStyleAdapter",
    "EmotionalRegulationAdapter",
    # Adapters - Linguistic
    "LinguisticComplexityAdapter",
    "LinguisticMirroringAdapter",
    "PolitenessAdapter",
    "TopicModelingAdapter",
    "CulturalContextAdapter",
    "EmpathAdapter",
    # Adapters - Behavioral/Contextual
    "SocialNetworkAdapter",
    "DigitalFootprintAdapter",
    "SubstanceReferenceAdapter",
    "StressIndicatorAdapter",
    # Adapters - Relationship/Interpersonal
    "ConflictResolutionAdapter",
    "ReciprocityAdapter",
    "CoercionTacticsAdapter",
    "BoundaryViolationAdapter",
    "LoveBombingAdapter",
    "PowerDynamicsAdapter",
    # Adapters - Core analysis
    "ManipulationDetectorAdapter",
    "DeceptionAnalyzerAdapter",
    "GroomingDetectorAdapter",
    "IntentClassifierAdapter",
    "RiskScorerAdapter",
    # Adapters - Utility/Support
    "PersonAnalyzerAdapter",
    "AIContentDetectorAdapter",
    "TemporalAnalyzerAdapter",
    "ConfidenceScorerAdapter",
    "PsychologyAgentAdapter",
    "LongitudinalTrackerAdapter",
    # Registry and utilities
    "ADAPTER_REGISTRY",
    "get_adapter",
    "convert_to_unified",
    # Utilities
    "validate_nlp_output",
    "normalize_risk_level",
    "normalize_severity_to_score",
    # Constants
    "DEFAULT_CRISIS_RESOURCES"
]
