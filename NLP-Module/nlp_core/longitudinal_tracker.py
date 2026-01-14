#!/usr/bin/env python3
"""
Longitudinal Tracking Module for Temporal Progression Analysis
Implements P3-005: Longitudinal Tracking - Add temporal progression analysis

Provides:
- Cross-session behavioral pattern tracking
- Risk trajectory monitoring over time
- Escalation/de-escalation detection
- Therapeutic progress indicators
- Long-term relationship dynamics analysis
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set
from enum import Enum
from collections import defaultdict
import json
import hashlib

logger = logging.getLogger(__name__)


class TrendDirection(Enum):
    """Direction of observed trends"""
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    VOLATILE = "volatile"
    UNCLEAR = "unclear"


class EscalationStage(Enum):
    """Stages of behavioral escalation"""
    NONE = "none"
    EARLY = "early"
    MODERATE = "moderate"
    SIGNIFICANT = "significant"
    CRITICAL = "critical"


class ProgressIndicator(Enum):
    """Indicators of therapeutic/behavioral progress"""
    IMPROVING = "improving"
    STABLE = "stable"
    DECLINING = "declining"
    VARIABLE = "variable"
    INSUFFICIENT_DATA = "insufficient_data"


@dataclass
class TimePoint:
    """A single observation at a point in time"""
    timestamp: datetime
    metric_name: str
    value: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    source_session: Optional[str] = None


@dataclass
class TrendAnalysis:
    """Analysis of a trend over time"""
    metric_name: str
    direction: TrendDirection
    slope: float                      # Rate of change
    confidence: float                 # Confidence in the trend
    start_value: float
    end_value: float
    change_percent: float
    significant_changes: List[Tuple[datetime, float]] = field(default_factory=list)
    analysis_period_days: int = 0


@dataclass
class EscalationAlert:
    """Alert for detected escalation"""
    alert_type: str
    severity: EscalationStage
    metric_name: str
    current_value: float
    baseline_value: float
    change_rate: float
    timestamp: datetime = field(default_factory=datetime.now)
    message: str = ""
    recommended_actions: List[str] = field(default_factory=list)


@dataclass
class LongitudinalProfile:
    """Complete longitudinal profile for a subject"""
    subject_id: str
    first_observation: datetime
    last_observation: datetime
    total_sessions: int

    # Trend summaries
    risk_trend: TrendAnalysis
    sentiment_trend: TrendAnalysis
    engagement_trend: TrendAnalysis

    # Stage analysis
    current_stage: EscalationStage
    stage_history: List[Tuple[datetime, EscalationStage]] = field(default_factory=list)

    # Progress indicators
    overall_progress: ProgressIndicator = ProgressIndicator.INSUFFICIENT_DATA
    therapeutic_indicators: Dict[str, ProgressIndicator] = field(default_factory=dict)

    # Alerts
    active_alerts: List[EscalationAlert] = field(default_factory=list)

    # Summary
    key_observations: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'subject_id': self.subject_id,
            'first_observation': self.first_observation.isoformat(),
            'last_observation': self.last_observation.isoformat(),
            'total_sessions': self.total_sessions,
            'risk_trend': {
                'direction': self.risk_trend.direction.value,
                'slope': self.risk_trend.slope,
                'change_percent': self.risk_trend.change_percent
            },
            'current_stage': self.current_stage.value,
            'overall_progress': self.overall_progress.value,
            'active_alerts': [
                {'type': a.alert_type, 'severity': a.severity.value}
                for a in self.active_alerts
            ],
            'key_observations': self.key_observations,
            'recommendations': self.recommendations
        }


class LongitudinalTracker:
    """
    Tracks behavioral patterns and risk trajectories over time.

    Maintains historical data and provides trend analysis for
    identifying escalation, progress, and pattern changes.
    """

    # Thresholds for trend detection
    TREND_THRESHOLDS = {
        'significant_change': 0.15,      # 15% change considered significant
        'escalation_rate': 0.05,          # 5% increase per period
        'volatility_threshold': 0.2,      # Standard deviation threshold
        'min_data_points': 3              # Minimum points for trend analysis
    }

    # Escalation thresholds
    ESCALATION_THRESHOLDS = {
        EscalationStage.EARLY: 0.3,
        EscalationStage.MODERATE: 0.5,
        EscalationStage.SIGNIFICANT: 0.7,
        EscalationStage.CRITICAL: 0.85
    }

    def __init__(self, storage_backend: Optional[Any] = None):
        """Initialize longitudinal tracker.

        Args:
            storage_backend: Optional backend for persistent storage
        """
        self.storage = storage_backend
        self._time_series: Dict[str, Dict[str, List[TimePoint]]] = defaultdict(
            lambda: defaultdict(list)
        )
        self._baselines: Dict[str, Dict[str, float]] = defaultdict(dict)
        self._alerts: Dict[str, List[EscalationAlert]] = defaultdict(list)

        logger.info("LongitudinalTracker initialized")

    def record_observation(
        self,
        subject_id: str,
        metric_name: str,
        value: float,
        timestamp: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> None:
        """
        Record a new observation for a subject.

        Args:
            subject_id: Identifier for the subject
            metric_name: Name of the metric (risk, sentiment, etc.)
            value: Observed value
            timestamp: Observation time (default: now)
            metadata: Additional metadata
            session_id: Associated analysis session ID
        """
        timestamp = timestamp or datetime.now()
        metadata = metadata or {}

        point = TimePoint(
            timestamp=timestamp,
            metric_name=metric_name,
            value=value,
            metadata=metadata,
            source_session=session_id
        )

        self._time_series[subject_id][metric_name].append(point)

        # Sort by timestamp
        self._time_series[subject_id][metric_name].sort(key=lambda p: p.timestamp)

        # Update baseline if needed
        self._update_baseline(subject_id, metric_name)

        # Check for escalation
        self._check_escalation(subject_id, metric_name, point)

        logger.debug(f"Recorded {metric_name}={value} for subject {subject_id}")

    def record_analysis_session(
        self,
        subject_id: str,
        session_results: Dict[str, Any],
        timestamp: Optional[datetime] = None,
        session_id: Optional[str] = None
    ) -> None:
        """
        Record all metrics from an analysis session.

        Args:
            subject_id: Subject identifier
            session_results: Dict with metric names and values
            timestamp: Session timestamp
            session_id: Session identifier
        """
        timestamp = timestamp or datetime.now()
        session_id = session_id or hashlib.sha256(
            f"{subject_id}:{timestamp.isoformat()}".encode()
        ).hexdigest()[:16]

        # Standard metrics to extract
        metric_mappings = {
            'risk_score': ['risk_assessment.overall_risk_assessment.average_risk',
                          'risk_assessment.overall_risk', 'risk_score'],
            'sentiment_score': ['sentiment_results.conversation.overall_sentiment',
                               'sentiment.overall', 'sentiment_score'],
            'engagement_score': ['interaction_mapping.engagement_score',
                                'engagement_score'],
            'manipulation_risk': ['manipulation_results.overall_risk',
                                 'manipulation_risk'],
            'grooming_risk': ['grooming_results.overall_risk', 'grooming_risk'],
            'psychological_severity': ['psych_profile.severity_markers.overall']
        }

        for metric_name, paths in metric_mappings.items():
            value = self._extract_metric(session_results, paths)
            if value is not None:
                self.record_observation(
                    subject_id=subject_id,
                    metric_name=metric_name,
                    value=float(value) if isinstance(value, (int, float, str)) else 0.0,
                    timestamp=timestamp,
                    session_id=session_id
                )

    def _extract_metric(
        self,
        data: Dict[str, Any],
        paths: List[str]
    ) -> Optional[Any]:
        """Extract metric value from nested dict using dot-notation paths.

        Args:
            data: Data dictionary
            paths: List of possible paths to try

        Returns:
            Extracted value or None
        """
        for path in paths:
            value = data
            try:
                for key in path.split('.'):
                    if isinstance(value, dict):
                        value = value.get(key)
                    else:
                        value = None
                        break
                if value is not None:
                    return value
            except Exception:
                continue
        return None

    def _update_baseline(self, subject_id: str, metric_name: str) -> None:
        """Update baseline for a metric.

        Args:
            subject_id: Subject identifier
            metric_name: Metric name
        """
        points = self._time_series[subject_id][metric_name]

        if len(points) >= self.TREND_THRESHOLDS['min_data_points']:
            # Use first few observations as baseline
            baseline_points = points[:min(5, len(points))]
            baseline = sum(p.value for p in baseline_points) / len(baseline_points)
            self._baselines[subject_id][metric_name] = baseline

    def _check_escalation(
        self,
        subject_id: str,
        metric_name: str,
        new_point: TimePoint
    ) -> None:
        """Check for escalation based on new observation.

        Args:
            subject_id: Subject identifier
            metric_name: Metric name
            new_point: New data point
        """
        if metric_name not in self._baselines.get(subject_id, {}):
            return

        baseline = self._baselines[subject_id][metric_name]
        current = new_point.value

        # Calculate change rate
        change_rate = (current - baseline) / max(baseline, 0.01)

        # Determine escalation stage
        stage = EscalationStage.NONE
        for s, threshold in sorted(
            self.ESCALATION_THRESHOLDS.items(),
            key=lambda x: x[1],
            reverse=True
        ):
            if current >= threshold or change_rate >= threshold:
                stage = s
                break

        # Generate alert if significant escalation
        if stage in [EscalationStage.SIGNIFICANT, EscalationStage.CRITICAL]:
            alert = EscalationAlert(
                alert_type=f"{metric_name}_escalation",
                severity=stage,
                metric_name=metric_name,
                current_value=current,
                baseline_value=baseline,
                change_rate=change_rate,
                message=f"{metric_name} has escalated to {stage.value} level",
                recommended_actions=self._get_recommended_actions(stage, metric_name)
            )
            self._alerts[subject_id].append(alert)
            logger.warning(f"Escalation alert for {subject_id}: {alert.message}")

    def _get_recommended_actions(
        self,
        stage: EscalationStage,
        metric_name: str
    ) -> List[str]:
        """Get recommended actions for escalation stage.

        Args:
            stage: Escalation stage
            metric_name: Metric name

        Returns:
            List of recommended actions
        """
        actions = []

        if stage == EscalationStage.CRITICAL:
            actions.extend([
                "Immediate professional intervention recommended",
                "Document all recent communications",
                "Consider emergency protocols"
            ])
        elif stage == EscalationStage.SIGNIFICANT:
            actions.extend([
                "Schedule urgent review session",
                "Increase monitoring frequency",
                "Consider intervention strategies"
            ])
        elif stage == EscalationStage.MODERATE:
            actions.extend([
                "Continue regular monitoring",
                "Review recent patterns for context"
            ])

        return actions

    def analyze_trends(
        self,
        subject_id: str,
        metric_name: str,
        period_days: int = 30
    ) -> TrendAnalysis:
        """
        Analyze trends for a specific metric.

        Args:
            subject_id: Subject identifier
            metric_name: Metric to analyze
            period_days: Analysis period in days

        Returns:
            TrendAnalysis results
        """
        points = self._time_series[subject_id].get(metric_name, [])

        if len(points) < self.TREND_THRESHOLDS['min_data_points']:
            return TrendAnalysis(
                metric_name=metric_name,
                direction=TrendDirection.UNCLEAR,
                slope=0.0,
                confidence=0.0,
                start_value=0.0,
                end_value=0.0,
                change_percent=0.0
            )

        # Filter to period
        cutoff = datetime.now() - timedelta(days=period_days)
        period_points = [p for p in points if p.timestamp >= cutoff]

        if len(period_points) < 2:
            period_points = points[-10:]  # Use last 10 if not enough in period

        # Calculate trend
        values = [p.value for p in period_points]
        n = len(values)

        # Simple linear regression for slope
        x_mean = (n - 1) / 2
        y_mean = sum(values) / n

        numerator = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        slope = numerator / denominator if denominator != 0 else 0

        # Determine direction
        if abs(slope) < 0.01:
            direction = TrendDirection.STABLE
        elif slope > 0:
            direction = TrendDirection.INCREASING
        else:
            direction = TrendDirection.DECREASING

        # Check volatility
        import statistics
        if n > 2:
            std_dev = statistics.stdev(values)
            if std_dev > self.TREND_THRESHOLDS['volatility_threshold']:
                direction = TrendDirection.VOLATILE

        # Calculate confidence based on data consistency
        confidence = min(0.9, 0.5 + (n / 20))  # More data = higher confidence

        # Identify significant changes
        significant_changes = []
        for i in range(1, len(period_points)):
            prev = period_points[i - 1].value
            curr = period_points[i].value
            change = abs(curr - prev) / max(prev, 0.01)
            if change >= self.TREND_THRESHOLDS['significant_change']:
                significant_changes.append((period_points[i].timestamp, curr))

        return TrendAnalysis(
            metric_name=metric_name,
            direction=direction,
            slope=slope,
            confidence=confidence,
            start_value=values[0],
            end_value=values[-1],
            change_percent=((values[-1] - values[0]) / max(values[0], 0.01)) * 100,
            significant_changes=significant_changes,
            analysis_period_days=period_days
        )

    def generate_longitudinal_profile(
        self,
        subject_id: str
    ) -> LongitudinalProfile:
        """
        Generate comprehensive longitudinal profile for a subject.

        Args:
            subject_id: Subject identifier

        Returns:
            Complete LongitudinalProfile
        """
        all_points = []
        for metric_points in self._time_series[subject_id].values():
            all_points.extend(metric_points)

        if not all_points:
            return self._empty_profile(subject_id)

        # Sort all points by time
        all_points.sort(key=lambda p: p.timestamp)

        # Get unique sessions
        sessions = set(p.source_session for p in all_points if p.source_session)

        # Analyze key trends
        risk_trend = self.analyze_trends(subject_id, 'risk_score')
        sentiment_trend = self.analyze_trends(subject_id, 'sentiment_score')
        engagement_trend = self.analyze_trends(subject_id, 'engagement_score')

        # Determine current stage
        current_stage = self._determine_current_stage(subject_id)

        # Assess progress
        overall_progress = self._assess_progress(
            risk_trend, sentiment_trend, engagement_trend
        )

        # Generate observations and recommendations
        key_observations = self._generate_observations(
            risk_trend, sentiment_trend, engagement_trend
        )
        recommendations = self._generate_recommendations(
            current_stage, overall_progress, risk_trend
        )

        return LongitudinalProfile(
            subject_id=subject_id,
            first_observation=all_points[0].timestamp,
            last_observation=all_points[-1].timestamp,
            total_sessions=len(sessions),
            risk_trend=risk_trend,
            sentiment_trend=sentiment_trend,
            engagement_trend=engagement_trend,
            current_stage=current_stage,
            overall_progress=overall_progress,
            active_alerts=self._alerts.get(subject_id, [])[-5:],  # Last 5 alerts
            key_observations=key_observations,
            recommendations=recommendations
        )

    def _empty_profile(self, subject_id: str) -> LongitudinalProfile:
        """Create empty profile for subject with no data."""
        now = datetime.now()
        empty_trend = TrendAnalysis(
            metric_name='',
            direction=TrendDirection.UNCLEAR,
            slope=0.0,
            confidence=0.0,
            start_value=0.0,
            end_value=0.0,
            change_percent=0.0
        )
        return LongitudinalProfile(
            subject_id=subject_id,
            first_observation=now,
            last_observation=now,
            total_sessions=0,
            risk_trend=empty_trend,
            sentiment_trend=empty_trend,
            engagement_trend=empty_trend,
            current_stage=EscalationStage.NONE,
            overall_progress=ProgressIndicator.INSUFFICIENT_DATA,
            key_observations=["Insufficient data for longitudinal analysis"],
            recommendations=["Continue data collection for trend analysis"]
        )

    def _determine_current_stage(self, subject_id: str) -> EscalationStage:
        """Determine current escalation stage.

        Args:
            subject_id: Subject identifier

        Returns:
            Current EscalationStage
        """
        risk_points = self._time_series[subject_id].get('risk_score', [])

        if not risk_points:
            return EscalationStage.NONE

        # Use recent values (last 3)
        recent = risk_points[-3:] if len(risk_points) >= 3 else risk_points
        avg_risk = sum(p.value for p in recent) / len(recent)

        for stage, threshold in sorted(
            self.ESCALATION_THRESHOLDS.items(),
            key=lambda x: x[1],
            reverse=True
        ):
            if avg_risk >= threshold:
                return stage

        return EscalationStage.NONE

    def _assess_progress(
        self,
        risk_trend: TrendAnalysis,
        sentiment_trend: TrendAnalysis,
        engagement_trend: TrendAnalysis
    ) -> ProgressIndicator:
        """Assess overall progress.

        Args:
            risk_trend: Risk trend analysis
            sentiment_trend: Sentiment trend analysis
            engagement_trend: Engagement trend analysis

        Returns:
            ProgressIndicator
        """
        # Positive indicators
        positive_signals = 0
        negative_signals = 0

        # Risk decreasing is good
        if risk_trend.direction == TrendDirection.DECREASING:
            positive_signals += 2
        elif risk_trend.direction == TrendDirection.INCREASING:
            negative_signals += 2

        # Sentiment improving is good
        if sentiment_trend.direction == TrendDirection.INCREASING:
            positive_signals += 1
        elif sentiment_trend.direction == TrendDirection.DECREASING:
            negative_signals += 1

        # Stable engagement is neutral-positive
        if engagement_trend.direction == TrendDirection.STABLE:
            positive_signals += 0.5

        if positive_signals > negative_signals + 1:
            return ProgressIndicator.IMPROVING
        elif negative_signals > positive_signals + 1:
            return ProgressIndicator.DECLINING
        elif abs(positive_signals - negative_signals) <= 1:
            return ProgressIndicator.STABLE
        else:
            return ProgressIndicator.VARIABLE

    def _generate_observations(
        self,
        risk_trend: TrendAnalysis,
        sentiment_trend: TrendAnalysis,
        engagement_trend: TrendAnalysis
    ) -> List[str]:
        """Generate key observations from trends.

        Args:
            Trend analyses

        Returns:
            List of observation strings
        """
        observations = []

        if risk_trend.direction == TrendDirection.INCREASING:
            observations.append(
                f"Risk levels have increased {abs(risk_trend.change_percent):.1f}% "
                f"over the analysis period."
            )
        elif risk_trend.direction == TrendDirection.DECREASING:
            observations.append(
                f"Risk levels have decreased {abs(risk_trend.change_percent):.1f}%, "
                f"indicating positive progress."
            )

        if sentiment_trend.direction == TrendDirection.VOLATILE:
            observations.append(
                "Emotional expression shows high volatility, "
                "suggesting emotional dysregulation."
            )

        if len(risk_trend.significant_changes) >= 3:
            observations.append(
                f"{len(risk_trend.significant_changes)} significant risk changes detected, "
                f"indicating unstable patterns."
            )

        if not observations:
            observations.append("Patterns remain generally stable over the analysis period.")

        return observations

    def _generate_recommendations(
        self,
        stage: EscalationStage,
        progress: ProgressIndicator,
        risk_trend: TrendAnalysis
    ) -> List[str]:
        """Generate recommendations based on analysis.

        Args:
            stage: Current escalation stage
            progress: Progress indicator
            risk_trend: Risk trend analysis

        Returns:
            List of recommendations
        """
        recommendations = []

        if stage in [EscalationStage.SIGNIFICANT, EscalationStage.CRITICAL]:
            recommendations.append(
                "High risk level detected. Professional intervention recommended."
            )

        if progress == ProgressIndicator.DECLINING:
            recommendations.append(
                "Declining progress noted. Consider adjusting intervention approach."
            )

        if risk_trend.direction == TrendDirection.INCREASING:
            recommendations.append(
                "Monitor for continued escalation and prepare contingency plans."
            )

        if progress == ProgressIndicator.IMPROVING:
            recommendations.append(
                "Positive progress observed. Continue current approach."
            )

        if not recommendations:
            recommendations.append(
                "Continue regular monitoring and documentation."
            )

        return recommendations

    def get_alerts(
        self,
        subject_id: str,
        severity_filter: Optional[EscalationStage] = None
    ) -> List[EscalationAlert]:
        """Get alerts for a subject.

        Args:
            subject_id: Subject identifier
            severity_filter: Optional filter by severity

        Returns:
            List of alerts
        """
        alerts = self._alerts.get(subject_id, [])

        if severity_filter:
            alerts = [a for a in alerts if a.severity == severity_filter]

        return alerts

    def clear_alerts(self, subject_id: str) -> None:
        """Clear alerts for a subject.

        Args:
            subject_id: Subject identifier
        """
        self._alerts[subject_id] = []

    def export_time_series(
        self,
        subject_id: str,
        metric_name: Optional[str] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Export time series data.

        Args:
            subject_id: Subject identifier
            metric_name: Optional specific metric

        Returns:
            Dict of time series data
        """
        result = {}

        metrics = (
            [metric_name] if metric_name
            else list(self._time_series[subject_id].keys())
        )

        for metric in metrics:
            points = self._time_series[subject_id].get(metric, [])
            result[metric] = [
                {
                    'timestamp': p.timestamp.isoformat(),
                    'value': p.value,
                    'session': p.source_session
                }
                for p in points
            ]

        return result


def create_longitudinal_tracker(
    storage_backend: Optional[Any] = None
) -> LongitudinalTracker:
    """Factory function to create longitudinal tracker.

    Args:
        storage_backend: Optional storage backend

    Returns:
        LongitudinalTracker instance
    """
    return LongitudinalTracker(storage_backend=storage_backend)
