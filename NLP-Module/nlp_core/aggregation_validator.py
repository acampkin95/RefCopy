#!/usr/bin/env python3
"""
Aggregation Validation Framework

Validates aggregated long-range analytics against full rescan results
to measure error and determine clinical significance of deviations.

Used for:
- Quality assurance of aggregation algorithms
- Determining when automatic rescan is required
- Estimating drift in aggregated values
- Maintaining clinical validity

Author: NLP-LONG (Long-Range Clinical Analytics Specialist)
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Callable
from enum import Enum
import statistics
import asyncio

from nlp.long_range_aggregator import (
    QuarterlyAggregate,
    SemiannualAggregate,
    AnnualAggregate,
    MasterAnalysis,
    ClinicalValidityLevel,
    RescanPriority
)

logger = logging.getLogger(__name__)


class DeviationType(Enum):
    """Types of deviation between aggregate and rescan."""
    WITHIN_TOLERANCE = "within_tolerance"
    EXCEEDED_THRESHOLD = "exceeded_threshold"
    CLINICALLY_SIGNIFICANT = "clinically_significant"
    DIRECTION_MISMATCH = "direction_mismatch"
    MISSING_DATA = "missing_data"


@dataclass
class MetricDeviation:
    """Deviation details for a single metric."""
    metric_name: str
    aggregated_value: Optional[float]
    rescan_value: Optional[float]
    absolute_error: float
    relative_error: float
    threshold: float
    deviation_type: DeviationType
    clinical_significance: Optional[str] = None


@dataclass
class ValidationResult:
    """Complete validation result comparing aggregate to rescan."""
    conversation_id: str
    period: str
    validation_timestamp: datetime

    # Overall metrics
    overall_error: float  # Weighted average error
    metrics_within_tolerance: int
    metrics_exceeded_threshold: int
    clinically_significant_deviations: int

    # Detailed deviations
    metric_deviations: List[MetricDeviation]

    # Flags and recommendations
    flags: List[str]
    requires_rescan: bool
    rescan_priority: RescanPriority
    rescan_reasons: List[str]

    # Confidence adjustment
    confidence_adjustment: float  # How much to adjust aggregate confidence

    @property
    def is_valid(self) -> bool:
        """Whether the aggregate is considered valid."""
        return not self.requires_rescan and self.overall_error < 0.15


@dataclass
class DriftEstimate:
    """Estimated drift from last rescan."""
    conversation_id: str
    days_since_rescan: int
    incremental_updates: int

    # Component drifts
    time_drift: float
    volume_drift: float
    volatility_drift: float
    pattern_drift: float

    # Total estimate
    total_drift_estimate: float
    confidence_interval: Tuple[float, float]

    # Recommendations
    rescan_recommended: bool
    urgency: RescanPriority


@dataclass
class RescanDecision:
    """Final decision about whether to rescan."""
    conversation_id: str
    rescan_needed: bool
    priority: RescanPriority
    reasons: List[str]
    estimated_duration_minutes: float
    benefits: List[str]
    next_check_date: datetime


class AggregationValidator:
    """
    Validates aggregated results against full rescan to measure error.

    Implements:
    - Error threshold checking by metric type
    - Clinical significance assessment
    - Direction/trend mismatch detection
    - Drift estimation algorithms
    """

    # Acceptable error thresholds by metric category
    ERROR_THRESHOLDS = {
        # Core metrics - tight tolerance (critical for clinical decisions)
        "risk_score_mean": 0.05,
        "risk_score_max": 0.03,
        "risk_score_min": 0.05,

        # Sentiment metrics - moderate tolerance
        "sentiment_mean": 0.08,
        "sentiment_variance": 0.15,

        # Pattern counts - count-based tolerance
        "manipulation_count": 0.10,
        "grooming_count": 0.10,
        "gaslighting_count": 0.10,
        "trauma_count": 0.10,
        "crisis_count": 0.05,  # Tighter for crisis

        # Clinical scores - moderate tolerance
        "dsm5_criterion_b": 0.07,
        "dsm5_criterion_c": 0.07,
        "dsm5_criterion_d": 0.07,
        "dsm5_criterion_e": 0.07,

        "icd11_core": 0.08,
        "icd11_dso": 0.10,

        # Attachment - looser tolerance (naturally variable)
        "attachment_anxiety": 0.10,
        "attachment_avoidance": 0.10,

        # Relationship metrics
        "four_horsemen": 0.10,
        "repair_success_rate": 0.12,
        "positive_negative_ratio": 0.15,

        # Trajectory metrics - direction must match
        "risk_trajectory": 0.15,
        "sentiment_trajectory": 0.15,
        "escalation_trajectory": "DIRECTION_MATCH"
    }

    # Clinical significance thresholds (absolute changes that matter clinically)
    CLINICAL_SIGNIFICANCE = {
        "risk_score_mean": 0.10,      # 10% risk change is significant
        "risk_score_max": 0.15,       # 15% max risk change
        "sentiment_mean": 0.15,       # 15% sentiment shift
        "manipulation_count": 5,      # 5+ incidents
        "grooming_count": 3,          # 3+ grooming indicators
        "crisis_count": 1,            # ANY crisis event
        "dsm5_criterion_b": 0.10,     # DSM criteria changes
        "dsm5_criterion_c": 0.10,
        "dsm5_criterion_d": 0.10,
        "dsm5_criterion_e": 0.10,
        "attachment_anxiety": 0.15,   # Attachment dimension shift
        "attachment_avoidance": 0.15,
        "four_horsemen": 0.12,        # Gottman metric shift
    }

    # Metric weights for overall error calculation
    METRIC_WEIGHTS = {
        "risk_score_mean": 1.5,
        "risk_score_max": 2.0,  # Critical metric
        "sentiment_mean": 1.0,
        "manipulation_count": 1.2,
        "crisis_count": 2.5,    # Very important
        "dsm5_criterion_b": 1.3,
        "dsm5_criterion_c": 1.3,
        "dsm5_criterion_d": 1.3,
        "dsm5_criterion_e": 1.3,
        "attachment_anxiety": 1.0,
        "four_horsemen": 1.1
    }

    # Rescan trigger conditions
    RESCAN_TRIGGERS = {
        "max_days_since_rescan": 180,    # 6 months
        "new_messages_threshold": 500,    # 500 new messages
        "new_sessions_threshold": 50,     # 50 new sessions
        "validation_error_threshold": 0.12,
        "confidence_drop_threshold": 0.15,
        "clinical_triggers": [
            "crisis_event_detected",
            "dsm5_criteria_change",
            "attachment_style_change",
            "high_risk_escalation",
            "trauma_severity_increase"
        ]
    }

    def __init__(
        self,
        nlp_pipeline: Optional[Any] = None,
        storage_backend: Optional[Any] = None
    ):
        """Initialize validator.

        Args:
            nlp_pipeline: NLP pipeline for performing rescans
            storage_backend: Database connection for data access
        """
        self.pipeline = nlp_pipeline
        self.storage = storage_backend
        logger.info("AggregationValidator initialized")

    async def validate_quarterly_aggregate(
        self,
        aggregate: QuarterlyAggregate,
        perform_rescan: bool = True
    ) -> ValidationResult:
        """
        Validate quarterly aggregate against full rescan.

        Args:
            aggregate: The quarterly aggregate to validate
            perform_rescan: Whether to perform actual rescan (expensive)

        Returns:
            ValidationResult with detailed deviation analysis
        """
        logger.info(f"Validating quarterly aggregate: {aggregate.year_quarter}")

        if perform_rescan and self.pipeline and self.storage:
            # Perform full rescan of the period
            rescan_result = await self._perform_period_rescan(
                aggregate.conversation_id,
                aggregate.quarter_start,
                aggregate.quarter_end,
                aggregate.speaker_id
            )
        else:
            # Use stored comparison data if available
            rescan_result = await self._get_stored_rescan(
                aggregate.conversation_id,
                aggregate.year_quarter
            )

        if rescan_result is None:
            logger.warning("No rescan data available for validation")
            return ValidationResult(
                conversation_id=aggregate.conversation_id,
                period=aggregate.year_quarter,
                validation_timestamp=datetime.now(),
                overall_error=0.0,
                metrics_within_tolerance=0,
                metrics_exceeded_threshold=0,
                clinically_significant_deviations=0,
                metric_deviations=[],
                flags=["no_rescan_data_available"],
                requires_rescan=True,
                rescan_priority=RescanPriority.STANDARD,
                rescan_reasons=["validation_data_unavailable"],
                confidence_adjustment=0.0
            )

        # Compare metrics
        deviations = []

        # Core metrics
        deviations.append(self._compare_metric(
            "risk_score_mean",
            aggregate.risk_score_mean,
            rescan_result.get("risk_score_mean")
        ))
        deviations.append(self._compare_metric(
            "risk_score_max",
            aggregate.risk_score_max,
            rescan_result.get("risk_score_max")
        ))
        deviations.append(self._compare_metric(
            "sentiment_mean",
            aggregate.sentiment_mean,
            rescan_result.get("sentiment_mean")
        ))

        # Pattern counts
        deviations.append(self._compare_metric(
            "manipulation_count",
            aggregate.patterns.manipulation_count,
            rescan_result.get("manipulation_count")
        ))
        deviations.append(self._compare_metric(
            "crisis_count",
            aggregate.patterns.crisis_events_count,
            rescan_result.get("crisis_count")
        ))

        # Clinical metrics
        deviations.append(self._compare_metric(
            "dsm5_criterion_b",
            aggregate.clinical_metrics.dsm5_criterion_b_score,
            rescan_result.get("dsm5_criterion_b")
        ))
        deviations.append(self._compare_metric(
            "attachment_anxiety",
            aggregate.clinical_metrics.attachment_anxiety_mean,
            rescan_result.get("attachment_anxiety")
        ))

        # Filter out None deviations
        deviations = [d for d in deviations if d is not None]

        # Calculate overall metrics
        within_tolerance = sum(
            1 for d in deviations
            if d.deviation_type == DeviationType.WITHIN_TOLERANCE
        )
        exceeded = sum(
            1 for d in deviations
            if d.deviation_type == DeviationType.EXCEEDED_THRESHOLD
        )
        clinically_significant = sum(
            1 for d in deviations
            if d.deviation_type == DeviationType.CLINICALLY_SIGNIFICANT
        )

        # Calculate weighted overall error
        overall_error = self._calculate_weighted_error(deviations)

        # Generate flags
        flags = self._generate_validation_flags(deviations, overall_error)

        # Determine rescan requirement
        requires_rescan, priority, reasons = self._determine_rescan_requirement(
            deviations,
            overall_error,
            clinically_significant
        )

        # Calculate confidence adjustment
        confidence_adjustment = self._calculate_confidence_adjustment(
            deviations,
            overall_error
        )

        return ValidationResult(
            conversation_id=aggregate.conversation_id,
            period=aggregate.year_quarter,
            validation_timestamp=datetime.now(),
            overall_error=overall_error,
            metrics_within_tolerance=within_tolerance,
            metrics_exceeded_threshold=exceeded,
            clinically_significant_deviations=clinically_significant,
            metric_deviations=deviations,
            flags=flags,
            requires_rescan=requires_rescan,
            rescan_priority=priority,
            rescan_reasons=reasons,
            confidence_adjustment=confidence_adjustment
        )

    def _compare_metric(
        self,
        metric_name: str,
        aggregated_value: Optional[float],
        rescan_value: Optional[float]
    ) -> Optional[MetricDeviation]:
        """Compare a single metric between aggregate and rescan."""
        if aggregated_value is None and rescan_value is None:
            return None

        if aggregated_value is None or rescan_value is None:
            return MetricDeviation(
                metric_name=metric_name,
                aggregated_value=aggregated_value,
                rescan_value=rescan_value,
                absolute_error=0.0,
                relative_error=0.0,
                threshold=self.ERROR_THRESHOLDS.get(metric_name, 0.10),
                deviation_type=DeviationType.MISSING_DATA
            )

        threshold = self.ERROR_THRESHOLDS.get(metric_name, 0.10)

        # Handle direction-match metrics
        if threshold == "DIRECTION_MATCH":
            agg_direction = "positive" if aggregated_value > 0 else "negative" if aggregated_value < 0 else "neutral"
            scan_direction = "positive" if rescan_value > 0 else "negative" if rescan_value < 0 else "neutral"

            if agg_direction != scan_direction:
                return MetricDeviation(
                    metric_name=metric_name,
                    aggregated_value=aggregated_value,
                    rescan_value=rescan_value,
                    absolute_error=abs(aggregated_value - rescan_value),
                    relative_error=1.0,
                    threshold=0.0,
                    deviation_type=DeviationType.DIRECTION_MISMATCH,
                    clinical_significance="Trajectory direction mismatch"
                )
            else:
                return MetricDeviation(
                    metric_name=metric_name,
                    aggregated_value=aggregated_value,
                    rescan_value=rescan_value,
                    absolute_error=abs(aggregated_value - rescan_value),
                    relative_error=0.0,
                    threshold=0.0,
                    deviation_type=DeviationType.WITHIN_TOLERANCE
                )

        # Calculate errors
        absolute_error = abs(aggregated_value - rescan_value)
        relative_error = absolute_error / max(abs(rescan_value), 0.001)

        # Determine deviation type
        clinical_threshold = self.CLINICAL_SIGNIFICANCE.get(metric_name)
        is_clinically_significant = (
            clinical_threshold is not None and
            absolute_error > clinical_threshold
        )

        if is_clinically_significant:
            deviation_type = DeviationType.CLINICALLY_SIGNIFICANT
            clinical_significance = f"Deviation of {absolute_error:.3f} exceeds clinical threshold of {clinical_threshold}"
        elif relative_error > threshold:
            deviation_type = DeviationType.EXCEEDED_THRESHOLD
            clinical_significance = None
        else:
            deviation_type = DeviationType.WITHIN_TOLERANCE
            clinical_significance = None

        return MetricDeviation(
            metric_name=metric_name,
            aggregated_value=aggregated_value,
            rescan_value=rescan_value,
            absolute_error=absolute_error,
            relative_error=relative_error,
            threshold=threshold,
            deviation_type=deviation_type,
            clinical_significance=clinical_significance
        )

    def _calculate_weighted_error(
        self,
        deviations: List[MetricDeviation]
    ) -> float:
        """Calculate weighted average error across all metrics."""
        if not deviations:
            return 0.0

        total_weight = 0.0
        weighted_error = 0.0

        for dev in deviations:
            if dev.deviation_type == DeviationType.MISSING_DATA:
                continue

            weight = self.METRIC_WEIGHTS.get(dev.metric_name, 1.0)

            if dev.deviation_type == DeviationType.DIRECTION_MISMATCH:
                # Direction mismatch is a serious error
                weighted_error += weight * 0.5
            else:
                weighted_error += weight * dev.relative_error

            total_weight += weight

        return weighted_error / total_weight if total_weight > 0 else 0.0

    def _generate_validation_flags(
        self,
        deviations: List[MetricDeviation],
        overall_error: float
    ) -> List[str]:
        """Generate validation flags based on deviations."""
        flags = []

        # Overall error flag
        if overall_error > 0.20:
            flags.append("HIGH_OVERALL_ERROR")
        elif overall_error > 0.12:
            flags.append("ELEVATED_OVERALL_ERROR")

        # Clinical significance flags
        clinical_devs = [
            d for d in deviations
            if d.deviation_type == DeviationType.CLINICALLY_SIGNIFICANT
        ]
        if clinical_devs:
            for dev in clinical_devs:
                flags.append(f"CLINICAL_DEVIATION:{dev.metric_name}")

        # Direction mismatch flags
        direction_mismatches = [
            d for d in deviations
            if d.deviation_type == DeviationType.DIRECTION_MISMATCH
        ]
        if direction_mismatches:
            flags.append("TRAJECTORY_MISMATCH")

        # Crisis-specific check
        crisis_dev = next(
            (d for d in deviations if d.metric_name == "crisis_count"),
            None
        )
        if crisis_dev and crisis_dev.absolute_error >= 1:
            flags.append("CRISIS_COUNT_MISMATCH")

        # Risk score check
        risk_dev = next(
            (d for d in deviations if d.metric_name == "risk_score_max"),
            None
        )
        if risk_dev and risk_dev.relative_error > 0.10:
            flags.append("RISK_SCORE_ACCURACY_CONCERN")

        return flags

    def _determine_rescan_requirement(
        self,
        deviations: List[MetricDeviation],
        overall_error: float,
        clinically_significant_count: int
    ) -> Tuple[bool, RescanPriority, List[str]]:
        """Determine if rescan is required and at what priority."""
        reasons = []
        priority = RescanPriority.NOT_NEEDED

        # Check for clinical triggers
        crisis_dev = next(
            (d for d in deviations
             if d.metric_name == "crisis_count" and d.absolute_error >= 1),
            None
        )
        if crisis_dev:
            reasons.append("Crisis count deviation detected")
            priority = RescanPriority.URGENT

        # Check for clinical significance
        if clinically_significant_count >= 2:
            reasons.append(f"{clinically_significant_count} clinically significant deviations")
            if priority != RescanPriority.URGENT:
                priority = RescanPriority.HIGH

        # Check overall error
        if overall_error > self.RESCAN_TRIGGERS["validation_error_threshold"]:
            reasons.append(f"Overall error {overall_error:.1%} exceeds threshold")
            if priority == RescanPriority.NOT_NEEDED:
                priority = RescanPriority.STANDARD

        # Direction mismatches
        direction_mismatches = sum(
            1 for d in deviations
            if d.deviation_type == DeviationType.DIRECTION_MISMATCH
        )
        if direction_mismatches > 0:
            reasons.append(f"{direction_mismatches} trajectory direction mismatch(es)")
            if priority == RescanPriority.NOT_NEEDED:
                priority = RescanPriority.STANDARD

        requires_rescan = priority != RescanPriority.NOT_NEEDED

        return requires_rescan, priority, reasons

    def _calculate_confidence_adjustment(
        self,
        deviations: List[MetricDeviation],
        overall_error: float
    ) -> float:
        """Calculate confidence adjustment based on validation results."""
        # Start with no adjustment
        adjustment = 0.0

        # Penalize based on overall error
        adjustment -= overall_error * 0.5

        # Additional penalty for clinical deviations
        clinical_count = sum(
            1 for d in deviations
            if d.deviation_type == DeviationType.CLINICALLY_SIGNIFICANT
        )
        adjustment -= clinical_count * 0.05

        # Additional penalty for direction mismatches
        direction_count = sum(
            1 for d in deviations
            if d.deviation_type == DeviationType.DIRECTION_MISMATCH
        )
        adjustment -= direction_count * 0.08

        return max(adjustment, -0.40)  # Cap at -40% adjustment

    async def _perform_period_rescan(
        self,
        conversation_id: str,
        start_date: datetime,
        end_date: datetime,
        speaker_id: Optional[str]
    ) -> Dict[str, Any]:
        """Perform full NLP rescan for a period."""
        # This would call the actual NLP pipeline
        # Placeholder implementation
        logger.info(f"Performing rescan for {conversation_id} from {start_date} to {end_date}")

        # In production, this would:
        # 1. Fetch all messages in the period
        # 2. Run full NLP pipeline
        # 3. Aggregate results
        # 4. Return comparison metrics

        return {}

    async def _get_stored_rescan(
        self,
        conversation_id: str,
        period: str
    ) -> Optional[Dict[str, Any]]:
        """Get previously stored rescan results for comparison."""
        # In production, fetch from database
        return None


class DriftEstimator:
    """
    Estimates how much aggregated values may have drifted from true values
    based on data characteristics and time since rescan.
    """

    # Drift rate constants (per month)
    DRIFT_RATES = {
        "time_drift_per_month": 0.005,      # 0.5% per month
        "volume_drift_per_100_messages": 0.02,  # 2% per 100 new messages
        "volatility_multiplier": 0.10,       # Volatility * 10%
        "pattern_difference_weight": 0.50    # Pattern diff * 50%
    }

    def estimate_drift(
        self,
        master: MasterAnalysis,
        recent_data: Optional[Dict[str, Any]] = None
    ) -> DriftEstimate:
        """
        Estimate potential drift in aggregated values.

        Args:
            master: Current master analysis
            recent_data: Optional recent data characteristics

        Returns:
            DriftEstimate with component breakdowns
        """
        # Time-based drift
        days_since = (datetime.now() - master.last_full_rescan).days
        months_since = days_since / 30
        time_drift = min(
            months_since * self.DRIFT_RATES["time_drift_per_month"],
            0.15  # Cap at 15%
        )

        # Volume-based drift
        updates = master.incremental_updates_since_rescan
        volume_drift = min(
            (updates / 100) * self.DRIFT_RATES["volume_drift_per_100_messages"],
            0.10  # Cap at 10%
        )

        # Volatility-based drift
        volatility_drift = (
            master.risk_volatility_score *
            self.DRIFT_RATES["volatility_multiplier"]
        )

        # Pattern difference drift (if recent data available)
        pattern_drift = 0.0
        if recent_data:
            recent_risk = recent_data.get("risk_score_mean", master.lifetime_risk_mean)
            pattern_difference = abs(recent_risk - master.lifetime_risk_mean)
            pattern_drift = min(
                pattern_difference * self.DRIFT_RATES["pattern_difference_weight"],
                0.15  # Cap at 15%
            )

        # Total drift estimate
        total_drift = time_drift + volume_drift + volatility_drift + pattern_drift

        # Clamp total
        total_drift = min(total_drift, 0.30)  # Cap at 30%

        # Confidence interval (rough estimate)
        margin = total_drift * 0.3  # 30% margin
        confidence_interval = (
            max(0, total_drift - margin),
            min(1, total_drift + margin)
        )

        # Determine if rescan recommended
        if total_drift > 0.20:
            urgency = RescanPriority.HIGH
            rescan_recommended = True
        elif total_drift > 0.12:
            urgency = RescanPriority.STANDARD
            rescan_recommended = True
        elif days_since > 180:
            urgency = RescanPriority.ROUTINE
            rescan_recommended = True
        else:
            urgency = RescanPriority.NOT_NEEDED
            rescan_recommended = False

        return DriftEstimate(
            conversation_id=master.conversation_id,
            days_since_rescan=days_since,
            incremental_updates=updates,
            time_drift=time_drift,
            volume_drift=volume_drift,
            volatility_drift=volatility_drift,
            pattern_drift=pattern_drift,
            total_drift_estimate=total_drift,
            confidence_interval=confidence_interval,
            rescan_recommended=rescan_recommended,
            urgency=urgency
        )


class RescanTriggerManager:
    """
    Manages rescan scheduling and prioritization.
    """

    # Priority order for queue processing
    PRIORITY_ORDER = {
        RescanPriority.URGENT: 0,
        RescanPriority.HIGH: 1,
        RescanPriority.STANDARD: 2,
        RescanPriority.ROUTINE: 3,
        RescanPriority.NOT_NEEDED: 4
    }

    def __init__(
        self,
        validator: AggregationValidator,
        drift_estimator: DriftEstimator,
        storage: Optional[Any] = None
    ):
        """Initialize rescan trigger manager."""
        self.validator = validator
        self.drift_estimator = drift_estimator
        self.storage = storage
        logger.info("RescanTriggerManager initialized")

    async def check_rescan_needed(
        self,
        master: MasterAnalysis,
        recent_events: Optional[List[Dict[str, Any]]] = None
    ) -> RescanDecision:
        """
        Determine if conversation needs rescan.

        Args:
            master: Current master analysis
            recent_events: Optional list of recent clinical events

        Returns:
            RescanDecision with full recommendation
        """
        reasons = []
        benefits = []
        priority = RescanPriority.NOT_NEEDED

        # Time-based check
        days_since = (datetime.now() - master.last_full_rescan).days
        max_days = self.validator.RESCAN_TRIGGERS["max_days_since_rescan"]

        if days_since > max_days:
            reasons.append(f"Time since rescan: {days_since} days (max: {max_days})")
            priority = RescanPriority.STANDARD
            benefits.append("Update all metrics with recent data")

        # Volume-based check
        msg_threshold = self.validator.RESCAN_TRIGGERS["new_messages_threshold"]
        if master.incremental_updates_since_rescan > msg_threshold:
            reasons.append(
                f"New messages: {master.incremental_updates_since_rescan} (threshold: {msg_threshold})"
            )
            if priority == RescanPriority.NOT_NEEDED:
                priority = RescanPriority.STANDARD
            benefits.append("Incorporate new conversation data")

        # Drift-based check
        drift = self.drift_estimator.estimate_drift(master)
        if drift.total_drift_estimate > 0.12:
            reasons.append(f"Estimated drift: {drift.total_drift_estimate:.1%}")
            if drift.urgency.value < priority.value:
                priority = drift.urgency
            benefits.append("Restore accuracy of trend detection")

        # Clinical event triggers
        if recent_events:
            clinical_triggers = self.validator.RESCAN_TRIGGERS["clinical_triggers"]
            for event in recent_events:
                if event.get("type") in clinical_triggers:
                    reasons.append(f"Clinical trigger: {event.get('type')}")
                    priority = RescanPriority.URGENT
                    benefits.append("Detect patterns related to clinical event")
                    break

        # Estimate duration
        estimated_duration = self._estimate_duration(master)

        # Calculate next check date
        if priority == RescanPriority.NOT_NEEDED:
            next_check = datetime.now() + timedelta(days=30)
        else:
            next_check = datetime.now() + timedelta(days=7)

        return RescanDecision(
            conversation_id=master.conversation_id,
            rescan_needed=priority != RescanPriority.NOT_NEEDED,
            priority=priority,
            reasons=reasons,
            estimated_duration_minutes=estimated_duration,
            benefits=benefits,
            next_check_date=next_check
        )

    def _estimate_duration(self, master: MasterAnalysis) -> float:
        """Estimate rescan duration in minutes."""
        # Rough estimate based on message count
        base_minutes = 0.5
        messages = master.total_messages_analyzed + master.incremental_updates_since_rescan

        # ~10 seconds per 100 messages
        duration = base_minutes + (messages / 100) * (10 / 60)

        return min(duration, 30.0)  # Cap at 30 minutes


def create_validation_framework(
    nlp_pipeline: Optional[Any] = None,
    storage_backend: Optional[Any] = None
) -> Tuple[AggregationValidator, DriftEstimator, RescanTriggerManager]:
    """
    Factory function to create complete validation framework.

    Returns:
        Tuple of (validator, drift_estimator, trigger_manager)
    """
    validator = AggregationValidator(nlp_pipeline, storage_backend)
    drift_estimator = DriftEstimator()
    trigger_manager = RescanTriggerManager(validator, drift_estimator, storage_backend)

    return validator, drift_estimator, trigger_manager
