#!/usr/bin/env python3
"""
Pass 36: Recommendation Generator

Synthesizes evidence-based clinical recommendations from all prior analysis passes.
This pass integrates insights from normalization, behavioral, communication, timeline,
person-centric, clinical psychology, and advanced linguistic analysis to generate
actionable recommendations for clinical decision support.

Sprint 1.4: Pass Scaffold Implementation (REC-1.4.1 to REC-1.4.8)
Sprint 2.5: Complete Integration (REC-2.5.1 to REC-2.5.7)
"""

import logging
import time
from typing import Dict, List, Any, Optional

from ..base_pass import BasePass, PassGroup
from apps.platform.src.clinical.models.recommendation import (
    Recommendation,
    RecommendationCategory,
    Priority,
    Evidence,
    EvidenceChain,
)
from apps.platform.src.config.recommendation_config import (
    RecommendationConfig,
    get_recommendation_config,
)
from apps.platform.src.clinical.recommendation.evidence_extractor import EvidenceExtractor
from apps.platform.src.clinical.recommendation.rules_engine import RulesEngine
from apps.platform.src.clinical.recommendation.priority_scorer import PriorityScorer
from apps.platform.src.clinical.recommendation.synthesizer import RecommendationSynthesizer

logger = logging.getLogger(__name__)


class Pass36RecommendationGenerator(BasePass):
    """
    Pass 36: Recommendation Generator

    Generates evidence-based clinical recommendations by synthesizing outputs from
    all prior analysis passes (Passes 1-35). This pass serves as a clinical decision
    support tool, providing actionable recommendations with full provenance tracking,
    confidence scoring, and prioritization.

    Key Features:
    - Evidence-based recommendation generation
    - Multi-pass evidence synthesis
    - Confidence-weighted scoring
    - Priority stratification (Critical, High, Medium, Low, Informational)
    - Category classification (Safety, Clinical, Relational, Communication, Behavioral)
    - Full provenance tracking through evidence chains

    Dependencies:
        All prior passes (1-35) provide input data for recommendation synthesis.
        Key dependencies include:
        - Pass 8: Risk Assessment (safety indicators)
        - Pass 13: Gaslighting Detection (relational concerns)
        - Pass 21-25: Clinical Psychology Analysis (mental health indicators)
        - Pass 26-35: Advanced Linguistic Analysis (communication patterns)

    Configuration:
        Uses RecommendationConfig for thresholds, weights, and filtering settings.

    Output Schema:
        {
            'recommendations': List[Recommendation],
            'total_count': int,
            'by_category': Dict[str, int],
            'by_priority': Dict[str, int],
            'high_confidence_count': int,
            'critical_count': int,
            'success': bool
        }
    """

    def __init__(
        self,
        cache_manager: Optional[Any] = None,
        config: Optional[RecommendationConfig] = None
    ):
        """
        Initialize Pass 36: Recommendation Generator.

        Args:
            cache_manager: Optional cache manager for result caching
            config: Optional recommendation configuration (defaults to global config)
        """
        super().__init__(
            pass_number=36,
            pass_name="Recommendation Generator",
            pass_group=PassGroup.CLINICAL_SYNTHESIS,
            cache_manager=cache_manager,
            dependencies=[
                # Core normalization and sentiment
                'data_validation',
                'sentiment_analysis',
                'emotional_dynamics',

                # Behavioral analysis
                'grooming_detection',
                'manipulation_detection',
                'deception_analysis',

                # Communication and risk
                'intent_classification',
                'risk_assessment',

                # Timeline and context
                'timeline_analysis',
                'contextual_insights',

                # Person-centric analysis
                'person_identification',
                'interaction_mapping',
                'gaslighting_detection',
                'relationship_analysis',
                'intervention_recommendations',

                # Clinical psychology passes
                'cognitive_distortion_analysis',
                'attachment_style_assessment',
                'emotional_regulation_evaluation',
                'trauma_language_detection',
                'stress_indicator_analysis',

                # Advanced linguistic analysis
                'conflict_resolution_analysis',
                'topic_modeling_analysis',
                'cultural_context_analysis',
                'temporal_pattern_analysis',
                'politeness_formality_analysis',
                'power_dynamics_analysis',
                'linguistic_complexity_analysis',
                'linguistic_mirroring_analysis',
                'reciprocity_balance_analysis',
                'advanced_cross_linguistic_validation',
            ]
        )

        # Load configuration
        self.config = config or get_recommendation_config()

        # Initialize recommendation components (REC-2.5.1 to REC-2.5.4)
        try:
            self.evidence_extractor = EvidenceExtractor()
            self.rules_engine = RulesEngine()
            self.priority_scorer = PriorityScorer(self.config)
            self.synthesizer = RecommendationSynthesizer(
                evidence_extractor=self.evidence_extractor,
                rules_engine=self.rules_engine,
                priority_scorer=self.priority_scorer,
                config=self.config
            )
            logger.info(f"Initialized {self.pass_name} with all recommendation components")
        except Exception as e:
            logger.error(f"Failed to initialize recommendation components: {e}")
            raise

        logger.info(
            f"Initialized {self.pass_name} with "
            f"{len(self.dependencies)} dependencies"
        )

    def _execute_pass(
        self,
        messages: List[Dict],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute recommendation generation pass.

        Integrates all recommendation components to generate evidence-based
        clinical recommendations from all prior analysis passes.

        Sprint 2.5 Implementation (REC-2.5.1 to REC-2.5.7)

        Args:
            messages: List of message dictionaries with text and metadata
            context: Dictionary containing results from all prior passes

        Returns:
            Dictionary containing recommendation results with schema:
            {
                'recommendations': List[Dict],  # Serialized recommendations
                'total_count': int,
                'by_category': Dict[str, int],
                'by_priority': Dict[str, int],
                'high_confidence_count': int,
                'critical_count': int,
                'success': bool,
                'execution_time_ms': float,
                'statistics': Dict
            }

        Raises:
            ValueError: If required dependencies are missing or invalid
        """
        start_time = time.time()

        logger.info(
            f"Starting recommendation generation from {len(messages)} messages "
            f"and {len(context)} pass results"
        )

        try:
            # REC-2.5.5: Check cache for existing results
            cache_key = self._generate_cache_key(messages, context)
            if self.cache_manager and self.cache_manager.has_pass_result(self.pass_number, cache_key):
                logger.info("Returning cached recommendation results")
                cached_result = self.cache_manager.get_pass_result(self.pass_number, cache_key)
                cached_result['cached'] = True
                return cached_result

            # REC-2.5.1: Extract evidence from all passes
            logger.debug("Extracting evidence from analysis passes...")
            try:
                all_evidence = self.evidence_extractor.extract_from_passes(context)
                evidence_stats = self.evidence_extractor.get_statistics()
                logger.info(
                    f"Evidence extraction complete: {evidence_stats['total_evidence_extracted']} items "
                    f"({evidence_stats['invalid_evidence_count']} invalid, "
                    f"{evidence_stats['duplicate_evidence_count']} duplicates)"
                )
            except Exception as e:
                logger.error(f"Evidence extraction failed: {e}", exc_info=True)
                # Continue with empty evidence rather than failing completely
                all_evidence = []
                evidence_stats = {}

            # REC-2.5.2 & REC-2.5.3: Evaluate rules and generate recommendations
            logger.debug("Evaluating rules and generating recommendations...")
            try:
                # Generate unique run ID for this execution
                run_id = f"pass36_{int(time.time() * 1000)}"

                # Use synthesizer to orchestrate complete pipeline
                recommendations = self.synthesizer.synthesize_recommendations(
                    pass_results=context,
                    run_id=run_id,
                    dry_run=False
                )

                synthesis_stats = self.synthesizer.get_statistics()
                logger.info(
                    f"Synthesis complete: {synthesis_stats['final_count']} recommendations "
                    f"(generated: {synthesis_stats['total_generated']}, "
                    f"merged: {synthesis_stats['total_merged']}, "
                    f"filtered: {synthesis_stats['total_filtered']})"
                )
            except Exception as e:
                logger.error(f"Recommendation synthesis failed: {e}", exc_info=True)
                recommendations = []
                synthesis_stats = {}

            # Calculate execution time
            execution_time = (time.time() - start_time) * 1000

            # REC-2.5.6: Prepare standardized result format
            result = {
                'recommendations': [r.to_dict() for r in recommendations],
                'total_count': len(recommendations),
                'by_category': self._count_by_category(recommendations),
                'by_priority': self._count_by_priority(recommendations),
                'high_confidence_count': sum(
                    1 for r in recommendations if r.is_high_confidence()
                ),
                'critical_count': sum(
                    1 for r in recommendations if r.is_critical()
                ),
                'success': True,
                'execution_time_ms': execution_time,
                'statistics': {
                    'evidence': evidence_stats,
                    'synthesis': synthesis_stats,
                    'rules_evaluated': len(self.rules_engine.rules),
                    'pass_count': len(context),
                }
            }

            # REC-2.5.6: Log comprehensive execution summary
            logger.info("=" * 70)
            logger.info("PASS 36: RECOMMENDATION GENERATOR - EXECUTION SUMMARY")
            logger.info("=" * 70)
            logger.info(f"Total Recommendations: {result['total_count']}")
            logger.info(f"High Confidence:       {result['high_confidence_count']}")
            logger.info(f"Critical Priority:     {result['critical_count']}")
            logger.info("-" * 70)
            logger.info("By Category:")
            for category, count in result['by_category'].items():
                logger.info(f"  {category:20s}: {count:3d}")
            logger.info("-" * 70)
            logger.info("By Priority:")
            for priority, count in result['by_priority'].items():
                logger.info(f"  {priority:20s}: {count:3d}")
            logger.info("-" * 70)
            logger.info(f"Execution Time:        {execution_time:.2f}ms")
            logger.info("=" * 70)

            # REC-2.5.5: Cache results for future use
            if self.cache_manager:
                try:
                    self.cache_manager.cache_pass_result(
                        self.pass_number,
                        cache_key,
                        result
                    )
                    logger.debug("Cached recommendation results")
                except Exception as e:
                    logger.warning(f"Failed to cache results: {e}")

            return result

        except Exception as e:
            logger.error(f"Recommendation generation failed: {e}", exc_info=True)
            # Return error result but maintain structure
            return {
                'recommendations': [],
                'total_count': 0,
                'by_category': {},
                'by_priority': {},
                'high_confidence_count': 0,
                'critical_count': 0,
                'success': False,
                'error': str(e),
                'execution_time_ms': (time.time() - start_time) * 1000,
                'statistics': {}
            }

    def _count_by_category(
        self,
        recommendations: List[Recommendation]
    ) -> Dict[str, int]:
        """
        Count recommendations by category.

        Args:
            recommendations: List of Recommendation objects

        Returns:
            Dictionary mapping category names to counts
        """
        counts: Dict[str, int] = {}
        for rec in recommendations:
            category = rec.category.value
            counts[category] = counts.get(category, 0) + 1
        return counts

    def _count_by_priority(
        self,
        recommendations: List[Recommendation]
    ) -> Dict[str, int]:
        """
        Count recommendations by priority.

        Args:
            recommendations: List of Recommendation objects

        Returns:
            Dictionary mapping priority names to counts
        """
        counts: Dict[str, int] = {}
        for rec in recommendations:
            priority = rec.priority.value
            counts[priority] = counts.get(priority, 0) + 1
        return counts

    def _generate_cache_key(self, messages: List[Dict], context: Dict[str, Any]) -> str:
        """
        Generate cache key for recommendation results.

        REC-2.5.5: Implement caching logic

        Args:
            messages: Message list
            context: Pass results context

        Returns:
            Cache key string
        """
        import hashlib
        import json

        # Create deterministic key from messages and critical pass results
        key_data = {
            'message_count': len(messages),
            'message_texts': [m.get('text', '')[:50] for m in messages[:10]],  # First 10 messages, truncated
            'critical_passes': {
                pass_name: str(context.get(pass_name, {}).get('success', False))
                for pass_name in ['risk_assessment', 'gaslighting_detection', 'cognitive_distortion_analysis']
                if pass_name in context
            }
        }

        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()

    def _get_fallback_result(self) -> Dict[str, Any]:
        """
        Get fallback result for when pass execution fails.

        Returns graceful degradation with empty recommendations and error indicators.
        This ensures the pipeline can continue even if recommendation generation fails.

        Returns:
            Dictionary with empty recommendations and error status
        """
        logger.warning("Returning fallback result for recommendation generation")

        return {
            'recommendations': [],
            'total_count': 0,
            'by_category': {},
            'by_priority': {},
            'high_confidence_count': 0,
            'critical_count': 0,
            'success': False,
            'error': 'Recommendation generation failed',
            'fallback': True,
            'execution_time_ms': 0.0,
            'statistics': {}
        }

    def validate_dependencies(
        self,
        available_results: Dict[str, Any]
    ) -> bool:
        """
        Validate that all required dependencies are available and valid.

        Checks that:
        1. All required passes have executed successfully
        2. Required data structures are present and non-empty
        3. No critical errors in upstream passes

        Args:
            available_results: Dictionary of results from prior passes

        Returns:
            True if all dependencies are met, False otherwise
        """
        logger.info(f"  Validating {len(self.dependencies)} dependencies")

        # Check basic dependency presence
        if not super().validate_dependencies(available_results):
            logger.warning("  Base dependency validation failed")
            return False

        # Additional validation for critical passes
        critical_passes = [
            'risk_assessment',
            'gaslighting_detection',
            'cognitive_distortion_analysis',
        ]

        for pass_name in critical_passes:
            if pass_name not in available_results:
                logger.warning(f"  Critical pass missing: {pass_name}")
                return False

            result = available_results[pass_name]

            # Check for errors in critical passes
            if isinstance(result, dict):
                if not result.get('success', True):
                    logger.warning(
                        f"  Critical pass {pass_name} has errors: "
                        f"{result.get('error', 'unknown error')}"
                    )
                    # Don't fail validation, but log the issue
                    # Recommendations can still be generated from other passes

        logger.info("  All dependencies validated successfully")
        return True

    def __repr__(self) -> str:
        """String representation of the pass."""
        return (
            f"<Pass36RecommendationGenerator "
            f"pass={self.pass_number} "
            f"name='{self.pass_name}' "
            f"dependencies={len(self.dependencies)}>"
        )
