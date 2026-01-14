"""
Dashboard Output Adapter

Converts UnifiedNLPOutput to Dashboard-compatible format for visualization
and presentation in the web application dashboard.

This adapter bridges the gap between the internal NLP analysis output format
and the frontend Dashboard component's expected data structure.

Version: 1.0.0
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any

from .unified_output import (
    UnifiedNLPOutput,
    DetectedPattern,
    RiskAssessment,
    Recommendations,
    SpeakerProfile,
    RiskFactor,
    ProtectiveFactor,
)


# =============================================================================
# DASHBOARD DATA CLASSES
# =============================================================================


@dataclass
class DashboardAnalysisResult:
    """
    Dashboard-compatible analysis result structure.

    This dataclass represents the format expected by the Dashboard frontend
    component for displaying NLP analysis results. It includes summary statistics,
    timeline data, pattern details, risk assessment, and recommendations.

    Attributes:
        projectId: Unique identifier for the project/conversation being analyzed
        analysisId: Unique identifier for this analysis run
        analyzedAt: ISO 8601 timestamp of when analysis was performed
        summary: High-level statistics and overview metrics
        timeline: Chronological data points for visualization
        patterns: Detected patterns with classification and evidence
        riskAssessment: Overall risk evaluation and contributing factors
        recommendations: Actionable items based on analysis
        speakerProfiles: Per-speaker analysis breakdowns
    """

    projectId: str
    analysisId: str
    analyzedAt: str
    summary: Dict[str, Any] = field(default_factory=dict)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    patterns: List[Dict[str, Any]] = field(default_factory=list)
    riskAssessment: Dict[str, Any] = field(default_factory=dict)
    recommendations: List[Dict[str, Any]] = field(default_factory=list)
    speakerProfiles: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)


# =============================================================================
# DASHBOARD OUTPUT ADAPTER
# =============================================================================


class DashboardOutputAdapter:
    """
    Adapter class to convert UnifiedNLPOutput to Dashboard-compatible format.

    This adapter handles the transformation of internal NLP analysis results
    into a format suitable for consumption by the Dashboard frontend component.

    Usage:
        adapter = DashboardOutputAdapter()
        unified_output = UnifiedNLPOutput(...)
        dashboard_result = adapter.convert(unified_output, project_id="proj-123")
        json_data = adapter.to_dict(dashboard_result)
    """

    # Risk level display mappings
    RISK_LEVEL_DISPLAY: Dict[str, str] = {
        "no_risk": "No Risk",
        "low": "Low",
        "moderate": "Moderate",
        "high": "High",
        "critical": "Critical",
        "imminent": "Imminent",
    }

    # Recommendation type mappings based on source
    RECOMMENDATION_TYPES: Dict[str, str] = {
        "immediate_action": "urgent",
        "clinical_referral": "clinical",
        "therapeutic_intervention": "therapeutic",
        "safety_planning": "safety",
        "monitoring": "monitoring",
        "protective_factor": "supportive",
    }

    def convert(
        self, unified: UnifiedNLPOutput, project_id: str
    ) -> DashboardAnalysisResult:
        """
        Convert UnifiedNLPOutput to DashboardAnalysisResult.

        Args:
            unified: The unified NLP output from analysis
            project_id: The project/conversation identifier

        Returns:
            DashboardAnalysisResult ready for Dashboard consumption

        Raises:
            ValueError: If unified output is None or missing required fields
        """
        if unified is None:
            raise ValueError("UnifiedNLPOutput cannot be None")

        if not hasattr(unified, "risk_assessment") or unified.risk_assessment is None:
            raise ValueError("UnifiedNLPOutput must have a valid risk_assessment")

        if not hasattr(unified, "findings") or unified.findings is None:
            raise ValueError("UnifiedNLPOutput must have valid findings")

        try:
            return DashboardAnalysisResult(
                projectId=project_id,
                analysisId=unified.assessment_id or str(uuid.uuid4()),
                analyzedAt=unified.timestamp or datetime.utcnow().isoformat() + "Z",
                summary=self._build_summary(unified),
                timeline=self._build_timeline(unified),
                patterns=self._build_patterns(unified),
                riskAssessment=self._build_risk_assessment(unified),
                recommendations=self._build_recommendations(unified),
                speakerProfiles=self._build_speaker_profiles(unified),
            )
        except Exception as e:
            raise ValueError(f"Failed to convert UnifiedNLPOutput: {str(e)}") from e

    def to_dict(self, result: DashboardAnalysisResult) -> Dict[str, Any]:
        """
        Convert DashboardAnalysisResult to dictionary.

        Args:
            result: The dashboard analysis result to convert

        Returns:
            Dictionary representation suitable for JSON serialization

        Raises:
            ValueError: If result is None
        """
        if result is None:
            raise ValueError("DashboardAnalysisResult cannot be None")

        return result.to_dict()

    def _build_summary(self, unified: UnifiedNLPOutput) -> Dict[str, Any]:
        """
        Build the summary section for the Dashboard.

        Args:
            unified: The unified NLP output

        Returns:
            Dictionary containing summary statistics
        """
        # Extract input summary data
        total_messages = 0
        date_range = {"start": "", "end": ""}
        speakers: List[str] = []

        if unified.input_summary:
            total_messages = unified.input_summary.total_messages
            speakers = unified.input_summary.speaker_names or []
            if unified.input_summary.time_span:
                date_range = {
                    "start": unified.input_summary.time_span.get("start", ""),
                    "end": unified.input_summary.time_span.get("end", ""),
                }

        # Calculate overall sentiment
        overall_sentiment = "neutral"
        if unified.linguistic_analysis:
            valence = unified.linguistic_analysis.emotional_valence
            if valence > 0.3:
                overall_sentiment = "positive"
            elif valence < -0.3:
                overall_sentiment = "negative"
            else:
                overall_sentiment = "neutral"

        # Calculate crisis levels
        average_crisis_level = self._score_to_crisis_level(
            unified.risk_assessment.overall_score
        )
        peak_crisis_level = average_crisis_level

        # Check for peak crisis from conversation analysis
        if unified.conversation_analysis and unified.conversation_analysis.high_risk_messages:
            for msg in unified.conversation_analysis.high_risk_messages:
                if isinstance(msg, dict) and "risk_score" in msg:
                    msg_level = self._score_to_crisis_level(msg["risk_score"])
                    peak_crisis_level = max(peak_crisis_level, msg_level)

        # Count flagged messages (messages with detected patterns)
        flagged_messages = 0
        if unified.findings and unified.findings.detected_patterns:
            unique_indices = set()
            for pattern in unified.findings.detected_patterns:
                if pattern.message_index is not None:
                    unique_indices.add(pattern.message_index)
            flagged_messages = len(unique_indices)

        # Extract pattern categories
        patterns_summary: List[str] = []
        if unified.findings and unified.findings.category_scores:
            # Get categories with scores above threshold
            for category, score in unified.findings.category_scores.items():
                if score > 0.3:
                    patterns_summary.append(category)

        return {
            "totalMessages": total_messages,
            "dateRange": date_range,
            "speakers": speakers,
            "overallSentiment": overall_sentiment,
            "averageCrisisLevel": average_crisis_level,
            "peakCrisisLevel": peak_crisis_level,
            "flaggedMessages": flagged_messages,
            "patterns": patterns_summary,
        }

    def _build_timeline(self, unified: UnifiedNLPOutput) -> List[Dict[str, Any]]:
        """
        Build timeline data for visualization.

        Args:
            unified: The unified NLP output

        Returns:
            List of timeline data points
        """
        timeline: List[Dict[str, Any]] = []

        # Build timeline from conversation analysis progression events
        if unified.conversation_analysis:
            # Add progression events
            for event in unified.conversation_analysis.progression_events or []:
                if isinstance(event, dict):
                    timeline_entry = {
                        "timestamp": event.get("timestamp", ""),
                        "crisisLevel": self._score_to_crisis_level(
                            event.get("risk_score", 0.0)
                        ),
                        "sentiment": event.get("sentiment", "neutral"),
                        "event": event.get("description", event.get("event", "")),
                    }
                    timeline.append(timeline_entry)

            # Add escalation points
            for escalation in unified.conversation_analysis.escalation_points or []:
                if isinstance(escalation, dict):
                    timeline_entry = {
                        "timestamp": escalation.get("timestamp", ""),
                        "crisisLevel": self._score_to_crisis_level(
                            escalation.get("severity", 0.7)
                        ),
                        "sentiment": "negative",
                        "event": f"Escalation: {escalation.get('trigger', 'Unknown')}",
                    }
                    timeline.append(timeline_entry)

        # If no conversation analysis, build from detected patterns
        if not timeline and unified.findings and unified.findings.detected_patterns:
            # Group patterns by message index to create timeline entries
            patterns_by_index: Dict[int, List[DetectedPattern]] = {}
            for pattern in unified.findings.detected_patterns:
                idx = pattern.message_index or 0
                if idx not in patterns_by_index:
                    patterns_by_index[idx] = []
                patterns_by_index[idx].append(pattern)

            for idx in sorted(patterns_by_index.keys()):
                patterns = patterns_by_index[idx]
                max_severity = max(p.severity for p in patterns)
                categories = list(set(p.category for p in patterns))

                timeline.append(
                    {
                        "timestamp": "",  # Would need message timestamps
                        "crisisLevel": self._score_to_crisis_level(max_severity),
                        "sentiment": "negative" if max_severity > 0.5 else "neutral",
                        "event": f"Patterns detected: {', '.join(categories[:3])}",
                    }
                )

        return timeline

    def _build_patterns(self, unified: UnifiedNLPOutput) -> List[Dict[str, Any]]:
        """
        Build patterns list for the Dashboard.

        Args:
            unified: The unified NLP output

        Returns:
            List of pattern dictionaries
        """
        patterns: List[Dict[str, Any]] = []

        if not unified.findings or not unified.findings.detected_patterns:
            return patterns

        # Group patterns by category and subcategory for aggregation
        pattern_groups: Dict[str, Dict[str, Any]] = {}

        for pattern in unified.findings.detected_patterns:
            key = f"{pattern.category}:{pattern.subcategory or 'general'}"

            if key not in pattern_groups:
                pattern_groups[key] = {
                    "id": pattern.pattern_id or str(uuid.uuid4()),
                    "type": pattern.category,
                    "subcategory": pattern.subcategory or "",
                    "severity": pattern.severity,
                    "confidence": pattern.confidence,
                    "count": 0,
                    "examples": [],
                    "messageIndices": [],
                    "total_severity": 0.0,
                    "total_confidence": 0.0,
                }

            group = pattern_groups[key]
            group["count"] += 1
            group["total_severity"] += pattern.severity
            group["total_confidence"] += pattern.confidence

            # Add example if under limit
            if len(group["examples"]) < 3 and pattern.matched_text:
                group["examples"].append(pattern.matched_text)

            # Track message indices
            if pattern.message_index is not None:
                if pattern.message_index not in group["messageIndices"]:
                    group["messageIndices"].append(pattern.message_index)

        # Convert groups to output format with averaged scores
        for group in pattern_groups.values():
            count = group["count"]
            patterns.append(
                {
                    "id": group["id"],
                    "type": group["type"],
                    "subcategory": group["subcategory"],
                    "severity": round(group["total_severity"] / count, 3),
                    "confidence": round(group["total_confidence"] / count, 3),
                    "count": count,
                    "examples": group["examples"],
                    "messageIndices": sorted(group["messageIndices"]),
                }
            )

        # Sort by severity descending
        patterns.sort(key=lambda p: p["severity"], reverse=True)

        return patterns

    def _build_risk_assessment(self, unified: UnifiedNLPOutput) -> Dict[str, Any]:
        """
        Build risk assessment section for the Dashboard.

        Args:
            unified: The unified NLP output

        Returns:
            Dictionary containing risk assessment data
        """
        risk = unified.risk_assessment

        # Build risk factors list
        risk_factors: List[Dict[str, Any]] = []
        for rf in risk.risk_factors or []:
            if isinstance(rf, RiskFactor):
                risk_factors.append(
                    {
                        "factor": rf.factor,
                        "severity": rf.severity,
                        "evidence": rf.evidence or "",
                    }
                )
            elif isinstance(rf, dict):
                risk_factors.append(
                    {
                        "factor": rf.get("factor", "Unknown"),
                        "severity": rf.get("severity", 0.5),
                        "evidence": rf.get("evidence", ""),
                    }
                )

        # Build protective factors list
        protective_factors: List[Dict[str, Any]] = []
        for pf in risk.protective_factors or []:
            if isinstance(pf, ProtectiveFactor):
                protective_factors.append(
                    {
                        "factor": pf.factor,
                        "strength": pf.strength,
                        "evidence": pf.evidence or "",
                    }
                )
            elif isinstance(pf, dict):
                protective_factors.append(
                    {
                        "factor": pf.get("factor", "Unknown"),
                        "strength": pf.get("strength", 0.5),
                        "evidence": pf.get("evidence", ""),
                    }
                )

        return {
            "overallRisk": self._risk_level_to_string(risk.risk_level),
            "score": round(risk.overall_score, 3),
            "confidence": round(risk.confidence, 3),
            "trajectory": risk.risk_trajectory or "unknown",
            "requiresImmediateAction": risk.requires_immediate_action,
            "riskFactors": risk_factors,
            "protectiveFactors": protective_factors,
        }

    def _build_recommendations(self, unified: UnifiedNLPOutput) -> List[Dict[str, Any]]:
        """
        Build recommendations list for the Dashboard.

        Args:
            unified: The unified NLP output

        Returns:
            List of recommendation dictionaries
        """
        recommendations: List[Dict[str, Any]] = []

        if not unified.recommendations:
            return recommendations

        recs = unified.recommendations

        # Add immediate actions (highest priority)
        for idx, action in enumerate(recs.immediate_actions or []):
            recommendations.append(
                {
                    "type": "urgent",
                    "priority": 1,
                    "title": f"Immediate Action {idx + 1}",
                    "description": action,
                }
            )

        # Add clinical referrals
        for referral in recs.clinical_referrals or []:
            priority = 2 if referral.urgency == "immediate" else 3
            recommendations.append(
                {
                    "type": "clinical",
                    "priority": priority,
                    "title": f"Clinical Referral: {referral.referral_type}",
                    "description": referral.rationale or f"Referral for {referral.referral_type}",
                }
            )

        # Add therapeutic interventions
        for intervention in recs.therapeutic_interventions or []:
            recommendations.append(
                {
                    "type": "therapeutic",
                    "priority": 4,
                    "title": intervention.intervention,
                    "description": f"Modality: {intervention.modality or 'Unspecified'}, Target: {intervention.target or 'General'}",
                }
            )

        # Add safety planning items
        for idx, item in enumerate(recs.safety_planning or []):
            recommendations.append(
                {
                    "type": "safety",
                    "priority": 2,
                    "title": f"Safety Plan Item {idx + 1}",
                    "description": item,
                }
            )

        # Add protective factors to strengthen
        for factor in recs.protective_factors_to_strengthen or []:
            recommendations.append(
                {
                    "type": "supportive",
                    "priority": 5,
                    "title": "Strengthen Protective Factor",
                    "description": factor,
                }
            )

        # Sort by priority
        recommendations.sort(key=lambda r: r["priority"])

        return recommendations

    def _build_speaker_profiles(
        self, unified: UnifiedNLPOutput
    ) -> Dict[str, Dict[str, Any]]:
        """
        Build speaker profiles section for the Dashboard.

        Args:
            unified: The unified NLP output

        Returns:
            Dictionary mapping speaker names to their profile data
        """
        profiles: Dict[str, Dict[str, Any]] = {}

        if not unified.speaker_profiles:
            return profiles

        for speaker_name, profile in unified.speaker_profiles.items():
            if isinstance(profile, SpeakerProfile):
                profile_dict = {
                    "name": profile.speaker_name,
                    "messageCount": profile.message_count,
                    "patternCount": profile.pattern_count,
                    "riskLevel": self._risk_level_to_string(profile.risk_level),
                    "primaryConcerns": profile.primary_concerns or [],
                    "categoryScores": profile.category_scores or {},
                }

                # Add clinical indicators if present
                if profile.clinical_indicators:
                    profile_dict["clinicalIndicators"] = (
                        profile.clinical_indicators.to_dict()
                    )

                # Add any profile-specific data
                if profile.profile_specific_data:
                    profile_dict["additionalData"] = profile.profile_specific_data

                profiles[speaker_name] = profile_dict

            elif isinstance(profile, dict):
                # Handle case where profile is already a dict
                profiles[speaker_name] = {
                    "name": profile.get("speaker_name", speaker_name),
                    "messageCount": profile.get("message_count", 0),
                    "patternCount": profile.get("pattern_count", 0),
                    "riskLevel": self._risk_level_to_string(
                        profile.get("risk_level", "no_risk")
                    ),
                    "primaryConcerns": profile.get("primary_concerns", []),
                    "categoryScores": profile.get("category_scores", {}),
                }

        return profiles

    @staticmethod
    def _score_to_crisis_level(score: float) -> int:
        """
        Convert a 0-1 normalized score to a 1-10 crisis level.

        Args:
            score: Normalized score between 0 and 1

        Returns:
            Integer crisis level from 1 to 10
        """
        if score is None or score < 0:
            return 1
        if score > 1:
            return 10

        # Map 0-1 to 1-10 with rounding
        # 0.0 -> 1, 0.11 -> 2, 0.22 -> 3, etc.
        level = int(score * 9) + 1
        return min(max(level, 1), 10)

    @staticmethod
    def _risk_level_to_string(level: str) -> str:
        """
        Map internal risk level codes to display strings.

        Args:
            level: Internal risk level code (no_risk, low, moderate, high, critical, imminent)

        Returns:
            Human-readable risk level string
        """
        if level is None:
            return "Unknown"

        level_lower = level.lower().strip()

        mappings = {
            "no_risk": "No Risk",
            "none": "No Risk",
            "minimal": "Minimal",
            "low": "Low",
            "moderate": "Moderate",
            "medium": "Moderate",
            "high": "High",
            "critical": "Critical",
            "severe": "Critical",
            "imminent": "Imminent",
            "immediate": "Imminent",
            "emergency": "Imminent",
        }

        return mappings.get(level_lower, level.title())


# =============================================================================
# EXPORTS
# =============================================================================

__all__ = [
    "DashboardAnalysisResult",
    "DashboardOutputAdapter",
]
