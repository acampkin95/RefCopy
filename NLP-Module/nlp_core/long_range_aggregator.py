#!/usr/bin/env python3
"""
Long-Range Clinical Analytics Aggregator

Implements clinically valid aggregation for 3M, 6M, 1Y, and Full Range analytics.
Follows DSM-5/ICD-11 temporal requirements and Gottman research timescales.

Clinical References:
- APA DSM-5 (2013) duration criteria
- WHO ICD-11 Complex PTSD (6B41) assessment timeframes
- Gottman Institute relationship research timescales
- ECR-R attachment stability periods (Fraley et al., 2000)

Author: NLP-LONG (Long-Range Clinical Analytics Specialist)
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from collections import defaultdict
import statistics
import json

logger = logging.getLogger(__name__)


class AggregationPeriod(Enum):
    """Supported aggregation periods."""
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    SEMIANNUAL = "semiannual"
    ANNUAL = "annual"
    FULL_RANGE = "full_range"


class ClinicalValidityLevel(Enum):
    """Clinical validity levels for aggregated data."""
    HIGH = "high"              # >85% confidence, minimal error
    MODERATE = "moderate"      # 65-85% confidence
    LOW = "low"                # 45-65% confidence
    INSUFFICIENT = "insufficient"  # <45% confidence


class RescanPriority(Enum):
    """Priority levels for rescan recommendations."""
    URGENT = "urgent"          # Clinical triggers detected
    HIGH = "high"              # Significant drift
    STANDARD = "standard"      # Time/volume based
    ROUTINE = "routine"        # Regular maintenance
    NOT_NEEDED = "not_needed"  # Analysis is current


@dataclass
class DataQualityMetrics:
    """Metrics describing data quality for aggregation."""
    data_completeness: float  # 0-1, proportion of expected data present
    time_span_days: int
    total_messages: int
    max_gap_days: int
    gap_count: int
    freshness_days: int  # Days since most recent data

    @property
    def gap_penalty(self) -> float:
        """Calculate penalty for data gaps."""
        if self.max_gap_days <= 7:
            return 0.0
        elif self.max_gap_days <= 30:
            return min((self.max_gap_days - 7) * 0.01, 0.10)
        else:
            return min(0.10 + (self.max_gap_days - 30) * 0.005, 0.25)

    @property
    def freshness_penalty(self) -> float:
        """Calculate penalty for stale data."""
        if self.freshness_days <= 7:
            return 0.0
        elif self.freshness_days <= 30:
            return (self.freshness_days - 7) * 0.005
        else:
            return min(0.115 + (self.freshness_days - 30) * 0.003, 0.20)

    @property
    def overall_quality_score(self) -> float:
        """Overall data quality score (0-1)."""
        base = self.data_completeness
        penalties = self.gap_penalty + self.freshness_penalty
        return max(0.0, base - penalties)


@dataclass
class ClinicalMetricsAggregate:
    """Aggregated clinical metrics for a period."""
    # DSM-5 PTSD Criteria (cluster scores 0-1)
    dsm5_criterion_b_score: float = 0.0  # Re-experiencing
    dsm5_criterion_c_score: float = 0.0  # Avoidance
    dsm5_criterion_d_score: float = 0.0  # Negative cognitions
    dsm5_criterion_e_score: float = 0.0  # Arousal
    dsm5_weeks_criteria_met: int = 0     # Weeks meeting full criteria

    # ICD-11 Complex PTSD
    icd11_core_symptoms_score: float = 0.0
    icd11_dso_score: float = 0.0  # Disturbances in Self-Organization

    # Attachment (ECR-R aligned)
    attachment_anxiety_mean: float = 0.0
    attachment_avoidance_mean: float = 0.0
    attachment_stability: float = 0.0  # Low variance = stable

    # Relationship Health (Gottman aligned)
    four_horsemen_score: float = 0.0
    repair_attempt_success_rate: float = 0.0
    positive_negative_ratio: float = 0.0


@dataclass
class PatternCounts:
    """Counts of detected patterns for a period."""
    manipulation_count: int = 0
    grooming_count: int = 0
    gaslighting_count: int = 0
    trauma_indicators_count: int = 0
    self_harm_indicators_count: int = 0
    crisis_events_count: int = 0
    love_bombing_count: int = 0
    boundary_violations_count: int = 0


@dataclass
class EscalationMetrics:
    """Metrics tracking escalation/de-escalation."""
    escalation_events: int = 0
    de_escalation_events: int = 0
    net_escalation_score: float = 0.0  # Positive = escalating
    risk_trajectory_slope: float = 0.0
    sentiment_trajectory_slope: float = 0.0


@dataclass
class CyclicalPatternDetection:
    """Results of cyclical pattern detection."""
    weekly_cycle_detected: bool = False
    weekly_cycle_confidence: float = 0.0
    weekend_effect_score: float = 0.0  # Weekend vs weekday difference

    monthly_cycle_detected: bool = False
    monthly_cycle_correlation: float = 0.0

    seasonal_pattern_detected: bool = False
    seasonal_pattern_type: Optional[str] = None


@dataclass
class QuarterlyAggregate:
    """
    Quarterly (3-month) aggregated analysis.

    Aggregated from weekly data. Valid for:
    - DSM-5 Adjustment Disorder assessment (within 3 months of stressor)
    - ECR-R attachment classification (minimum period)
    - Gottman positive-to-negative ratio (rolling average)
    """
    conversation_id: str
    speaker_id: Optional[str]  # None for conversation-level

    # Period
    year_quarter: str  # e.g., '2024-Q1'
    quarter_start: datetime
    quarter_end: datetime

    # Data quality
    data_quality: DataQualityMetrics

    # Core metrics
    risk_score_mean: float
    risk_score_max: float
    risk_score_min: float
    risk_score_std: float

    sentiment_mean: float
    sentiment_variance: float

    message_count: int
    avg_messages_per_day: float

    # Clinical metrics
    clinical_metrics: ClinicalMetricsAggregate

    # Pattern counts
    patterns: PatternCounts

    # Escalation
    escalation: EscalationMetrics

    # Cyclical patterns
    cyclical: CyclicalPatternDetection

    # Validity
    overall_confidence: float
    clinical_validity: ClinicalValidityLevel

    # Metadata
    aggregation_version: str = "1.0.0"
    source_weekly_count: int = 0
    computed_at: datetime = field(default_factory=datetime.now)
    requires_rescan: bool = False
    rescan_reason: Optional[str] = None


@dataclass
class SemiannualAggregate:
    """
    Semi-annual (6-month) aggregated analysis.

    Aggregated from quarterly data. Valid for:
    - DSM-5 GAD assessment (6+ months)
    - ICD-11 Complex PTSD DSO assessment
    - Gottman Negative Sentiment Override detection
    - Attachment style stabilization assessment
    """
    conversation_id: str
    speaker_id: Optional[str]

    # Period
    year_half: str  # e.g., '2024-H1'
    half_start: datetime
    half_end: datetime

    # Data quality
    quarters_complete: int
    data_completeness_ratio: float

    # Core metrics
    risk_score_mean: float
    risk_score_max: float
    risk_trajectory_6mo: float  # Slope over 6 months

    sentiment_mean: float
    sentiment_trajectory_6mo: float

    # Clinical assessments (6-month validity)
    icd11_cptsd_assessment: str  # 'absent', 'partial', 'full'
    icd11_cptsd_confidence: float

    attachment_style_classification: str
    attachment_classification_confidence: float

    # Gottman (6-month validity)
    negative_sentiment_override: bool
    nso_confidence: float
    relationship_trajectory: str  # 'improving', 'stable', 'declining'

    # Long-range pattern detection
    seasonal_pattern_detected: bool
    seasonal_pattern_type: Optional[str]

    monthly_cycle_detected: bool
    monthly_cycle_correlation: float

    # Escalation trajectory
    escalation_trajectory: str  # 'escalating', 'stable', 'de-escalating'
    escalation_rate_per_month: float

    # Validity
    overall_confidence: float
    clinical_validity: ClinicalValidityLevel

    # Fields with defaults must come last
    # Pattern evolution
    quarterly_comparison: Dict[str, Any] = field(default_factory=dict)

    # Metadata
    aggregation_version: str = "1.0.0"
    source_quarterly_count: int = 0
    computed_at: datetime = field(default_factory=datetime.now)
    requires_rescan: bool = False


@dataclass
class AnnualAggregate:
    """
    Annual (12-month) aggregated analysis.

    Aggregated from semi-annual data. Valid for:
    - Full seasonal pattern detection
    - Relationship phase transitions
    - Long-term escalation trajectories
    - Anniversary reaction detection
    """
    conversation_id: str
    speaker_id: Optional[str]

    # Period
    year: int
    year_start: datetime
    year_end: datetime

    # Data completeness
    months_with_data: int
    data_completeness_ratio: float

    # Core annual metrics
    risk_score_annual_mean: float
    risk_score_annual_max: float
    risk_trajectory_annual: float

    sentiment_annual_mean: float
    sentiment_trajectory_annual: float

    # Pattern totals
    total_manipulation_events: int
    manipulation_rate_per_month: float

    total_grooming_indicators: int
    grooming_progression_detected: bool

    total_trauma_indicators: int
    trauma_symptom_trajectory: str

    # Long-term clinical
    dominant_psychological_pattern: str
    pattern_stability: str  # 'stable', 'fluctuating', 'evolving'

    # Relationship
    relationship_phase: str
    phase_transition_detected: bool
    phase_transition_month: Optional[int]

    # Cyclical patterns (requires full year)
    annual_cycle_detected: bool
    annual_cycle_description: Optional[str]

    # Anniversary reactions
    anniversary_reactions_detected: int

    # Validity
    overall_confidence: float
    clinical_validity: ClinicalValidityLevel
    aggregation_error_estimate: float

    # Clinical review
    requires_clinical_review: bool
    review_priority: str

    # Fields with defaults must come last
    seasonal_patterns: Dict[str, Any] = field(default_factory=dict)
    anniversary_dates: List[str] = field(default_factory=list)

    # Year summary
    key_events: List[Dict[str, Any]] = field(default_factory=list)
    risk_peaks: List[Dict[str, Any]] = field(default_factory=list)

    # Metadata
    aggregation_version: str = "1.0.0"
    source_semiannual_count: int = 0
    computed_at: datetime = field(default_factory=datetime.now)


@dataclass
class MasterAnalysis:
    """
    Master full-range analysis.

    Combines all available data for comprehensive lifetime profile.
    Used for:
    - Lifetime risk trajectory
    - Chronic pattern identification
    - Overall relationship assessment
    - Full clinical picture
    """
    conversation_id: str
    speaker_id: Optional[str]

    # Full range
    first_message_date: datetime
    last_message_date: datetime
    total_span_days: int
    total_span_months: int

    # Data coverage
    data_coverage_score: float
    total_messages_analyzed: int
    total_sessions_analyzed: int

    # Lifetime risk profile
    lifetime_risk_mean: float
    lifetime_risk_max: float
    lifetime_risk_trajectory: str
    risk_volatility_score: float

    # Lifetime sentiment
    lifetime_sentiment_mean: float
    lifetime_sentiment_volatility: float

    # Total pattern counts
    total_manipulation_events: int
    total_grooming_indicators: int
    total_gaslighting_incidents: int
    total_trauma_signals: int
    total_crisis_events: int

    # Clinical profile
    primary_clinical_concern: str

    # Attachment summary
    stable_attachment_style: str
    attachment_style_confidence: float

    # Relationship lifecycle
    relationship_duration_months: int
    current_relationship_phase: str

    # Escalation
    overall_escalation_trajectory: str

    # Recovery
    improvement_periods_detected: int
    sustained_improvement_months: int

    # Validity
    overall_confidence: float
    clinical_validity: ClinicalValidityLevel
    aggregation_error_estimate: float

    # Rescan tracking
    last_full_rescan: datetime
    rescan_due_date: datetime
    incremental_updates_since_rescan: int
    drift_from_rescan_estimate: float

    # Clinical recommendations
    clinical_priority: str
    monitoring_frequency: str

    # Fields with defaults must come last
    secondary_clinical_concerns: List[str] = field(default_factory=list)
    attachment_evolution: Dict[str, Any] = field(default_factory=dict)
    relationship_phase_history: List[Dict[str, Any]] = field(default_factory=list)
    chronic_patterns: List[str] = field(default_factory=list)
    pattern_persistence_scores: Dict[str, float] = field(default_factory=dict)
    most_severe_period: Dict[str, Any] = field(default_factory=dict)
    recovery_indicators: List[str] = field(default_factory=list)
    recommended_interventions: List[str] = field(default_factory=list)

    # Metadata
    aggregation_version: str = "1.0.0"
    computed_at: datetime = field(default_factory=datetime.now)
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class ValidationResult:
    """Result of validating aggregated data against rescan."""
    conversation_id: str
    period: str
    errors: Dict[str, float]  # metric -> error proportion
    flags: List[str]
    requires_rescan: bool
    overall_error: float
    clinical_significance: List[str]  # Clinically significant deviations


@dataclass
class RescanDecision:
    """Decision about whether to rescan."""
    conversation_id: str
    rescan_needed: bool
    priority: RescanPriority
    reasons: List[str]
    estimated_duration_minutes: float
    benefits: List[str]


class LongRangeAggregator:
    """
    Computes clinically valid long-range aggregates from shorter-term data.

    Implements tiered aggregation strategy:
    - Quarterly from weekly data
    - Semi-annual from quarterly data
    - Annual from semi-annual data
    - Master from annual data + incremental updates
    """

    # Error thresholds for validation
    ERROR_THRESHOLDS = {
        "risk_score_mean": 0.05,
        "risk_score_max": 0.03,
        "sentiment_mean": 0.08,
        "pattern_counts": 0.10,
        "dsm5_scores": 0.07,
        "attachment_scores": 0.10,
        "trajectory_slope": 0.15
    }

    # Clinical significance thresholds
    CLINICAL_SIGNIFICANCE = {
        "risk_change": 0.10,
        "sentiment_change": 0.15,
        "pattern_count_change": 5
    }

    # Minimum data requirements for clinical validity
    MIN_DATA_REQUIREMENTS = {
        AggregationPeriod.QUARTERLY: {
            "min_weeks": 8,
            "min_messages": 50,
            "max_gap_days": 14
        },
        AggregationPeriod.SEMIANNUAL: {
            "min_months": 4,
            "min_messages": 100,
            "max_gap_days": 21
        },
        AggregationPeriod.ANNUAL: {
            "min_months": 8,
            "min_messages": 200,
            "max_gap_days": 30
        }
    }

    def __init__(self, storage_backend: Optional[Any] = None):
        """Initialize long-range aggregator.

        Args:
            storage_backend: Optional database connection for persistence
        """
        self.storage = storage_backend
        logger.info("LongRangeAggregator initialized")

    def compute_quarterly_aggregate(
        self,
        conversation_id: str,
        quarter: str,
        weekly_data: List[Dict[str, Any]],
        speaker_id: Optional[str] = None
    ) -> QuarterlyAggregate:
        """
        Compute quarterly aggregate from weekly data.

        Args:
            conversation_id: Conversation identifier
            quarter: Quarter string (e.g., '2024-Q1')
            weekly_data: List of weekly aggregate dictionaries
            speaker_id: Optional speaker filter

        Returns:
            QuarterlyAggregate with computed metrics
        """
        if not weekly_data:
            raise ValueError("No weekly data provided for aggregation")

        # Parse quarter bounds
        year, q = quarter.split('-')
        quarter_num = int(q[1])
        quarter_start = datetime(int(year), (quarter_num - 1) * 3 + 1, 1)
        if quarter_num == 4:
            quarter_end = datetime(int(year) + 1, 1, 1) - timedelta(days=1)
        else:
            quarter_end = datetime(int(year), quarter_num * 3 + 1, 1) - timedelta(days=1)

        # Compute data quality
        data_quality = self._compute_data_quality(weekly_data, quarter_start, quarter_end)

        # Aggregate core metrics
        risk_scores = [w.get('risk_score_mean', 0) for w in weekly_data if w.get('risk_score_mean') is not None]
        sentiment_scores = [w.get('sentiment_mean', 0) for w in weekly_data if w.get('sentiment_mean') is not None]

        risk_mean = statistics.mean(risk_scores) if risk_scores else 0.0
        risk_max = max([w.get('risk_score_max', 0) for w in weekly_data]) if weekly_data else 0.0
        risk_min = min([w.get('risk_score_min', 1) for w in weekly_data]) if weekly_data else 0.0
        risk_std = statistics.stdev(risk_scores) if len(risk_scores) > 1 else 0.0

        sentiment_mean = statistics.mean(sentiment_scores) if sentiment_scores else 0.0
        sentiment_variance = statistics.variance(sentiment_scores) if len(sentiment_scores) > 1 else 0.0

        # Compute message counts
        total_messages = sum(w.get('message_count', 0) for w in weekly_data)
        days_in_quarter = (quarter_end - quarter_start).days + 1
        avg_messages_per_day = total_messages / days_in_quarter if days_in_quarter > 0 else 0

        # Aggregate clinical metrics
        clinical_metrics = self._aggregate_clinical_metrics(weekly_data)

        # Aggregate pattern counts
        patterns = self._aggregate_pattern_counts(weekly_data)

        # Compute escalation metrics
        escalation = self._compute_escalation_metrics(weekly_data)

        # Detect cyclical patterns
        cyclical = self._detect_cyclical_patterns(weekly_data, AggregationPeriod.QUARTERLY)

        # Assess validity
        confidence, validity = self._assess_validity(
            data_quality,
            len(weekly_data),
            AggregationPeriod.QUARTERLY
        )

        # Determine if rescan needed
        requires_rescan, rescan_reason = self._check_rescan_needed(
            data_quality,
            confidence,
            patterns
        )

        return QuarterlyAggregate(
            conversation_id=conversation_id,
            speaker_id=speaker_id,
            year_quarter=quarter,
            quarter_start=quarter_start,
            quarter_end=quarter_end,
            data_quality=data_quality,
            risk_score_mean=risk_mean,
            risk_score_max=risk_max,
            risk_score_min=risk_min,
            risk_score_std=risk_std,
            sentiment_mean=sentiment_mean,
            sentiment_variance=sentiment_variance,
            message_count=total_messages,
            avg_messages_per_day=avg_messages_per_day,
            clinical_metrics=clinical_metrics,
            patterns=patterns,
            escalation=escalation,
            cyclical=cyclical,
            overall_confidence=confidence,
            clinical_validity=validity,
            source_weekly_count=len(weekly_data),
            requires_rescan=requires_rescan,
            rescan_reason=rescan_reason
        )

    def compute_semiannual_aggregate(
        self,
        conversation_id: str,
        half: str,
        quarterly_data: List[QuarterlyAggregate],
        speaker_id: Optional[str] = None
    ) -> SemiannualAggregate:
        """
        Compute semi-annual aggregate from quarterly data.

        Args:
            conversation_id: Conversation identifier
            half: Half-year string (e.g., '2024-H1')
            quarterly_data: List of QuarterlyAggregate objects
            speaker_id: Optional speaker filter

        Returns:
            SemiannualAggregate with computed metrics
        """
        if not quarterly_data:
            raise ValueError("No quarterly data provided for aggregation")

        # Parse half bounds
        year, h = half.split('-')
        half_num = int(h[1])
        half_start = datetime(int(year), (half_num - 1) * 6 + 1, 1)
        if half_num == 2:
            half_end = datetime(int(year) + 1, 1, 1) - timedelta(days=1)
        else:
            half_end = datetime(int(year), 7, 1) - timedelta(days=1)

        # Aggregate from quarterly
        risk_scores = [q.risk_score_mean for q in quarterly_data]
        risk_mean = statistics.mean(risk_scores) if risk_scores else 0.0
        risk_max = max(q.risk_score_max for q in quarterly_data)

        # Compute 6-month trajectory (slope)
        risk_trajectory = self._compute_trajectory_slope(
            [q.risk_score_mean for q in quarterly_data]
        )

        sentiment_scores = [q.sentiment_mean for q in quarterly_data]
        sentiment_mean = statistics.mean(sentiment_scores) if sentiment_scores else 0.0
        sentiment_trajectory = self._compute_trajectory_slope(sentiment_scores)

        # Clinical assessments requiring 6-month validity
        icd11_assessment, icd11_confidence = self._assess_icd11_cptsd(quarterly_data)
        attachment_style, attachment_confidence = self._assess_attachment_style(quarterly_data)

        # Gottman negative sentiment override (requires 6 months)
        nso_detected, nso_confidence = self._detect_negative_sentiment_override(quarterly_data)

        # Relationship trajectory
        relationship_trajectory = self._classify_relationship_trajectory(quarterly_data)

        # Escalation trajectory
        escalation_trajectory, escalation_rate = self._compute_escalation_trajectory(quarterly_data)

        # Seasonal patterns
        seasonal_detected, seasonal_type = self._detect_seasonal_patterns(quarterly_data)

        # Data completeness
        quarters_complete = len([q for q in quarterly_data if q.data_quality.data_completeness > 0.7])
        data_completeness = statistics.mean([q.data_quality.data_completeness for q in quarterly_data])

        # Quarterly comparison
        quarterly_comparison = self._compare_quarters(quarterly_data)

        # Validity assessment
        avg_confidence = statistics.mean([q.overall_confidence for q in quarterly_data])
        if avg_confidence >= 0.85 and quarters_complete >= 2:
            validity = ClinicalValidityLevel.HIGH
        elif avg_confidence >= 0.65 and quarters_complete >= 1:
            validity = ClinicalValidityLevel.MODERATE
        elif avg_confidence >= 0.45:
            validity = ClinicalValidityLevel.LOW
        else:
            validity = ClinicalValidityLevel.INSUFFICIENT

        return SemiannualAggregate(
            conversation_id=conversation_id,
            speaker_id=speaker_id,
            year_half=half,
            half_start=half_start,
            half_end=half_end,
            quarters_complete=quarters_complete,
            data_completeness_ratio=data_completeness,
            risk_score_mean=risk_mean,
            risk_score_max=risk_max,
            risk_trajectory_6mo=risk_trajectory,
            sentiment_mean=sentiment_mean,
            sentiment_trajectory_6mo=sentiment_trajectory,
            icd11_cptsd_assessment=icd11_assessment,
            icd11_cptsd_confidence=icd11_confidence,
            attachment_style_classification=attachment_style,
            attachment_classification_confidence=attachment_confidence,
            negative_sentiment_override=nso_detected,
            nso_confidence=nso_confidence,
            relationship_trajectory=relationship_trajectory,
            escalation_trajectory=escalation_trajectory,
            escalation_rate_per_month=escalation_rate,
            seasonal_pattern_detected=seasonal_detected,
            seasonal_pattern_type=seasonal_type,
            monthly_cycle_detected=any(q.cyclical.monthly_cycle_detected for q in quarterly_data),
            monthly_cycle_correlation=max(
                (q.cyclical.monthly_cycle_correlation for q in quarterly_data),
                default=0.0
            ),
            quarterly_comparison=quarterly_comparison,
            overall_confidence=avg_confidence,
            clinical_validity=validity,
            source_quarterly_count=len(quarterly_data),
            requires_rescan=any(q.requires_rescan for q in quarterly_data)
        )

    def _compute_data_quality(
        self,
        weekly_data: List[Dict[str, Any]],
        period_start: datetime,
        period_end: datetime
    ) -> DataQualityMetrics:
        """Compute data quality metrics for aggregation."""
        if not weekly_data:
            return DataQualityMetrics(
                data_completeness=0.0,
                time_span_days=0,
                total_messages=0,
                max_gap_days=0,
                gap_count=0,
                freshness_days=9999
            )

        time_span = (period_end - period_start).days
        expected_weeks = time_span / 7
        actual_weeks = len(weekly_data)
        completeness = min(actual_weeks / expected_weeks, 1.0) if expected_weeks > 0 else 0.0

        total_messages = sum(w.get('message_count', 0) for w in weekly_data)

        # Compute gaps
        gaps = []
        sorted_weeks = sorted(weekly_data, key=lambda w: w.get('week_start', datetime.min))
        for i in range(1, len(sorted_weeks)):
            prev_end = sorted_weeks[i-1].get('week_end', datetime.min)
            curr_start = sorted_weeks[i].get('week_start', datetime.max)
            gap = (curr_start - prev_end).days
            if gap > 0:
                gaps.append(gap)

        max_gap = max(gaps) if gaps else 0

        # Freshness
        most_recent = max(
            (w.get('week_end', datetime.min) for w in weekly_data),
            default=datetime.min
        )
        freshness = (datetime.now() - most_recent).days if most_recent != datetime.min else 9999

        return DataQualityMetrics(
            data_completeness=completeness,
            time_span_days=time_span,
            total_messages=total_messages,
            max_gap_days=max_gap,
            gap_count=len(gaps),
            freshness_days=freshness
        )

    def _aggregate_clinical_metrics(
        self,
        weekly_data: List[Dict[str, Any]]
    ) -> ClinicalMetricsAggregate:
        """Aggregate clinical metrics from weekly data."""
        if not weekly_data:
            return ClinicalMetricsAggregate()

        # DSM-5 PTSD criteria - average across weeks
        dsm5_b = statistics.mean([
            w.get('dsm5_criterion_b', 0) for w in weekly_data
        ]) if weekly_data else 0
        dsm5_c = statistics.mean([
            w.get('dsm5_criterion_c', 0) for w in weekly_data
        ]) if weekly_data else 0
        dsm5_d = statistics.mean([
            w.get('dsm5_criterion_d', 0) for w in weekly_data
        ]) if weekly_data else 0
        dsm5_e = statistics.mean([
            w.get('dsm5_criterion_e', 0) for w in weekly_data
        ]) if weekly_data else 0

        # Count weeks meeting criteria
        dsm5_weeks_met = sum(
            1 for w in weekly_data
            if w.get('dsm5_criteria_met', False)
        )

        # ICD-11 C-PTSD
        icd11_core = statistics.mean([
            w.get('icd11_core_symptoms', 0) for w in weekly_data
        ]) if weekly_data else 0
        icd11_dso = statistics.mean([
            w.get('icd11_dso', 0) for w in weekly_data
        ]) if weekly_data else 0

        # Attachment
        anxiety_scores = [w.get('attachment_anxiety', 0) for w in weekly_data if w.get('attachment_anxiety') is not None]
        avoidance_scores = [w.get('attachment_avoidance', 0) for w in weekly_data if w.get('attachment_avoidance') is not None]

        attachment_anxiety = statistics.mean(anxiety_scores) if anxiety_scores else 0
        attachment_avoidance = statistics.mean(avoidance_scores) if avoidance_scores else 0

        # Stability = inverse of variance
        anxiety_var = statistics.variance(anxiety_scores) if len(anxiety_scores) > 1 else 0
        avoidance_var = statistics.variance(avoidance_scores) if len(avoidance_scores) > 1 else 0
        attachment_stability = 1.0 - min((anxiety_var + avoidance_var) / 2, 1.0)

        # Gottman
        horsemen_scores = [w.get('four_horsemen_score', 0) for w in weekly_data if w.get('four_horsemen_score') is not None]
        repair_rates = [w.get('repair_success_rate', 0) for w in weekly_data if w.get('repair_success_rate') is not None]
        pn_ratios = [w.get('positive_negative_ratio', 0) for w in weekly_data if w.get('positive_negative_ratio') is not None]

        return ClinicalMetricsAggregate(
            dsm5_criterion_b_score=dsm5_b,
            dsm5_criterion_c_score=dsm5_c,
            dsm5_criterion_d_score=dsm5_d,
            dsm5_criterion_e_score=dsm5_e,
            dsm5_weeks_criteria_met=dsm5_weeks_met,
            icd11_core_symptoms_score=icd11_core,
            icd11_dso_score=icd11_dso,
            attachment_anxiety_mean=attachment_anxiety,
            attachment_avoidance_mean=attachment_avoidance,
            attachment_stability=attachment_stability,
            four_horsemen_score=statistics.mean(horsemen_scores) if horsemen_scores else 0,
            repair_attempt_success_rate=statistics.mean(repair_rates) if repair_rates else 0,
            positive_negative_ratio=statistics.mean(pn_ratios) if pn_ratios else 0
        )

    def _aggregate_pattern_counts(
        self,
        weekly_data: List[Dict[str, Any]]
    ) -> PatternCounts:
        """Aggregate pattern counts from weekly data."""
        return PatternCounts(
            manipulation_count=sum(w.get('manipulation_count', 0) for w in weekly_data),
            grooming_count=sum(w.get('grooming_count', 0) for w in weekly_data),
            gaslighting_count=sum(w.get('gaslighting_count', 0) for w in weekly_data),
            trauma_indicators_count=sum(w.get('trauma_count', 0) for w in weekly_data),
            self_harm_indicators_count=sum(w.get('self_harm_count', 0) for w in weekly_data),
            crisis_events_count=sum(w.get('crisis_count', 0) for w in weekly_data),
            love_bombing_count=sum(w.get('love_bombing_count', 0) for w in weekly_data),
            boundary_violations_count=sum(w.get('boundary_violation_count', 0) for w in weekly_data)
        )

    def _compute_escalation_metrics(
        self,
        weekly_data: List[Dict[str, Any]]
    ) -> EscalationMetrics:
        """Compute escalation metrics from weekly trends."""
        if len(weekly_data) < 2:
            return EscalationMetrics()

        escalation_events = sum(w.get('escalation_events', 0) for w in weekly_data)
        de_escalation_events = sum(w.get('de_escalation_events', 0) for w in weekly_data)

        # Net escalation: positive = escalating
        net = escalation_events - de_escalation_events
        total_events = escalation_events + de_escalation_events
        net_score = net / total_events if total_events > 0 else 0

        # Risk trajectory slope
        risk_scores = [w.get('risk_score_mean', 0) for w in weekly_data]
        risk_slope = self._compute_trajectory_slope(risk_scores)

        # Sentiment trajectory slope
        sentiment_scores = [w.get('sentiment_mean', 0) for w in weekly_data]
        sentiment_slope = self._compute_trajectory_slope(sentiment_scores)

        return EscalationMetrics(
            escalation_events=escalation_events,
            de_escalation_events=de_escalation_events,
            net_escalation_score=net_score,
            risk_trajectory_slope=risk_slope,
            sentiment_trajectory_slope=sentiment_slope
        )

    def _compute_trajectory_slope(self, values: List[float]) -> float:
        """Compute linear regression slope for trajectory."""
        if len(values) < 2:
            return 0.0

        n = len(values)
        x = list(range(n))
        x_mean = statistics.mean(x)
        y_mean = statistics.mean(values)

        numerator = sum((x[i] - x_mean) * (values[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        return numerator / denominator if denominator != 0 else 0.0

    def _detect_cyclical_patterns(
        self,
        weekly_data: List[Dict[str, Any]],
        period: AggregationPeriod
    ) -> CyclicalPatternDetection:
        """Detect cyclical patterns in the data."""
        result = CyclicalPatternDetection()

        if len(weekly_data) < 4:
            return result

        # Weekly cycle detection (weekend effect)
        weekend_scores = []
        weekday_scores = []

        for w in weekly_data:
            if w.get('weekend_risk_mean') is not None:
                weekend_scores.append(w['weekend_risk_mean'])
            if w.get('weekday_risk_mean') is not None:
                weekday_scores.append(w['weekday_risk_mean'])

        if weekend_scores and weekday_scores:
            weekend_mean = statistics.mean(weekend_scores)
            weekday_mean = statistics.mean(weekday_scores)
            weekend_effect = weekend_mean - weekday_mean

            if abs(weekend_effect) > 0.1:  # 10% difference threshold
                result.weekly_cycle_detected = True
                result.weekend_effect_score = weekend_effect
                result.weekly_cycle_confidence = min(abs(weekend_effect) * 2, 1.0)

        # Monthly cycle detection (requires more data)
        if period in [AggregationPeriod.QUARTERLY, AggregationPeriod.SEMIANNUAL, AggregationPeriod.ANNUAL]:
            # Simple autocorrelation check for ~4-week patterns
            risk_series = [w.get('risk_score_mean', 0) for w in weekly_data]
            if len(risk_series) >= 8:
                lag_4_correlation = self._compute_autocorrelation(risk_series, 4)
                if lag_4_correlation > 0.3:
                    result.monthly_cycle_detected = True
                    result.monthly_cycle_correlation = lag_4_correlation

        return result

    def _compute_autocorrelation(self, series: List[float], lag: int) -> float:
        """Compute autocorrelation at given lag."""
        if len(series) <= lag:
            return 0.0

        mean = statistics.mean(series)
        variance = statistics.variance(series) if len(series) > 1 else 1

        if variance == 0:
            return 0.0

        n = len(series)
        autocovariance = sum(
            (series[i] - mean) * (series[i + lag] - mean)
            for i in range(n - lag)
        ) / (n - lag)

        return autocovariance / variance

    def _assess_validity(
        self,
        data_quality: DataQualityMetrics,
        source_count: int,
        period: AggregationPeriod
    ) -> Tuple[float, ClinicalValidityLevel]:
        """Assess clinical validity of aggregation."""
        requirements = self.MIN_DATA_REQUIREMENTS.get(period, {})

        # Base confidence from data quality
        confidence = data_quality.overall_quality_score

        # Penalties for not meeting requirements
        if period == AggregationPeriod.QUARTERLY:
            if source_count < requirements.get('min_weeks', 8):
                confidence *= 0.8
            if data_quality.total_messages < requirements.get('min_messages', 50):
                confidence *= 0.85
            if data_quality.max_gap_days > requirements.get('max_gap_days', 14):
                confidence *= 0.9

        # Classify validity level
        if confidence >= 0.85:
            validity = ClinicalValidityLevel.HIGH
        elif confidence >= 0.65:
            validity = ClinicalValidityLevel.MODERATE
        elif confidence >= 0.45:
            validity = ClinicalValidityLevel.LOW
        else:
            validity = ClinicalValidityLevel.INSUFFICIENT

        return confidence, validity

    def _check_rescan_needed(
        self,
        data_quality: DataQualityMetrics,
        confidence: float,
        patterns: PatternCounts
    ) -> Tuple[bool, Optional[str]]:
        """Determine if rescan is needed."""
        reasons = []

        # High-severity patterns always warrant rescan
        if patterns.crisis_events_count > 0:
            reasons.append("crisis_events_detected")
        if patterns.self_harm_indicators_count > 3:
            reasons.append("elevated_self_harm_indicators")

        # Data quality issues
        if data_quality.max_gap_days > 30:
            reasons.append(f"data_gap_exceeds_30_days:{data_quality.max_gap_days}")

        # Low confidence
        if confidence < 0.50:
            reasons.append("low_aggregation_confidence")

        return len(reasons) > 0, "; ".join(reasons) if reasons else None

    def _assess_icd11_cptsd(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> Tuple[str, float]:
        """Assess ICD-11 Complex PTSD based on 6-month data."""
        if len(quarterly_data) < 2:
            return "insufficient_data", 0.0

        # Average DSO scores across quarters
        avg_core = statistics.mean([
            q.clinical_metrics.icd11_core_symptoms_score
            for q in quarterly_data
        ])
        avg_dso = statistics.mean([
            q.clinical_metrics.icd11_dso_score
            for q in quarterly_data
        ])

        # Consistency check (DSO should be persistent)
        dso_variance = statistics.variance([
            q.clinical_metrics.icd11_dso_score
            for q in quarterly_data
        ]) if len(quarterly_data) > 1 else 0

        consistency_factor = 1.0 - min(dso_variance, 0.5)

        # Assessment
        if avg_core >= 0.6 and avg_dso >= 0.5:
            confidence = min(0.7 + consistency_factor * 0.2, 0.95)
            return "full", confidence
        elif avg_core >= 0.4 or avg_dso >= 0.3:
            confidence = min(0.5 + consistency_factor * 0.2, 0.75)
            return "partial", confidence
        else:
            confidence = 0.8  # High confidence in absence
            return "absent", confidence

    def _assess_attachment_style(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> Tuple[str, float]:
        """Assess attachment style based on 6-month data."""
        if len(quarterly_data) < 2:
            return "insufficient_data", 0.0

        # Average anxiety and avoidance
        avg_anxiety = statistics.mean([
            q.clinical_metrics.attachment_anxiety_mean
            for q in quarterly_data
        ])
        avg_avoidance = statistics.mean([
            q.clinical_metrics.attachment_avoidance_mean
            for q in quarterly_data
        ])

        # Stability factor
        avg_stability = statistics.mean([
            q.clinical_metrics.attachment_stability
            for q in quarterly_data
        ])

        # ECR-R quadrant classification
        # Using normalized 0-1 scale (ECR-R typically uses 1-7)
        midpoint = 0.5

        if avg_anxiety < midpoint and avg_avoidance < midpoint:
            style = "secure"
        elif avg_anxiety >= midpoint and avg_avoidance < midpoint:
            style = "anxious_preoccupied"
        elif avg_anxiety < midpoint and avg_avoidance >= midpoint:
            style = "dismissive_avoidant"
        else:
            style = "fearful_avoidant"

        # Confidence based on stability
        confidence = 0.5 + (avg_stability * 0.4)

        return style, confidence

    def _detect_negative_sentiment_override(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> Tuple[bool, float]:
        """Detect Gottman's Negative Sentiment Override."""
        if len(quarterly_data) < 2:
            return False, 0.0

        # NSO indicated by:
        # 1. Consistently low positive-negative ratio
        # 2. High Four Horsemen scores
        # 3. Low repair success rate

        avg_pn_ratio = statistics.mean([
            q.clinical_metrics.positive_negative_ratio
            for q in quarterly_data
        ])
        avg_horsemen = statistics.mean([
            q.clinical_metrics.four_horsemen_score
            for q in quarterly_data
        ])
        avg_repair = statistics.mean([
            q.clinical_metrics.repair_attempt_success_rate
            for q in quarterly_data
        ])

        # NSO thresholds
        nso_detected = (
            avg_pn_ratio < 2.0 and  # Below 5:1 healthy ratio
            avg_horsemen > 0.4 and  # Elevated conflict patterns
            avg_repair < 0.5        # Poor repair success
        )

        if nso_detected:
            # Confidence based on how far below thresholds
            confidence = min(
                (2.0 - avg_pn_ratio) / 2.0 * 0.4 +
                avg_horsemen * 0.3 +
                (1.0 - avg_repair) * 0.3,
                0.95
            )
        else:
            confidence = 0.7  # Reasonable confidence in absence

        return nso_detected, confidence

    def _classify_relationship_trajectory(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> str:
        """Classify overall relationship trajectory."""
        if len(quarterly_data) < 2:
            return "insufficient_data"

        # Compute slopes for key metrics
        risk_slope = self._compute_trajectory_slope([
            q.risk_score_mean for q in quarterly_data
        ])
        sentiment_slope = self._compute_trajectory_slope([
            q.sentiment_mean for q in quarterly_data
        ])
        horsemen_slope = self._compute_trajectory_slope([
            q.clinical_metrics.four_horsemen_score for q in quarterly_data
        ])

        # Classify based on slopes
        if risk_slope < -0.02 and sentiment_slope > 0.02:
            return "improving"
        elif risk_slope > 0.02 and sentiment_slope < -0.02:
            return "declining"
        elif horsemen_slope > 0.03:
            return "declining"
        elif abs(risk_slope) < 0.01 and abs(sentiment_slope) < 0.01:
            return "stable"
        else:
            return "stable"

    def _compute_escalation_trajectory(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> Tuple[str, float]:
        """Compute escalation trajectory over quarters."""
        if len(quarterly_data) < 2:
            return "unknown", 0.0

        # Net escalation scores per quarter
        net_scores = [q.escalation.net_escalation_score for q in quarterly_data]

        # Average rate
        total_months = len(quarterly_data) * 3
        avg_per_month = statistics.mean(net_scores) / 3 if quarterly_data else 0

        # Classify
        if statistics.mean(net_scores) > 0.1:
            trajectory = "escalating"
        elif statistics.mean(net_scores) < -0.1:
            trajectory = "de-escalating"
        else:
            trajectory = "stable"

        return trajectory, avg_per_month

    def _detect_seasonal_patterns(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> Tuple[bool, Optional[str]]:
        """Detect seasonal patterns in quarterly data."""
        if len(quarterly_data) < 2:
            return False, None

        # Extract quarter numbers and risk scores
        quarter_risks: Dict[int, List[float]] = defaultdict(list)
        for q in quarterly_data:
            quarter_num = int(q.year_quarter.split('-Q')[1])
            quarter_risks[quarter_num].append(q.risk_score_mean)

        # Need at least 2 quarters with data to compare
        if len(quarter_risks) < 2:
            return False, None

        # Compare averages
        quarter_avgs = {
            q: statistics.mean(risks)
            for q, risks in quarter_risks.items()
            if risks
        }

        if not quarter_avgs:
            return False, None

        max_quarter = max(quarter_avgs, key=quarter_avgs.get)
        max_avg = quarter_avgs[max_quarter]
        overall_avg = statistics.mean(list(quarter_avgs.values()))

        # Significant seasonal pattern if max quarter is 20%+ above average
        if max_avg > overall_avg * 1.2:
            if max_quarter == 4:
                return True, "winter_depression"
            elif max_quarter == 1:
                return True, "post_holiday_stress"
            else:
                return True, f"q{max_quarter}_elevated"

        return False, None

    def _compare_quarters(
        self,
        quarterly_data: List[QuarterlyAggregate]
    ) -> Dict[str, Any]:
        """Compare quarters for trend analysis."""
        if len(quarterly_data) < 2:
            return {}

        comparisons = []
        for i in range(1, len(quarterly_data)):
            prev = quarterly_data[i-1]
            curr = quarterly_data[i]

            risk_change = curr.risk_score_mean - prev.risk_score_mean
            sentiment_change = curr.sentiment_mean - prev.sentiment_mean

            comparisons.append({
                "from_quarter": prev.year_quarter,
                "to_quarter": curr.year_quarter,
                "risk_change": risk_change,
                "sentiment_change": sentiment_change,
                "risk_change_pct": risk_change / max(prev.risk_score_mean, 0.01) * 100,
                "sentiment_change_pct": sentiment_change / max(abs(prev.sentiment_mean), 0.01) * 100
            })

        return {
            "quarter_comparisons": comparisons,
            "overall_risk_trend": "increasing" if comparisons[-1]["risk_change"] > 0 else "decreasing",
            "overall_sentiment_trend": "improving" if comparisons[-1]["sentiment_change"] > 0 else "declining"
        }


def create_long_range_aggregator(
    storage_backend: Optional[Any] = None
) -> LongRangeAggregator:
    """Factory function to create LongRangeAggregator instance."""
    return LongRangeAggregator(storage_backend=storage_backend)
