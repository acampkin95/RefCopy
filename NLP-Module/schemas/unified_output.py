"""
Unified NLP Output Schema Implementation

This module provides:
1. Base dataclasses for unified NLP output format
2. Adapter classes to convert existing analyzer outputs to unified format
3. Validation utilities for schema compliance
4. Backward compatibility helpers for report generation

Version: 1.0.0
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union

logger = logging.getLogger(__name__)


# =============================================================================
# CORE DATA CLASSES
# =============================================================================

@dataclass
class DetectedPattern:
    """
    Unified detected pattern structure.

    All NLP analyzers should convert their pattern matches to this format.
    """
    pattern_id: str
    category: str
    matched_text: str
    severity: float  # 0-1 normalized
    confidence: float  # 0-1 normalized
    subcategory: str = ""
    context_text: str = ""
    message_index: int = 0
    speaker: str = ""
    position: Dict[str, int] = field(default_factory=dict)
    clinical_framework: str = ""
    requires_immediate_action: bool = False
    supporting_evidence: List[str] = field(default_factory=list)
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RiskFactor:
    """Individual risk factor with evidence"""
    factor: str
    severity: float  # 0-1
    evidence: str = ""


@dataclass
class ProtectiveFactor:
    """Individual protective factor with evidence"""
    factor: str
    strength: float  # 0-1
    evidence: str = ""


@dataclass
class RiskAssessment:
    """
    Unified risk assessment structure.

    Uses 6-tier risk classification aligned with clinical frameworks.
    """
    risk_level: str  # no_risk, low, moderate, high, critical, imminent
    overall_score: float  # 0-1
    confidence: float = 0.7
    requires_immediate_action: bool = False
    estimated_urgency: str = "unknown"  # immediate, hours, days, weeks, stable, unknown
    risk_factors: List[RiskFactor] = field(default_factory=list)
    protective_factors: List[ProtectiveFactor] = field(default_factory=list)
    risk_trajectory: str = "unknown"  # escalating, stable, de-escalating, volatile, unknown

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result['risk_factors'] = [asdict(rf) for rf in self.risk_factors]
        result['protective_factors'] = [asdict(pf) for pf in self.protective_factors]
        return result


@dataclass
class ProcessingMetadata:
    """Metadata about analysis processing"""
    processing_time_ms: float
    model_version: str
    patterns_matched: int = 0
    patterns_evaluated: int = 0
    messages_analyzed: int = 0
    characters_processed: int = 0
    confidence_calibration: str = "uncalibrated"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ClinicalScales:
    """Clinical assessment scale scores"""
    c_ssrs_level: Optional[int] = None  # 0-5
    c_ssrs_score: Optional[float] = None  # 0-25
    bhs_score: Optional[int] = None  # 0-20
    ecr_r_anxiety: Optional[float] = None  # 0-1
    ecr_r_avoidance: Optional[float] = None  # 0-1

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class ClinicalIndicators:
    """Clinical framework-aligned indicators"""
    dsm5_criteria: Dict[str, Any] = field(default_factory=dict)
    icd11_dimensions: Dict[str, float] = field(default_factory=dict)
    clinical_scales: ClinicalScales = field(default_factory=ClinicalScales)
    symptom_clusters: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dsm5_criteria": self.dsm5_criteria,
            "icd11_dimensions": self.icd11_dimensions,
            "clinical_scales": self.clinical_scales.to_dict(),
            "symptom_clusters": self.symptom_clusters
        }


@dataclass
class RelationshipDynamics:
    """Interpersonal dynamics analysis"""
    attachment_style: str = "unknown"
    attachment_scores: Dict[str, float] = field(default_factory=dict)
    power_dynamics: str = "unknown"
    communication_patterns: List[str] = field(default_factory=list)
    boundary_health: str = "unclear"
    abuse_indicators: List[Dict[str, Any]] = field(default_factory=list)
    reciprocity_score: float = 0.5

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LinguisticAnalysis:
    """Language and communication analysis"""
    emotional_valence: float = 0.0  # -1 to 1
    emotional_intensity: float = 0.0  # 0 to 1
    sentiment_label: str = "neutral"
    subjectivity: float = 0.5  # 0 to 1
    cognitive_distortions: List[Dict[str, Any]] = field(default_factory=list)
    dominant_emotions: List[str] = field(default_factory=list)
    linguistic_complexity: Dict[str, float] = field(default_factory=dict)
    coherence_score: float = 0.5
    thought_disorder_markers: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CrisisResource:
    """Crisis intervention resource"""
    name: str
    contact: str
    type: str = "phone"
    available: str = "24/7"


@dataclass
class ClinicalReferral:
    """Clinical referral recommendation"""
    referral_type: str
    urgency: str = "routine"  # immediate, urgent, routine
    rationale: str = ""


@dataclass
class TherapeuticIntervention:
    """Therapeutic intervention recommendation"""
    intervention: str
    modality: str = ""
    target: str = ""


@dataclass
class Recommendations:
    """Clinical and safety recommendations"""
    immediate_actions: List[str] = field(default_factory=list)
    clinical_referrals: List[ClinicalReferral] = field(default_factory=list)
    therapeutic_interventions: List[TherapeuticIntervention] = field(default_factory=list)
    safety_planning: List[str] = field(default_factory=list)
    monitoring_frequency: str = "as_needed"
    crisis_resources: List[CrisisResource] = field(default_factory=list)
    protective_factors_to_strengthen: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "immediate_actions": self.immediate_actions,
            "clinical_referrals": [asdict(r) for r in self.clinical_referrals],
            "therapeutic_interventions": [asdict(t) for t in self.therapeutic_interventions],
            "safety_planning": self.safety_planning,
            "monitoring_frequency": self.monitoring_frequency,
            "crisis_resources": [asdict(c) for c in self.crisis_resources],
            "protective_factors_to_strengthen": self.protective_factors_to_strengthen
        }


@dataclass
class SpeakerProfile:
    """Per-speaker analysis summary"""
    speaker_name: str
    message_count: int = 0
    pattern_count: int = 0
    risk_level: str = "no_risk"
    primary_concerns: List[str] = field(default_factory=list)
    category_scores: Dict[str, float] = field(default_factory=dict)
    clinical_indicators: Optional[ClinicalIndicators] = None
    profile_specific_data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "speaker_name": self.speaker_name,
            "message_count": self.message_count,
            "pattern_count": self.pattern_count,
            "risk_level": self.risk_level,
            "primary_concerns": self.primary_concerns,
            "category_scores": self.category_scores,
            "profile_specific_data": self.profile_specific_data
        }
        if self.clinical_indicators:
            result["clinical_indicators"] = self.clinical_indicators.to_dict()
        return result


@dataclass
class ConversationAnalysis:
    """Conversation-level analysis"""
    overall_risk: str = "no_risk"
    risk_trajectory: str = "unknown"
    progression_events: List[Dict[str, Any]] = field(default_factory=list)
    escalation_points: List[Dict[str, Any]] = field(default_factory=list)
    high_risk_messages: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Findings:
    """All findings from analysis"""
    detected_patterns: List[DetectedPattern] = field(default_factory=list)
    category_scores: Dict[str, float] = field(default_factory=dict)
    primary_findings: List[str] = field(default_factory=list)
    unique_pattern_count: int = 0
    total_pattern_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "detected_patterns": [p.to_dict() for p in self.detected_patterns],
            "category_scores": self.category_scores,
            "primary_findings": self.primary_findings,
            "unique_pattern_count": self.unique_pattern_count,
            "total_pattern_count": self.total_pattern_count
        }


@dataclass
class InputSummary:
    """Summary of input data"""
    total_messages: int = 0
    total_speakers: int = 0
    speaker_names: List[str] = field(default_factory=list)
    time_span: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# =============================================================================
# MAIN UNIFIED OUTPUT CLASS
# =============================================================================

@dataclass
class UnifiedNLPOutput:
    """
    Base unified output class for all NLP analyzers.

    This is the main class that all analyzer outputs should conform to.
    It provides:
    - Standard fields across all analyzers
    - JSON serialization
    - Schema validation support
    - Backward compatibility with report generation

    Example usage:
        output = UnifiedNLPOutput(
            analyzer_type="manipulation_detector",
            processing_metadata=ProcessingMetadata(
                processing_time_ms=45.2,
                model_version="1.0.0",
                patterns_matched=5
            ),
            findings=Findings(
                detected_patterns=[...],
                category_scores={"gaslighting": 0.8}
            ),
            risk_assessment=RiskAssessment(
                risk_level="high",
                overall_score=0.75
            )
        )
        json_output = output.to_json()
    """
    # Required fields
    analyzer_type: str
    processing_metadata: ProcessingMetadata
    findings: Findings
    risk_assessment: RiskAssessment

    # Auto-generated fields
    assessment_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    analyzer_version: str = "1.0.0"
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")

    # Optional sections
    input_summary: Optional[InputSummary] = None
    clinical_indicators: Optional[ClinicalIndicators] = None
    relationship_dynamics: Optional[RelationshipDynamics] = None
    linguistic_analysis: Optional[LinguisticAnalysis] = None
    recommendations: Optional[Recommendations] = None
    speaker_profiles: Dict[str, SpeakerProfile] = field(default_factory=dict)
    conversation_analysis: Optional[ConversationAnalysis] = None
    extensions: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary, excluding None values"""
        result = {
            "assessment_id": self.assessment_id,
            "analyzer_type": self.analyzer_type,
            "analyzer_version": self.analyzer_version,
            "timestamp": self.timestamp,
            "processing_metadata": self.processing_metadata.to_dict(),
            "findings": self.findings.to_dict(),
            "risk_assessment": self.risk_assessment.to_dict()
        }

        if self.input_summary:
            result["input_summary"] = self.input_summary.to_dict()
        if self.clinical_indicators:
            result["clinical_indicators"] = self.clinical_indicators.to_dict()
        if self.relationship_dynamics:
            result["relationship_dynamics"] = self.relationship_dynamics.to_dict()
        if self.linguistic_analysis:
            result["linguistic_analysis"] = self.linguistic_analysis.to_dict()
        if self.recommendations:
            result["recommendations"] = self.recommendations.to_dict()
        if self.speaker_profiles:
            result["speaker_profiles"] = {
                k: v.to_dict() for k, v in self.speaker_profiles.items()
            }
        if self.conversation_analysis:
            result["conversation_analysis"] = self.conversation_analysis.to_dict()
        if self.extensions:
            result["extensions"] = self.extensions

        return result

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=indent, default=str)

    def to_report_format(self) -> Dict[str, Any]:
        """
        Convert to report service expected format for backward compatibility.

        The report_service_v2.py expects:
        - overall_risk_level
        - primary_concerns
        - recommendations
        - sentiment_results.trajectory_points
        """
        recommendations_list = []
        if self.recommendations:
            recommendations_list.extend(self.recommendations.immediate_actions)
            for intervention in self.recommendations.therapeutic_interventions:
                recommendations_list.append(intervention.intervention)

        sentiment_trajectory = []
        if self.linguistic_analysis:
            # If we have conversation analysis, use that for trajectory
            sentiment_trajectory = [self.linguistic_analysis.emotional_valence]

        return {
            "overall_risk_level": self.risk_assessment.risk_level,
            "primary_concerns": self.findings.primary_findings,
            "recommendations": recommendations_list,
            "sentiment_results": {
                "trajectory_points": sentiment_trajectory
            },
            # Include full unified output for advanced templates
            "_unified_output": self.to_dict()
        }


# =============================================================================
# VALIDATION UTILITIES
# =============================================================================

def validate_nlp_output(output: Union[Dict[str, Any], UnifiedNLPOutput],
                        schema_path: Optional[str] = None) -> bool:
    """
    Validate NLP output against unified schema.

    Args:
        output: Dictionary or UnifiedNLPOutput to validate
        schema_path: Path to JSON schema file (optional)

    Returns:
        True if valid, raises exception otherwise
    """
    try:
        import jsonschema
    except ImportError:
        logger.warning("jsonschema not installed, skipping validation")
        return True

    if schema_path is None:
        schema_path = Path(__file__).parent / "unified_nlp_output_v1.json"

    if isinstance(output, UnifiedNLPOutput):
        output = output.to_dict()

    try:
        with open(schema_path) as f:
            schema = json.load(f)

        jsonschema.validate(output, schema)
        return True
    except jsonschema.ValidationError as e:
        logger.error(f"Schema validation failed: {e.message}")
        raise
    except FileNotFoundError:
        logger.warning(f"Schema file not found at {schema_path}, skipping validation")
        return True


def normalize_risk_level(level: str) -> str:
    """
    Normalize risk level strings to standard enum values.

    Handles various formats from different analyzers.
    """
    level_lower = level.lower().strip()

    # Direct mappings
    if level_lower in ("no_risk", "none", "minimal"):
        return "no_risk"
    elif level_lower in ("low",):
        return "low"
    elif level_lower in ("moderate", "medium"):
        return "moderate"
    elif level_lower in ("high",):
        return "high"
    elif level_lower in ("critical", "severe"):
        return "critical"
    elif level_lower in ("imminent", "immediate", "emergency"):
        return "imminent"
    else:
        logger.warning(f"Unknown risk level '{level}', defaulting to 'low'")
        return "low"


def normalize_severity_to_score(severity: str) -> float:
    """
    Convert severity strings to normalized 0-1 scores.
    """
    severity_lower = severity.lower().strip()

    if severity_lower in ("none", "minimal"):
        return 0.1
    elif severity_lower in ("mild", "low"):
        return 0.3
    elif severity_lower in ("moderate", "medium"):
        return 0.6
    elif severity_lower in ("severe", "high"):
        return 0.85
    elif severity_lower in ("critical", "extreme"):
        return 0.95
    else:
        # Try to parse as float
        try:
            return float(severity)
        except ValueError:
            return 0.5


# =============================================================================
# DEFAULT CRISIS RESOURCES
# =============================================================================

DEFAULT_CRISIS_RESOURCES = [
    CrisisResource(
        name="National Suicide Prevention Lifeline (US)",
        contact="Call or text 988",
        type="phone",
        available="24/7"
    ),
    CrisisResource(
        name="Crisis Text Line",
        contact="Text HOME to 741741",
        type="text",
        available="24/7"
    ),
    CrisisResource(
        name="International Association for Suicide Prevention",
        contact="https://www.iasp.info/resources/Crisis_Centres/",
        type="online",
        available="Variable by country"
    ),
    CrisisResource(
        name="Emergency Services",
        contact="911 (US), 999 (UK), 112 (EU)",
        type="phone",
        available="24/7"
    )
]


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
    # Utilities
    "validate_nlp_output",
    "normalize_risk_level",
    "normalize_severity_to_score",
    # Constants
    "DEFAULT_CRISIS_RESOURCES"
]
