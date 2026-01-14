#!/usr/bin/env python3
"""
Pass Factory

Factory for creating and configuring pipeline passes with all dependencies.
Simplifies pass instantiation and provides centralized configuration.
"""

import logging
from typing import Dict, Any, Optional, List

from .base_pass import BasePass, PassGroup
from .pass_registry import PassRegistry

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
from .clinical_synthesis import (
    Pass36RecommendationGenerator
)

logger = logging.getLogger(__name__)


class PassFactory:
    """
    Factory for creating pipeline passes with proper configuration.

    Handles:
    - Pass instantiation with dependencies
    - Configuration injection
    - Registry population
    - Parallel group assignment
    """

    def __init__(
        self,
        csv_validator,
        sentiment_analyzer,
        grooming_detector,
        manipulation_detector,
        deception_analyzer,
        intent_classifier,
        risk_scorer,
        person_analyzer,
        cognitive_distortion_detector=None,
        attachment_style_analyzer=None,
        emotional_regulation_tracker=None,
        trauma_language_detector=None,
        stress_indicator_analyzer=None,
        conflict_resolution_analyzer=None,
        topic_modeling_analyzer=None,
        cultural_context_analyzer=None,
        temporal_analyzer=None,
        politeness_analyzer=None,
        power_dynamics_analyzer=None,
        linguistic_complexity_analyzer=None,
        linguistic_mirroring_detector=None,
        reciprocity_analyzer=None,
        cache_manager=None,
        config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize pass factory with all required analyzers.

        Args:
            csv_validator: CSV validator instance
            sentiment_analyzer: Sentiment analysis engine
            grooming_detector: Grooming detection engine
            manipulation_detector: Manipulation detection engine
            deception_analyzer: Deception analysis engine
            intent_classifier: Intent classification engine
            risk_scorer: Risk scoring engine
            person_analyzer: Person analysis engine
            cognitive_distortion_detector: Cognitive distortion detection engine
            attachment_style_analyzer: Attachment style analysis engine
            emotional_regulation_tracker: Emotional regulation tracking engine
            trauma_language_detector: Trauma language detection engine
            stress_indicator_analyzer: Stress indicator analysis engine
            conflict_resolution_analyzer: Conflict resolution analysis engine
            topic_modeling_analyzer: Topic modeling analysis engine
            cultural_context_analyzer: Cultural context analysis engine
            temporal_analyzer: Temporal pattern analysis engine
            politeness_analyzer: Politeness analysis engine
            power_dynamics_analyzer: Power dynamics analysis engine
            linguistic_complexity_analyzer: Linguistic complexity analysis engine
            linguistic_mirroring_detector: Linguistic mirroring detection engine
            reciprocity_analyzer: Reciprocity analysis engine
            cache_manager: Optional cache manager for result caching
            config: Optional configuration dict for pass customization
        """
        self.csv_validator = csv_validator
        self.sentiment_analyzer = sentiment_analyzer
        self.grooming_detector = grooming_detector
        self.manipulation_detector = manipulation_detector
        self.deception_analyzer = deception_analyzer
        self.intent_classifier = intent_classifier
        self.risk_scorer = risk_scorer
        self.person_analyzer = person_analyzer
        self.cognitive_distortion_detector = cognitive_distortion_detector
        self.attachment_style_analyzer = attachment_style_analyzer
        self.emotional_regulation_tracker = emotional_regulation_tracker
        self.trauma_language_detector = trauma_language_detector
        self.stress_indicator_analyzer = stress_indicator_analyzer
        self.conflict_resolution_analyzer = conflict_resolution_analyzer
        self.topic_modeling_analyzer = topic_modeling_analyzer
        self.cultural_context_analyzer = cultural_context_analyzer
        self.temporal_analyzer = temporal_analyzer
        self.politeness_analyzer = politeness_analyzer
        self.power_dynamics_analyzer = power_dynamics_analyzer
        self.linguistic_complexity_analyzer = linguistic_complexity_analyzer
        self.linguistic_mirroring_detector = linguistic_mirroring_detector
        self.reciprocity_analyzer = reciprocity_analyzer
        self.cache_manager = cache_manager
        self.config = config or {}

    def create_registry(self, enabled_passes: Optional[List[int]] = None) -> PassRegistry:
        """
        Create a fully populated pass registry.

        Args:
            enabled_passes: Optional list of pass numbers to enable (None = all)

        Returns:
            PassRegistry with all configured passes
        """
        registry = PassRegistry()

        # Define all passes with their parallel groups
        pass_definitions = [
            (1, self._create_pass1, None),
            (2, self._create_pass2, None),
            (3, self._create_pass3, None),
            (4, self._create_pass4, 1),  # Parallel group 1
            (5, self._create_pass5, 1),  # Parallel group 1
            (6, self._create_pass6, 1),  # Parallel group 1
            (7, self._create_pass7, None),
            (8, self._create_pass8, None),
            (9, self._create_pass9, None),
            (10, self._create_pass10, None),
            (11, self._create_pass11, None),
            (12, self._create_pass12, 2),  # Parallel group 2
            (13, self._create_pass13, 2),  # Parallel group 2
            (14, self._create_pass14, 2),  # Parallel group 2
            (15, self._create_pass15, None),
            (16, self._create_pass16, None),
            (17, self._create_pass17, None),
            (18, self._create_pass18, 3),  # Parallel group 3
            (19, self._create_pass19, 3),  # Parallel group 3
            (20, self._create_pass20, None),
            # Clinical NLP passes (21-25) - Passes 21-23 can run in parallel
            (21, self._create_pass21, 4),  # Parallel group 4
            (22, self._create_pass22, 4),  # Parallel group 4
            (23, self._create_pass23, 4),  # Parallel group 4
            (24, self._create_pass24, 5),  # Parallel group 5
            (25, self._create_pass25, 5),  # Parallel group 5
            # Advanced Linguistic passes (26-35) - Passes 26-30 can run in parallel
            (26, self._create_pass26, 6),  # Parallel group 6
            (27, self._create_pass27, 6),  # Parallel group 6
            (28, self._create_pass28, 6),  # Parallel group 6
            (29, self._create_pass29, 6),  # Parallel group 6
            (30, self._create_pass30, 6),  # Parallel group 6
            (31, self._create_pass31, None),  # Depends on 26-30
            (32, self._create_pass32, None),  # Depends on 30
            (33, self._create_pass33, None),  # Depends on 32
            (34, self._create_pass34, None),  # Depends on 33
            (35, self._create_pass35, None),  # Synthesis pass
            (36, self._create_pass36, None),  # Recommendation generator
        ]

        # Register enabled passes
        for pass_num, creator_func, parallel_group in pass_definitions:
            if enabled_passes is None or pass_num in enabled_passes:
                pass_instance = creator_func()
                registry.register(pass_instance, parallel_group=parallel_group)
                logger.debug(f"Registered {pass_instance}")

        # Validate dependencies
        if not registry.validate_dependencies():
            raise ValueError("Pass dependencies validation failed")

        logger.info(f"Created registry with {len(registry)} passes")
        return registry

    # Pass creator methods
    def _create_pass1(self) -> BasePass:
        """Create Pass 1: Data Validation"""
        return Pass1_DataValidation(
            csv_validator=self.csv_validator,
            cache_manager=self.cache_manager
        )

    def _create_pass2(self) -> BasePass:
        """Create Pass 2: Sentiment Analysis"""
        return Pass2_SentimentAnalysis(
            sentiment_analyzer=self.sentiment_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass3(self) -> BasePass:
        """Create Pass 3: Emotional Dynamics"""
        return Pass3_EmotionalDynamics(
            cache_manager=self.cache_manager
        )

    def _create_pass4(self) -> BasePass:
        """Create Pass 4: Grooming Detection"""
        return Pass4_GroomingDetection(
            grooming_detector=self.grooming_detector,
            cache_manager=self.cache_manager
        )

    def _create_pass5(self) -> BasePass:
        """Create Pass 5: Manipulation Detection"""
        return Pass5_ManipulationDetection(
            manipulation_detector=self.manipulation_detector,
            cache_manager=self.cache_manager
        )

    def _create_pass6(self) -> BasePass:
        """Create Pass 6: Deception Analysis"""
        return Pass6_DeceptionAnalysis(
            deception_analyzer=self.deception_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass7(self) -> BasePass:
        """Create Pass 7: Intent Classification"""
        return Pass7_IntentClassification(
            intent_classifier=self.intent_classifier,
            cache_manager=self.cache_manager
        )

    def _create_pass8(self) -> BasePass:
        """Create Pass 8: Risk Assessment"""
        return Pass8_RiskAssessment(
            risk_scorer=self.risk_scorer,
            cache_manager=self.cache_manager
        )

    def _create_pass9(self) -> BasePass:
        """Create Pass 9: Timeline Analysis"""
        return Pass9_TimelineAnalysis(
            cache_manager=self.cache_manager
        )

    def _create_pass10(self) -> BasePass:
        """Create Pass 10: Contextual Insights"""
        return Pass10_ContextualInsights(
            cache_manager=self.cache_manager
        )

    def _create_pass11(self) -> BasePass:
        """Create Pass 11: Person Identification"""
        return Pass11_PersonIdentification(
            person_analyzer=self.person_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass12(self) -> BasePass:
        """Create Pass 12: Interaction Mapping"""
        return Pass12_InteractionMapping(
            person_analyzer=self.person_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass13(self) -> BasePass:
        """Create Pass 13: Gaslighting Detection"""
        return Pass13_GaslightingDetection(
            person_analyzer=self.person_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass14(self) -> BasePass:
        """Create Pass 14: Relationship Analysis"""
        return Pass14_RelationshipAnalysis(
            person_analyzer=self.person_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass15(self) -> BasePass:
        """Create Pass 15: Intervention Recommendations"""
        return Pass15_InterventionRecommendations(
            person_analyzer=self.person_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass16(self) -> BasePass:
        """Create Pass 16: Language Pattern Analysis"""
        return Pass16_LanguagePatternAnalysis(
            cache_manager=self.cache_manager
        )

    def _create_pass17(self) -> BasePass:
        """Create Pass 17: Cross-Validation"""
        return Pass17_CrossValidation(
            cache_manager=self.cache_manager
        )

    def _create_pass18(self) -> BasePass:
        """Create Pass 18: Pattern Correlation"""
        return Pass18_PatternCorrelation(
            cache_manager=self.cache_manager
        )

    def _create_pass19(self) -> BasePass:
        """Create Pass 19: Anomaly Detection"""
        return Pass19_AnomalyDetection(
            cache_manager=self.cache_manager
        )

    def _create_pass20(self) -> BasePass:
        """Create Pass 20: Final Confidence Assessment"""
        return Pass20_FinalConfidenceAssessment(
            cache_manager=self.cache_manager
        )

    # Clinical NLP pass creator methods (Passes 21-25)
    def _create_pass21(self) -> BasePass:
        """Create Pass 21: Cognitive Distortion Analysis"""
        return Pass21_CognitiveDistortionAnalysis(
            cognitive_distortion_detector=self.cognitive_distortion_detector,
            cache_manager=self.cache_manager
        )

    def _create_pass22(self) -> BasePass:
        """Create Pass 22: Attachment Style Assessment"""
        return Pass22_AttachmentStyleAssessment(
            attachment_style_analyzer=self.attachment_style_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass23(self) -> BasePass:
        """Create Pass 23: Emotional Regulation Evaluation"""
        return Pass23_EmotionalRegulationEvaluation(
            emotional_regulation_tracker=self.emotional_regulation_tracker,
            cache_manager=self.cache_manager
        )

    def _create_pass24(self) -> BasePass:
        """Create Pass 24: Trauma Language Detection"""
        return Pass24_TraumaLanguageDetection(
            trauma_language_detector=self.trauma_language_detector,
            cache_manager=self.cache_manager
        )

    def _create_pass25(self) -> BasePass:
        """Create Pass 25: Stress Indicator Analysis"""
        return Pass25_StressIndicatorAnalysis(
            stress_indicator_analyzer=self.stress_indicator_analyzer,
            cache_manager=self.cache_manager
        )

    # Advanced Linguistic pass creator methods (Passes 26-35)
    def _create_pass26(self) -> BasePass:
        """Create Pass 26: Conflict Resolution Analysis"""
        return Pass26_ConflictResolutionAnalysis(
            conflict_resolution_analyzer=self.conflict_resolution_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass27(self) -> BasePass:
        """Create Pass 27: Topic Modeling Analysis"""
        return Pass27_TopicModelingAnalysis(
            topic_modeling_analyzer=self.topic_modeling_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass28(self) -> BasePass:
        """Create Pass 28: Cultural Context Analysis"""
        return Pass28_CulturalContextAnalysis(
            cultural_context_analyzer=self.cultural_context_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass29(self) -> BasePass:
        """Create Pass 29: Temporal Pattern Analysis"""
        return Pass29_TemporalPatternAnalysis(
            temporal_analyzer=self.temporal_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass30(self) -> BasePass:
        """Create Pass 30: Politeness Formality Analysis"""
        return Pass30_PolitenessFormalizAnalysis(
            politeness_analyzer=self.politeness_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass31(self) -> BasePass:
        """Create Pass 31: Power Dynamics Analysis"""
        return Pass31_PowerDynamicsAnalysis(
            power_dynamics_analyzer=self.power_dynamics_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass32(self) -> BasePass:
        """Create Pass 32: Linguistic Complexity Analysis"""
        return Pass32_LinguisticComplexityAnalysis(
            linguistic_complexity_analyzer=self.linguistic_complexity_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass33(self) -> BasePass:
        """Create Pass 33: Linguistic Mirroring Analysis"""
        return Pass33_LinguisticMirroringAnalysis(
            linguistic_mirroring_detector=self.linguistic_mirroring_detector,
            cache_manager=self.cache_manager
        )

    def _create_pass34(self) -> BasePass:
        """Create Pass 34: Reciprocity Balance Analysis"""
        return Pass34_ReciprocityBalanceAnalysis(
            reciprocity_analyzer=self.reciprocity_analyzer,
            cache_manager=self.cache_manager
        )

    def _create_pass35(self) -> BasePass:
        """Create Pass 35: Advanced Cross-Linguistic Validation"""
        return Pass35_AdvancedCrossLinguisticValidation(
            cache_manager=self.cache_manager
        )

    def _create_pass36(self) -> BasePass:
        """Create Pass 36: Recommendation Generator"""
        return Pass36RecommendationGenerator(
            cache_manager=self.cache_manager,
            config=self.config.get('recommendation_generator') if self.config else None
        )

    def create_custom_registry(self, pass_configs: List[Dict[str, Any]]) -> PassRegistry:
        """
        Create a custom registry with specific pass configurations.

        Args:
            pass_configs: List of dicts with 'pass_number', 'enabled', 'parallel_group'

        Returns:
            PassRegistry with custom configuration

        Example:
            pass_configs = [
                {'pass_number': 1, 'enabled': True},
                {'pass_number': 2, 'enabled': True},
                {'pass_number': 3, 'enabled': False},  # Skip pass 3
                # ...
            ]
        """
        registry = PassRegistry()

        for config in pass_configs:
            pass_num = config['pass_number']
            enabled = config.get('enabled', True)
            parallel_group = config.get('parallel_group')

            if not enabled:
                continue

            # Get creator function
            creator_func = getattr(self, f'_create_pass{pass_num}', None)
            if creator_func is None:
                logger.warning(f"No creator function for pass {pass_num}")
                continue

            pass_instance = creator_func()
            registry.register(pass_instance, parallel_group=parallel_group)

        if not registry.validate_dependencies():
            raise ValueError("Custom pass dependencies validation failed")

        return registry

    def get_pass_info(self) -> Dict[str, Any]:
        """
        Get information about all available passes.

        Returns:
            Dict with pass information
        """
        return {
            'total_passes': 36,
            'groups': {
                'normalization': [1, 2, 3],
                'behavioral': [4, 5, 6],
                'communication': [7, 8, 26, 27, 28, 29, 30],
                'timeline': [9, 10, 29],
                'person_centric': [11, 12, 13, 14, 15, 21, 22, 23, 24, 25, 31, 33, 34],
                'advanced_analysis': [16, 17, 18, 19, 20],
                'clinical_nlp': [21, 22, 23, 24, 25],
                'advanced_linguistic': [26, 27, 28, 29, 30, 31, 32, 33, 34, 35],
                'clinical_synthesis': [36]
            },
            'parallel_groups': {
                1: [4, 5, 6],  # Behavioral passes
                2: [12, 13, 14],  # Person analysis passes
                3: [18, 19],  # Pattern correlation and anomaly detection
                4: [21, 22, 23],  # Clinical psychology passes
                5: [24, 25],  # Trauma and stress analysis
                6: [26, 27, 28, 29, 30]  # Linguistic analysis passes
            },
            'dependencies': {
                3: [2],
                8: [4, 5, 6, 7],
                9: [8],
                10: [2, 9],
                12: [11],
                13: [5, 11],
                14: [11],
                15: [8, 11, 13, 14],
                16: [2, 11],
                17: [4, 5, 6, 13],
                18: [3, 4, 9],
                19: [2, 9],
                20: [8, 17, 18],
                # Clinical NLP passes (21-25) independent
                # Advanced linguistic passes
                31: ['conflict_resolution_analysis', 'politeness_formality_analysis'],
                32: ['politeness_formality_analysis'],
                33: ['linguistic_complexity_analysis'],
                34: ['linguistic_mirroring_analysis'],
                35: [
                    'conflict_resolution_analysis',
                    'topic_modeling_analysis',
                    'cultural_context_analysis',
                    'temporal_pattern_analysis',
                    'politeness_formality_analysis',
                    'power_dynamics_analysis',
                    'linguistic_complexity_analysis',
                    'linguistic_mirroring_analysis',
                    'reciprocity_balance_analysis'
                ],
                36: [  # All passes 1-35
                    'data_validation',
                    'sentiment_analysis',
                    'emotional_dynamics',
                    'grooming_detection',
                    'manipulation_detection',
                    'deception_analysis',
                    'intent_classification',
                    'risk_assessment',
                    'timeline_analysis',
                    'contextual_insights',
                    'person_identification',
                    'interaction_mapping',
                    'gaslighting_detection',
                    'relationship_analysis',
                    'intervention_recommendations',
                    'cognitive_distortion_analysis',
                    'attachment_style_assessment',
                    'emotional_regulation_evaluation',
                    'trauma_language_detection',
                    'stress_indicator_analysis',
                    'conflict_resolution_analysis',
                    'topic_modeling_analysis',
                    'cultural_context_analysis',
                    'temporal_pattern_analysis',
                    'politeness_formality_analysis',
                    'power_dynamics_analysis',
                    'linguistic_complexity_analysis',
                    'linguistic_mirroring_analysis',
                    'reciprocity_balance_analysis',
                    'advanced_cross_linguistic_validation'
                ]
            }
        }
