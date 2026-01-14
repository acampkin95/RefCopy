"""
Pipeline Passes Package

Modular pass implementations for the 35-pass unified analysis pipeline.

OPTIMIZED PASS ORDER (P2-001 Resolution):
Clinical psychology passes (21-25) now run BEFORE behavioral detection (4-6)
to ensure clinical context informs behavioral risk assessments.

Pass Groups:
- normalization_passes: Passes 1-3 (Data validation, sentiment, emotional dynamics)
- clinical_psychology_passes: Passes 21-25 (Clinical context) - RUN EARLY
- behavioral_passes: Passes 4-6 (Grooming, manipulation, deception detection)
- communication_passes: Passes 7-8 (Intent classification, risk assessment)
- timeline_passes: Passes 9-10 (Timeline analysis, contextual insights)
- person_passes: Passes 11-15 (Person-centric analysis and interventions)
- advanced_passes: Passes 16-20 (Cross-validation, correlation, confidence)
- advanced_linguistic_passes: Passes 26-35 (Linguistic analysis)

Architecture Improvements:
- Unified Risk Taxonomy (P2-002): Standardized 5-level risk system
- Quality Gates (P2-003): Confidence thresholds between passes
- Clinical Quality Gates (P2-004): Validation for high-risk findings

Advanced Features:
- Pass Factory: Easy pass instantiation and registry creation
- Metrics System: Comprehensive execution metrics and statistics
- Hooks System: Before/after execution hooks with conditional execution
- Profiler: Detailed performance profiling (CPU, memory, I/O)
- Configuration: Flexible pass configuration with presets
- Visualizer: Execution timelines, graphs, and HTML reports
- Comparator: Result comparison and regression testing
"""

from .base_pass import BasePass, PassResult, PassGroup
from .pass_registry import PassRegistry, PassMetadata

# Import all pass classes
from .normalization_passes import (
    Pass1_DataValidation,
    Pass2_SentimentAnalysis,
    Pass3_EmotionalDynamics
)
from .behavioral_passes import (
    Pass4_GroomingDetection,
    Pass5_ManipulationDetection,
    Pass6_DeceptionAnalysis
)
from .communication_passes import (
    Pass7_IntentClassification,
    Pass8_RiskAssessment
)
from .timeline_passes import (
    Pass9_TimelineAnalysis,
    Pass10_ContextualInsights
)
from .person_passes import (
    Pass11_PersonIdentification,
    Pass12_InteractionMapping,
    Pass13_GaslightingDetection,
    Pass14_RelationshipAnalysis,
    Pass15_InterventionRecommendations
)

# Import advanced features
from .pass_factory import PassFactory
from .pass_metrics import (
    PassMetricsCollector,
    PassExecutionMetrics,
    PipelineMetrics,
    get_metrics_collector
)
from .pass_hooks import (
    PassHookManager,
    HookType,
    HookContext,
    ConditionalExecutionManager,
    get_hook_manager
)
from .pass_profiler import (
    PassProfiler,
    ProfileData,
    get_profiler
)
from .pass_config import (
    PassConfig,
    PipelineConfig,
    PassConfigManager,
    get_config_manager
)
from .pass_visualizer import (
    PassVisualizer,
    get_visualizer
)
from .pass_comparator import (
    PassResultComparator,
    get_comparator
)
from .confidence_framework import (
    ConfidenceLevel,
    Evidence,
    Finding,
    ConfidenceScorer,
    EvidenceAggregator,
    get_evidence_aggregator
)
from .advanced_passes import (
    Pass16_LanguagePatternAnalysis,
    Pass17_CrossValidation,
    Pass18_PatternCorrelation,
    Pass19_AnomalyDetection,
    Pass20_FinalConfidenceAssessment
)
from .clinical_psychology_passes import (
    Pass21_CognitiveDistortionAnalysis,
    Pass22_AttachmentStyleAssessment,
    Pass23_EmotionalRegulationEvaluation,
    Pass24_TraumaLanguageDetection,
    Pass25_StressIndicatorAnalysis
)
from .advanced_linguistic_passes import (
    Pass26_ConflictResolutionAnalysis,
    Pass27_TopicModelingAnalysis,
    Pass28_CulturalContextAnalysis,
    Pass29_TemporalPatternAnalysis,
    Pass30_PolitenessFormalizAnalysis,
    Pass31_PowerDynamicsAnalysis,
    Pass32_LinguisticComplexityAnalysis,
    Pass33_LinguisticMirroringAnalysis,
    Pass34_ReciprocityBalanceAnalysis,
    Pass35_AdvancedCrossLinguisticValidation
)

# Architecture improvements (P2-001 through P2-004)
from .unified_risk_taxonomy import (
    RiskLevel,
    UnifiedRiskAssessment,
    convert_risk_level,
    convert_score_to_risk_level,
    normalize_risk_score,
    aggregate_risk_scores,
    get_risk_level_display,
    RISK_THRESHOLDS,
    FOUR_TO_FIVE_LEVEL_MAPPINGS
)
from .pass_ordering import (
    ExecutionPhase,
    PassOrderEntry,
    PassOrderManager,
    get_pass_order_manager,
    get_optimized_execution_order,
    validate_pass_order,
    OPTIMIZED_PASS_ORDER
)
from .quality_gates import (
    QualityGateType,
    GateStatus,
    QualityGateResult,
    QualityGateConfig,
    QualityGateEvaluator,
    FlaggedFinding,
    ConfidencePropagation,
    get_gate_evaluator,
    evaluate_quality_gates,
    DEFAULT_QUALITY_GATES
)
from .celery_progress_hooks import (
    CeleryProgressTracker,
    CeleryProgressCallback,
    WebSocketProgressCallback,
    ProgressEvent,
    ProgressEventType,
    PipelineStage,
    create_celery_progress_callback,
    create_websocket_progress_callback,
    LoggingProgressCallback
)
from .error_recovery import (
    ErrorRecoveryManager,
    RecoveryResult,
    RetryPolicy,
    CircuitBreaker,
    CircuitBreakerConfig,
    ErrorSeverity,
    RecoveryStrategy,
    get_recovery_manager,
    with_recovery,
    configure_default_recovery_policies
)

__all__ = [
    # Base classes
    'BasePass',
    'PassResult',
    'PassGroup',
    'PassRegistry',
    'PassMetadata',

    # Normalization passes
    'Pass1_DataValidation',
    'Pass2_SentimentAnalysis',
    'Pass3_EmotionalDynamics',

    # Behavioral passes
    'Pass4_GroomingDetection',
    'Pass5_ManipulationDetection',
    'Pass6_DeceptionAnalysis',

    # Communication passes
    'Pass7_IntentClassification',
    'Pass8_RiskAssessment',

    # Timeline passes
    'Pass9_TimelineAnalysis',
    'Pass10_ContextualInsights',

    # Person passes
    'Pass11_PersonIdentification',
    'Pass12_InteractionMapping',
    'Pass13_GaslightingDetection',
    'Pass14_RelationshipAnalysis',
    'Pass15_InterventionRecommendations',

    # Advanced features
    'PassFactory',
    'PassMetricsCollector',
    'PassExecutionMetrics',
    'PipelineMetrics',
    'get_metrics_collector',
    'PassHookManager',
    'HookType',
    'HookContext',
    'ConditionalExecutionManager',
    'get_hook_manager',
    'PassProfiler',
    'ProfileData',
    'get_profiler',
    'PassConfig',
    'PipelineConfig',
    'PassConfigManager',
    'get_config_manager',
    'PassVisualizer',
    'get_visualizer',
    'PassResultComparator',
    'get_comparator',

    # Confidence framework
    'ConfidenceLevel',
    'Evidence',
    'Finding',
    'ConfidenceScorer',
    'EvidenceAggregator',
    'get_evidence_aggregator',

    # Advanced passes (16-20)
    'Pass16_LanguagePatternAnalysis',
    'Pass17_CrossValidation',
    'Pass18_PatternCorrelation',
    'Pass19_AnomalyDetection',
    'Pass20_FinalConfidenceAssessment',

    # Clinical Psychology passes (21-25)
    'Pass21_CognitiveDistortionAnalysis',
    'Pass22_AttachmentStyleAssessment',
    'Pass23_EmotionalRegulationEvaluation',
    'Pass24_TraumaLanguageDetection',
    'Pass25_StressIndicatorAnalysis',

    # Advanced Linguistic passes (26-35)
    'Pass26_ConflictResolutionAnalysis',
    'Pass27_TopicModelingAnalysis',
    'Pass28_CulturalContextAnalysis',
    'Pass29_TemporalPatternAnalysis',
    'Pass30_PolitenessFormalizAnalysis',
    'Pass31_PowerDynamicsAnalysis',
    'Pass32_LinguisticComplexityAnalysis',
    'Pass33_LinguisticMirroringAnalysis',
    'Pass34_ReciprocityBalanceAnalysis',
    'Pass35_AdvancedCrossLinguisticValidation',

    # Unified Risk Taxonomy (P2-002)
    'RiskLevel',
    'UnifiedRiskAssessment',
    'convert_risk_level',
    'convert_score_to_risk_level',
    'normalize_risk_score',
    'aggregate_risk_scores',
    'get_risk_level_display',
    'RISK_THRESHOLDS',
    'FOUR_TO_FIVE_LEVEL_MAPPINGS',

    # Pass Ordering (P2-001)
    'ExecutionPhase',
    'PassOrderEntry',
    'PassOrderManager',
    'get_pass_order_manager',
    'get_optimized_execution_order',
    'validate_pass_order',
    'OPTIMIZED_PASS_ORDER',

    # Quality Gates (P2-003, P2-004)
    'QualityGateType',
    'GateStatus',
    'QualityGateResult',
    'QualityGateConfig',
    'QualityGateEvaluator',
    'FlaggedFinding',
    'ConfidencePropagation',
    'get_gate_evaluator',
    'evaluate_quality_gates',
    'DEFAULT_QUALITY_GATES',

    # Celery Progress Hooks (Pipeline Integration)
    'CeleryProgressTracker',
    'CeleryProgressCallback',
    'WebSocketProgressCallback',
    'ProgressEvent',
    'ProgressEventType',
    'PipelineStage',
    'create_celery_progress_callback',
    'create_websocket_progress_callback',
    'LoggingProgressCallback',

    # Error Recovery Framework
    'ErrorRecoveryManager',
    'RecoveryResult',
    'RetryPolicy',
    'CircuitBreaker',
    'CircuitBreakerConfig',
    'ErrorSeverity',
    'RecoveryStrategy',
    'get_recovery_manager',
    'with_recovery',
    'configure_default_recovery_policies',
]
