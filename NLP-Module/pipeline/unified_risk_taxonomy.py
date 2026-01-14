#!/usr/bin/env python3
"""
Unified Risk Level Taxonomy (P2-002 Resolution)

Standardizes risk levels across all modules to a unified 5-level system.
Provides mapping functions for converting 4-level systems to 5-level.

Risk Levels (0-1 score ranges):
1. MINIMAL (0.0-0.2): No significant risk indicators
2. LOW (0.2-0.4): Minor risk indicators, routine monitoring
3. MODERATE (0.4-0.6): Concerning indicators, elevated monitoring
4. HIGH (0.6-0.8): Significant risk, priority intervention
5. CRITICAL (0.8-1.0): Immediate risk, urgent intervention

This module resolves the inconsistency between 4-level and 5-level systems
by providing a canonical 5-level taxonomy with clear thresholds.
"""

import logging
from typing import Dict, Any, Optional, Union, List, Tuple
from dataclasses import dataclass, field
from enum import Enum, auto

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """Unified 5-level risk taxonomy"""
    MINIMAL = "minimal"      # 0.0-0.2
    LOW = "low"              # 0.2-0.4
    MODERATE = "moderate"    # 0.4-0.6
    HIGH = "high"            # 0.6-0.8
    CRITICAL = "critical"    # 0.8-1.0
    UNKNOWN = "unknown"      # No data available

    @classmethod
    def from_score(cls, score: float) -> 'RiskLevel':
        """Convert numeric score (0-1) to RiskLevel"""
        if score < 0 or score > 1:
            logger.warning(f"Risk score {score} outside valid range [0,1], clamping")
            score = max(0.0, min(1.0, score))

        if score >= 0.8:
            return cls.CRITICAL
        elif score >= 0.6:
            return cls.HIGH
        elif score >= 0.4:
            return cls.MODERATE
        elif score >= 0.2:
            return cls.LOW
        else:
            return cls.MINIMAL

    @property
    def score_range(self) -> Tuple[float, float]:
        """Get the score range for this risk level"""
        ranges = {
            RiskLevel.MINIMAL: (0.0, 0.2),
            RiskLevel.LOW: (0.2, 0.4),
            RiskLevel.MODERATE: (0.4, 0.6),
            RiskLevel.HIGH: (0.6, 0.8),
            RiskLevel.CRITICAL: (0.8, 1.0),
            RiskLevel.UNKNOWN: (0.0, 0.0)
        }
        return ranges.get(self, (0.0, 0.0))

    @property
    def midpoint_score(self) -> float:
        """Get the midpoint score for this risk level"""
        low, high = self.score_range
        return (low + high) / 2

    @property
    def intervention_priority(self) -> str:
        """Get intervention priority for this risk level"""
        priorities = {
            RiskLevel.MINIMAL: "routine",
            RiskLevel.LOW: "routine",
            RiskLevel.MODERATE: "elevated",
            RiskLevel.HIGH: "priority",
            RiskLevel.CRITICAL: "urgent",
            RiskLevel.UNKNOWN: "assessment_required"
        }
        return priorities.get(self, "routine")

    @property
    def requires_clinical_review(self) -> bool:
        """Check if this risk level requires clinical review"""
        return self in (RiskLevel.HIGH, RiskLevel.CRITICAL)

    def __gt__(self, other: 'RiskLevel') -> bool:
        order = [RiskLevel.MINIMAL, RiskLevel.LOW, RiskLevel.MODERATE,
                 RiskLevel.HIGH, RiskLevel.CRITICAL]
        if self not in order or other not in order:
            return False
        return order.index(self) > order.index(other)

    def __ge__(self, other: 'RiskLevel') -> bool:
        return self == other or self > other

    def __lt__(self, other: 'RiskLevel') -> bool:
        return other > self

    def __le__(self, other: 'RiskLevel') -> bool:
        return self == other or self < other


# Risk level thresholds for unified system
RISK_THRESHOLDS = {
    RiskLevel.MINIMAL: 0.2,
    RiskLevel.LOW: 0.4,
    RiskLevel.MODERATE: 0.6,
    RiskLevel.HIGH: 0.8,
    RiskLevel.CRITICAL: 1.0
}


@dataclass
class RiskLevelMapping:
    """Mapping configuration for converting between risk systems"""
    source_system: str
    source_levels: List[str]
    target_mapping: Dict[str, RiskLevel]


# Mappings from various 4-level systems to unified 5-level
FOUR_TO_FIVE_LEVEL_MAPPINGS = {
    # Legacy system: low, moderate, high, critical
    "legacy_4level_v1": RiskLevelMapping(
        source_system="legacy_4level_v1",
        source_levels=["low", "moderate", "high", "critical"],
        target_mapping={
            "low": RiskLevel.LOW,           # 4-level "low" -> 5-level "low"
            "moderate": RiskLevel.MODERATE,  # 4-level "moderate" -> 5-level "moderate"
            "high": RiskLevel.HIGH,          # 4-level "high" -> 5-level "high"
            "critical": RiskLevel.CRITICAL   # 4-level "critical" -> 5-level "critical"
        }
    ),
    # System without "minimal": none, low, high, critical
    "legacy_4level_v2": RiskLevelMapping(
        source_system="legacy_4level_v2",
        source_levels=["none", "low", "high", "critical"],
        target_mapping={
            "none": RiskLevel.MINIMAL,       # "none" -> "minimal"
            "low": RiskLevel.LOW,
            "high": RiskLevel.HIGH,
            "critical": RiskLevel.CRITICAL
        }
    ),
    # Risk scorer original: low, moderate, high, critical
    "risk_scorer_v1": RiskLevelMapping(
        source_system="risk_scorer_v1",
        source_levels=["low", "moderate", "high", "critical"],
        target_mapping={
            "low": RiskLevel.LOW,
            "moderate": RiskLevel.MODERATE,
            "high": RiskLevel.HIGH,
            "critical": RiskLevel.CRITICAL
        }
    ),
    # String-based systems
    "string_based": RiskLevelMapping(
        source_system="string_based",
        source_levels=["unknown", "low", "medium", "high"],
        target_mapping={
            "unknown": RiskLevel.UNKNOWN,
            "low": RiskLevel.LOW,
            "medium": RiskLevel.MODERATE,   # "medium" -> "moderate"
            "high": RiskLevel.HIGH
        }
    )
}


def convert_risk_level(
    source_level: Union[str, float, None],
    source_system: Optional[str] = None
) -> RiskLevel:
    """
    Convert any risk level representation to unified RiskLevel.

    Args:
        source_level: Original risk level (string or float score)
        source_system: Optional source system identifier for mapping

    Returns:
        RiskLevel: Unified risk level
    """
    # Handle None
    if source_level is None:
        return RiskLevel.UNKNOWN

    # Handle numeric scores
    if isinstance(source_level, (int, float)):
        return RiskLevel.from_score(float(source_level))

    # Handle string values
    source_str = str(source_level).lower().strip()

    # Direct mapping to unified levels
    direct_mapping = {
        "minimal": RiskLevel.MINIMAL,
        "low": RiskLevel.LOW,
        "moderate": RiskLevel.MODERATE,
        "medium": RiskLevel.MODERATE,  # Common alias
        "high": RiskLevel.HIGH,
        "critical": RiskLevel.CRITICAL,
        "severe": RiskLevel.CRITICAL,  # Common alias
        "extreme": RiskLevel.CRITICAL, # Common alias
        "unknown": RiskLevel.UNKNOWN,
        "none": RiskLevel.MINIMAL,
        "n/a": RiskLevel.UNKNOWN,
        "": RiskLevel.UNKNOWN
    }

    if source_str in direct_mapping:
        return direct_mapping[source_str]

    # Try source-system-specific mapping
    if source_system and source_system in FOUR_TO_FIVE_LEVEL_MAPPINGS:
        mapping = FOUR_TO_FIVE_LEVEL_MAPPINGS[source_system]
        if source_str in mapping.target_mapping:
            return mapping.target_mapping[source_str]

    # Fallback: try fuzzy matching
    logger.warning(f"Unknown risk level '{source_level}' from system '{source_system}', defaulting to UNKNOWN")
    return RiskLevel.UNKNOWN


def convert_score_to_risk_level(score: float) -> RiskLevel:
    """
    Convert numeric risk score to unified RiskLevel.

    Args:
        score: Risk score (0.0 to 1.0)

    Returns:
        RiskLevel: Corresponding unified risk level
    """
    return RiskLevel.from_score(score)


def normalize_risk_score(
    score: float,
    source_min: float = 0.0,
    source_max: float = 1.0
) -> float:
    """
    Normalize a risk score to the standard 0-1 range.

    Args:
        score: Original score
        source_min: Minimum value in source range
        source_max: Maximum value in source range

    Returns:
        float: Normalized score (0.0 to 1.0)
    """
    if source_max == source_min:
        return 0.0

    normalized = (score - source_min) / (source_max - source_min)
    return max(0.0, min(1.0, normalized))


@dataclass
class UnifiedRiskAssessment:
    """
    Unified risk assessment container with standardized fields.

    This replaces the various RiskAssessment classes with a single
    standardized structure using the unified 5-level taxonomy.
    """
    # Risk levels (unified 5-level)
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    risk_score: float = 0.0  # 0.0 to 1.0

    # Component scores
    grooming_risk: float = 0.0
    manipulation_risk: float = 0.0
    deception_risk: float = 0.0
    hostility_risk: float = 0.0
    clinical_risk: float = 0.0  # New: clinical psychology risk

    # Component risk levels
    grooming_level: RiskLevel = RiskLevel.UNKNOWN
    manipulation_level: RiskLevel = RiskLevel.UNKNOWN
    deception_level: RiskLevel = RiskLevel.UNKNOWN
    hostility_level: RiskLevel = RiskLevel.UNKNOWN
    clinical_level: RiskLevel = RiskLevel.UNKNOWN

    # Primary concern
    primary_concern: Optional[str] = None
    secondary_concerns: List[str] = field(default_factory=list)

    # Confidence
    confidence_score: float = 0.0
    confidence_level: str = "unknown"  # very_high, high, medium, low, very_low

    # Intervention
    intervention_priority: str = "routine"
    requires_clinical_review: bool = False
    immediate_danger: bool = False

    # Evidence
    evidence_count: int = 0
    cross_validated: bool = False

    # Metadata
    assessment_quality: str = "unknown"  # excellent, good, fair, limited

    def update_risk_levels(self):
        """Update all component risk levels from scores"""
        self.grooming_level = RiskLevel.from_score(self.grooming_risk)
        self.manipulation_level = RiskLevel.from_score(self.manipulation_risk)
        self.deception_level = RiskLevel.from_score(self.deception_risk)
        self.hostility_level = RiskLevel.from_score(self.hostility_risk)
        self.clinical_level = RiskLevel.from_score(self.clinical_risk)
        self.risk_level = RiskLevel.from_score(self.risk_score)

        # Update intervention requirements
        self.intervention_priority = self.risk_level.intervention_priority
        self.requires_clinical_review = self.risk_level.requires_clinical_review

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'risk_level': self.risk_level.value,
            'risk_score': self.risk_score,
            'grooming_risk': self.grooming_risk,
            'manipulation_risk': self.manipulation_risk,
            'deception_risk': self.deception_risk,
            'hostility_risk': self.hostility_risk,
            'clinical_risk': self.clinical_risk,
            'grooming_level': self.grooming_level.value,
            'manipulation_level': self.manipulation_level.value,
            'deception_level': self.deception_level.value,
            'hostility_level': self.hostility_level.value,
            'clinical_level': self.clinical_level.value,
            'primary_concern': self.primary_concern,
            'secondary_concerns': self.secondary_concerns,
            'confidence_score': self.confidence_score,
            'confidence_level': self.confidence_level,
            'intervention_priority': self.intervention_priority,
            'requires_clinical_review': self.requires_clinical_review,
            'immediate_danger': self.immediate_danger,
            'evidence_count': self.evidence_count,
            'cross_validated': self.cross_validated,
            'assessment_quality': self.assessment_quality
        }

    @classmethod
    def from_legacy_assessment(cls, legacy: Any) -> 'UnifiedRiskAssessment':
        """
        Convert legacy RiskAssessment to UnifiedRiskAssessment.

        Args:
            legacy: Legacy RiskAssessment object

        Returns:
            UnifiedRiskAssessment with converted values
        """
        assessment = cls()

        # Extract scores
        if hasattr(legacy, 'grooming_risk'):
            assessment.grooming_risk = getattr(legacy, 'grooming_risk', 0.0)
        if hasattr(legacy, 'manipulation_risk'):
            assessment.manipulation_risk = getattr(legacy, 'manipulation_risk', 0.0)
        if hasattr(legacy, 'deception_risk'):
            assessment.deception_risk = getattr(legacy, 'deception_risk', 0.0)
        if hasattr(legacy, 'hostility_risk'):
            assessment.hostility_risk = getattr(legacy, 'hostility_risk', 0.0)

        # Extract overall risk
        if hasattr(legacy, 'overall_risk'):
            assessment.risk_score = getattr(legacy, 'overall_risk', 0.0)
        elif hasattr(legacy, 'weighted_risk'):
            assessment.risk_score = getattr(legacy, 'weighted_risk', 0.0)

        # Convert risk level
        if hasattr(legacy, 'risk_level'):
            legacy_level = getattr(legacy, 'risk_level', 'unknown')
            assessment.risk_level = convert_risk_level(legacy_level, 'risk_scorer_v1')
        else:
            assessment.risk_level = RiskLevel.from_score(assessment.risk_score)

        # Extract other fields
        if hasattr(legacy, 'primary_concern'):
            assessment.primary_concern = getattr(legacy, 'primary_concern', None)
        if hasattr(legacy, 'secondary_concerns'):
            assessment.secondary_concerns = getattr(legacy, 'secondary_concerns', [])
        if hasattr(legacy, 'assessment_confidence'):
            assessment.confidence_score = getattr(legacy, 'assessment_confidence', 0.0)
        if hasattr(legacy, 'immediate_danger'):
            assessment.immediate_danger = getattr(legacy, 'immediate_danger', False)
        if hasattr(legacy, 'intervention_priority'):
            assessment.intervention_priority = getattr(legacy, 'intervention_priority', 'routine')

        # Update derived fields
        assessment.update_risk_levels()

        return assessment


def get_risk_level_display(level: RiskLevel) -> Dict[str, Any]:
    """
    Get display information for a risk level.

    Args:
        level: RiskLevel enum value

    Returns:
        Dict with display properties
    """
    display_info = {
        RiskLevel.MINIMAL: {
            'label': 'Minimal',
            'color': '#22c55e',  # Green
            'icon': 'check-circle',
            'description': 'No significant risk indicators detected'
        },
        RiskLevel.LOW: {
            'label': 'Low',
            'color': '#84cc16',  # Lime
            'icon': 'info-circle',
            'description': 'Minor risk indicators, routine monitoring recommended'
        },
        RiskLevel.MODERATE: {
            'label': 'Moderate',
            'color': '#eab308',  # Yellow
            'icon': 'alert-triangle',
            'description': 'Concerning indicators present, elevated monitoring advised'
        },
        RiskLevel.HIGH: {
            'label': 'High',
            'color': '#f97316',  # Orange
            'icon': 'alert-circle',
            'description': 'Significant risk indicators, priority intervention needed'
        },
        RiskLevel.CRITICAL: {
            'label': 'Critical',
            'color': '#ef4444',  # Red
            'icon': 'x-circle',
            'description': 'Immediate risk detected, urgent intervention required'
        },
        RiskLevel.UNKNOWN: {
            'label': 'Unknown',
            'color': '#6b7280',  # Gray
            'icon': 'help-circle',
            'description': 'Insufficient data for risk assessment'
        }
    }

    return display_info.get(level, display_info[RiskLevel.UNKNOWN])


# Utility functions for common conversions
def risk_score_to_percentage(score: float) -> int:
    """Convert 0-1 score to percentage (0-100)"""
    return int(round(score * 100))


def percentage_to_risk_score(percentage: int) -> float:
    """Convert percentage (0-100) to 0-1 score"""
    return max(0.0, min(1.0, percentage / 100.0))


def aggregate_risk_scores(
    scores: List[float],
    weights: Optional[List[float]] = None,
    method: str = 'weighted_average'
) -> float:
    """
    Aggregate multiple risk scores into a single score.

    Args:
        scores: List of risk scores (0-1)
        weights: Optional weights for each score
        method: Aggregation method ('weighted_average', 'max', 'min', 'mean')

    Returns:
        float: Aggregated risk score
    """
    if not scores:
        return 0.0

    # Filter out None/invalid values
    valid_scores = [s for s in scores if s is not None and 0 <= s <= 1]
    if not valid_scores:
        return 0.0

    if method == 'max':
        return max(valid_scores)
    elif method == 'min':
        return min(valid_scores)
    elif method == 'mean':
        return sum(valid_scores) / len(valid_scores)
    elif method == 'weighted_average':
        if weights is None:
            weights = [1.0] * len(valid_scores)

        # Ensure weights match scores length
        weights = weights[:len(valid_scores)]
        while len(weights) < len(valid_scores):
            weights.append(1.0)

        total_weight = sum(weights)
        if total_weight == 0:
            return sum(valid_scores) / len(valid_scores)

        weighted_sum = sum(s * w for s, w in zip(valid_scores, weights))
        return weighted_sum / total_weight
    else:
        return sum(valid_scores) / len(valid_scores)


logger.info("Unified Risk Taxonomy loaded - 5-level system: MINIMAL, LOW, MODERATE, HIGH, CRITICAL")
