#!/usr/bin/env python3
"""
Explainability Module for Clinical Findings (XAI)
Implements P3-004: Explanation Generation - Implement XAI for clinical findings

Provides:
- Decision path tracking for all analysis results
- Human-readable explanation generation
- Confidence reasoning with supporting evidence
- Feature attribution for model decisions
- Clinical finding justification
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Set
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class ExplanationType(Enum):
    """Types of explanations provided"""
    RULE_BASED = "rule_based"           # Pattern/keyword matches
    STATISTICAL = "statistical"          # Statistical thresholds
    CONTEXTUAL = "contextual"            # Context-based reasoning
    COMPARATIVE = "comparative"          # Comparison with baselines
    TEMPORAL = "temporal"                # Time-based patterns
    AGGREGATE = "aggregate"              # Combined from multiple sources
    CLINICAL = "clinical"                # Clinical framework-based


class ConfidenceLevel(Enum):
    """Confidence levels for findings"""
    VERY_HIGH = "very_high"     # 90%+
    HIGH = "high"               # 75-90%
    MODERATE = "moderate"       # 50-75%
    LOW = "low"                 # 25-50%
    VERY_LOW = "very_low"       # <25%


@dataclass
class EvidenceItem:
    """A piece of evidence supporting a finding"""
    evidence_type: str              # keyword, pattern, score, etc.
    source: str                     # Which analyzer produced this
    value: Any                      # The actual evidence value
    weight: float                   # Importance weight (0-1)
    text_snippet: Optional[str] = None  # Relevant text excerpt
    message_index: Optional[int] = None


@dataclass
class DecisionPoint:
    """A decision point in the analysis process"""
    step_name: str
    input_value: Any
    threshold: Optional[float] = None
    comparison: Optional[str] = None  # >, <, ==, contains, etc.
    result: bool = True
    contribution: float = 0.0  # How much this contributed to final decision


@dataclass
class ExplanationResult:
    """Complete explanation for a finding"""
    finding_type: str
    finding_value: Any
    confidence: float
    confidence_level: ConfidenceLevel

    # Human-readable explanations
    summary: str                        # One-line summary
    detailed_explanation: str           # Full explanation
    key_factors: List[str]              # Main contributing factors

    # Evidence and reasoning
    evidence: List[EvidenceItem] = field(default_factory=list)
    decision_path: List[DecisionPoint] = field(default_factory=list)
    explanation_type: ExplanationType = ExplanationType.RULE_BASED

    # Additional context
    supporting_quotes: List[str] = field(default_factory=list)
    alternative_interpretations: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)

    # Metadata
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    analyzer_version: str = "1.0.0"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'finding_type': self.finding_type,
            'finding_value': self.finding_value,
            'confidence': self.confidence,
            'confidence_level': self.confidence_level.value,
            'summary': self.summary,
            'detailed_explanation': self.detailed_explanation,
            'key_factors': self.key_factors,
            'evidence': [
                {
                    'type': e.evidence_type,
                    'source': e.source,
                    'value': e.value,
                    'weight': e.weight
                }
                for e in self.evidence
            ],
            'decision_path': [
                {
                    'step': dp.step_name,
                    'result': dp.result,
                    'contribution': dp.contribution
                }
                for dp in self.decision_path
            ],
            'supporting_quotes': self.supporting_quotes,
            'limitations': self.limitations,
            'timestamp': self.timestamp
        }


class ExplanationTracker:
    """
    Tracks decision paths and generates explanations during analysis.

    Use as a context manager to track decisions within an analysis pass.
    """

    def __init__(self, finding_type: str, analyzer_name: str):
        """Initialize explanation tracker.

        Args:
            finding_type: Type of finding being tracked
            analyzer_name: Name of the analyzer
        """
        self.finding_type = finding_type
        self.analyzer_name = analyzer_name
        self.decision_points: List[DecisionPoint] = []
        self.evidence: List[EvidenceItem] = []
        self.key_factors: Set[str] = set()

    def record_decision(
        self,
        step_name: str,
        input_value: Any,
        threshold: Optional[float] = None,
        comparison: Optional[str] = None,
        result: bool = True,
        contribution: float = 0.0
    ) -> None:
        """Record a decision point.

        Args:
            step_name: Name of the decision step
            input_value: Input to the decision
            threshold: Threshold used (if any)
            comparison: Comparison operator used
            result: Result of the decision
            contribution: Contribution to final score
        """
        self.decision_points.append(DecisionPoint(
            step_name=step_name,
            input_value=input_value,
            threshold=threshold,
            comparison=comparison,
            result=result,
            contribution=contribution
        ))

        if result and contribution > 0.1:
            self.key_factors.add(step_name)

    def add_evidence(
        self,
        evidence_type: str,
        value: Any,
        weight: float = 1.0,
        text_snippet: Optional[str] = None,
        message_index: Optional[int] = None
    ) -> None:
        """Add supporting evidence.

        Args:
            evidence_type: Type of evidence
            value: Evidence value
            weight: Importance weight
            text_snippet: Relevant text excerpt
            message_index: Index of relevant message
        """
        self.evidence.append(EvidenceItem(
            evidence_type=evidence_type,
            source=self.analyzer_name,
            value=value,
            weight=weight,
            text_snippet=text_snippet,
            message_index=message_index
        ))

    def add_key_factor(self, factor: str) -> None:
        """Add a key contributing factor.

        Args:
            factor: Description of the factor
        """
        self.key_factors.add(factor)

    def get_decision_path(self) -> List[DecisionPoint]:
        """Get the recorded decision path."""
        return self.decision_points

    def get_evidence(self) -> List[EvidenceItem]:
        """Get all recorded evidence."""
        return self.evidence


class ExplainableAnalysisMixin:
    """
    Mixin class to add explainability to analyzers.

    Add this to analyzer classes to enable explanation generation.
    """

    def __init__(self):
        """Initialize explainability tracking."""
        self._current_tracker: Optional[ExplanationTracker] = None
        self._explanation_history: List[ExplanationResult] = []

    def start_explanation_tracking(self, finding_type: str) -> ExplanationTracker:
        """Start tracking for a new analysis.

        Args:
            finding_type: Type of finding being analyzed

        Returns:
            ExplanationTracker instance
        """
        analyzer_name = self.__class__.__name__
        self._current_tracker = ExplanationTracker(finding_type, analyzer_name)
        return self._current_tracker

    def record_decision(self, *args, **kwargs) -> None:
        """Record a decision point in the current analysis."""
        if self._current_tracker:
            self._current_tracker.record_decision(*args, **kwargs)

    def add_evidence(self, *args, **kwargs) -> None:
        """Add evidence to the current analysis."""
        if self._current_tracker:
            self._current_tracker.add_evidence(*args, **kwargs)


class ExplanationGenerator:
    """
    Generates human-readable explanations for analysis findings.

    Takes raw analysis results and produces clear, understandable
    explanations suitable for clinical and end-user consumption.
    """

    # Templates for different finding types
    EXPLANATION_TEMPLATES = {
        'sentiment': {
            'positive': "The message expresses {strength} positive sentiment, indicating {interpretation}.",
            'negative': "The message expresses {strength} negative sentiment, suggesting {interpretation}.",
            'neutral': "The message has neutral sentiment with no strong emotional indicators."
        },
        'risk': {
            'critical': "Critical risk level detected due to {factors}. Immediate attention recommended.",
            'high': "High risk indicators present: {factors}. Professional review advised.",
            'moderate': "Moderate risk patterns observed: {factors}. Monitor for escalation.",
            'low': "Low risk level. No significant concerning patterns detected."
        },
        'grooming': {
            'high': "Multiple grooming behavior indicators detected: {indicators}.",
            'moderate': "Some patterns consistent with grooming behavior: {indicators}.",
            'low': "No significant grooming indicators detected."
        },
        'manipulation': {
            'high': "Clear manipulation tactics identified: {tactics}.",
            'moderate': "Some manipulative language patterns present: {tactics}.",
            'low': "No significant manipulation indicators found."
        },
        'psychological': {
            'trauma': "Trauma-related language patterns detected: {patterns}.",
            'distortion': "Cognitive distortion patterns observed: {types}.",
            'stress': "Stress indicators present at {level} level."
        }
    }

    # Confidence level thresholds
    CONFIDENCE_THRESHOLDS = {
        ConfidenceLevel.VERY_HIGH: 0.9,
        ConfidenceLevel.HIGH: 0.75,
        ConfidenceLevel.MODERATE: 0.5,
        ConfidenceLevel.LOW: 0.25,
        ConfidenceLevel.VERY_LOW: 0.0
    }

    def __init__(self):
        """Initialize explanation generator."""
        self._explanation_cache: Dict[str, ExplanationResult] = {}

    def generate_explanation(
        self,
        finding_type: str,
        finding_value: Any,
        confidence: float,
        tracker: Optional[ExplanationTracker] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> ExplanationResult:
        """
        Generate a complete explanation for a finding.

        Args:
            finding_type: Type of finding (sentiment, risk, grooming, etc.)
            finding_value: The actual finding value
            confidence: Confidence score (0-1)
            tracker: Optional ExplanationTracker with decision path
            context: Optional additional context

        Returns:
            ExplanationResult with full explanation
        """
        confidence_level = self._get_confidence_level(confidence)
        context = context or {}

        # Get evidence and decision path from tracker
        evidence = tracker.get_evidence() if tracker else []
        decision_path = tracker.get_decision_path() if tracker else []
        key_factors = list(tracker.key_factors) if tracker else []

        # Generate explanations
        summary = self._generate_summary(finding_type, finding_value, context)
        detailed = self._generate_detailed_explanation(
            finding_type, finding_value, evidence, decision_path, context
        )

        # Identify supporting quotes
        supporting_quotes = self._extract_supporting_quotes(evidence)

        # Generate alternative interpretations
        alternatives = self._generate_alternatives(finding_type, finding_value, confidence)

        # Identify limitations
        limitations = self._identify_limitations(finding_type, evidence, confidence)

        # Determine explanation type
        explanation_type = self._determine_explanation_type(evidence, decision_path)

        return ExplanationResult(
            finding_type=finding_type,
            finding_value=finding_value,
            confidence=confidence,
            confidence_level=confidence_level,
            summary=summary,
            detailed_explanation=detailed,
            key_factors=key_factors or self._infer_key_factors(evidence),
            evidence=evidence,
            decision_path=decision_path,
            explanation_type=explanation_type,
            supporting_quotes=supporting_quotes,
            alternative_interpretations=alternatives,
            limitations=limitations
        )

    def _get_confidence_level(self, confidence: float) -> ConfidenceLevel:
        """Convert confidence score to level.

        Args:
            confidence: Confidence score (0-1)

        Returns:
            ConfidenceLevel enum
        """
        for level, threshold in sorted(
            self.CONFIDENCE_THRESHOLDS.items(),
            key=lambda x: x[1],
            reverse=True
        ):
            if confidence >= threshold:
                return level
        return ConfidenceLevel.VERY_LOW

    def _generate_summary(
        self,
        finding_type: str,
        finding_value: Any,
        context: Dict[str, Any]
    ) -> str:
        """Generate one-line summary.

        Args:
            finding_type: Type of finding
            finding_value: Finding value
            context: Additional context

        Returns:
            Summary string
        """
        templates = self.EXPLANATION_TEMPLATES.get(finding_type, {})

        if finding_type == 'sentiment':
            if isinstance(finding_value, (int, float)):
                if finding_value > 0.3:
                    return templates.get('positive', '').format(
                        strength='strong' if finding_value > 0.6 else 'moderate',
                        interpretation='positive emotional state'
                    )
                elif finding_value < -0.3:
                    return templates.get('negative', '').format(
                        strength='strong' if finding_value < -0.6 else 'moderate',
                        interpretation='distress or negative emotional state'
                    )
                return templates.get('neutral', '')

        elif finding_type == 'risk':
            level = finding_value if isinstance(finding_value, str) else 'unknown'
            factors = ', '.join(context.get('factors', ['unspecified']))
            return templates.get(level, f"Risk level: {level}").format(factors=factors)

        elif finding_type == 'grooming':
            level = finding_value if isinstance(finding_value, str) else 'unknown'
            indicators = ', '.join(context.get('indicators', ['unspecified']))
            return templates.get(level, f"Grooming risk: {level}").format(indicators=indicators)

        elif finding_type == 'manipulation':
            level = finding_value if isinstance(finding_value, str) else 'unknown'
            tactics = ', '.join(context.get('tactics', ['unspecified']))
            return templates.get(level, f"Manipulation risk: {level}").format(tactics=tactics)

        return f"{finding_type}: {finding_value}"

    def _generate_detailed_explanation(
        self,
        finding_type: str,
        finding_value: Any,
        evidence: List[EvidenceItem],
        decision_path: List[DecisionPoint],
        context: Dict[str, Any]
    ) -> str:
        """Generate detailed explanation.

        Args:
            finding_type: Type of finding
            finding_value: Finding value
            evidence: Supporting evidence
            decision_path: Decision path taken
            context: Additional context

        Returns:
            Detailed explanation string
        """
        parts = []

        # Start with overview
        parts.append(f"Analysis of {finding_type} resulted in: {finding_value}")

        # Add evidence summary
        if evidence:
            parts.append("\nSupporting evidence:")
            for e in evidence[:5]:  # Top 5 pieces of evidence
                parts.append(f"  - {e.evidence_type}: {e.value} (weight: {e.weight:.2f})")

        # Add decision path summary
        if decision_path:
            key_decisions = [dp for dp in decision_path if dp.contribution > 0.1]
            if key_decisions:
                parts.append("\nKey decision points:")
                for dp in key_decisions[:3]:
                    parts.append(f"  - {dp.step_name}: contributed {dp.contribution:.1%}")

        # Add context-specific details
        if finding_type == 'risk' and 'risk_breakdown' in context:
            parts.append("\nRisk breakdown:")
            for category, score in context['risk_breakdown'].items():
                parts.append(f"  - {category}: {score:.2f}")

        return '\n'.join(parts)

    def _extract_supporting_quotes(self, evidence: List[EvidenceItem]) -> List[str]:
        """Extract supporting quotes from evidence.

        Args:
            evidence: Evidence items

        Returns:
            List of relevant quotes
        """
        quotes = []
        for e in evidence:
            if e.text_snippet and len(e.text_snippet) > 10:
                # Truncate long snippets
                snippet = e.text_snippet[:100] + '...' if len(e.text_snippet) > 100 else e.text_snippet
                quotes.append(f'"{snippet}"')
        return quotes[:5]  # Max 5 quotes

    def _generate_alternatives(
        self,
        finding_type: str,
        finding_value: Any,
        confidence: float
    ) -> List[str]:
        """Generate alternative interpretations.

        Args:
            finding_type: Type of finding
            finding_value: Finding value
            confidence: Confidence score

        Returns:
            List of alternative interpretations
        """
        alternatives = []

        if confidence < 0.7:
            alternatives.append(
                "Due to moderate confidence, alternative interpretations should be considered."
            )

        if finding_type == 'sentiment':
            alternatives.append("Sentiment may be influenced by sarcasm or irony not detected.")

        if finding_type == 'risk':
            alternatives.append(
                "Risk assessment based on text patterns; context may alter interpretation."
            )

        if finding_type == 'grooming':
            alternatives.append(
                "Some patterns may reflect normal relationship dynamics in certain contexts."
            )

        return alternatives

    def _identify_limitations(
        self,
        finding_type: str,
        evidence: List[EvidenceItem],
        confidence: float
    ) -> List[str]:
        """Identify limitations of the analysis.

        Args:
            finding_type: Type of finding
            evidence: Evidence items
            confidence: Confidence score

        Returns:
            List of limitations
        """
        limitations = []

        if len(evidence) < 3:
            limitations.append("Limited evidence available for this finding.")

        if confidence < 0.5:
            limitations.append("Low confidence suggests this finding should be treated with caution.")

        limitations.append(
            "Analysis is based on text patterns only; non-verbal context unavailable."
        )

        limitations.append(
            "Cultural and contextual factors may affect interpretation accuracy."
        )

        return limitations

    def _determine_explanation_type(
        self,
        evidence: List[EvidenceItem],
        decision_path: List[DecisionPoint]
    ) -> ExplanationType:
        """Determine the primary explanation type.

        Args:
            evidence: Evidence items
            decision_path: Decision path

        Returns:
            ExplanationType
        """
        # Count evidence types
        type_counts = defaultdict(int)
        for e in evidence:
            type_counts[e.evidence_type] += 1

        if 'keyword' in type_counts or 'pattern' in type_counts:
            return ExplanationType.RULE_BASED
        elif 'score' in type_counts or 'threshold' in type_counts:
            return ExplanationType.STATISTICAL
        elif 'temporal' in type_counts or 'time' in type_counts:
            return ExplanationType.TEMPORAL
        elif 'clinical' in type_counts:
            return ExplanationType.CLINICAL

        return ExplanationType.AGGREGATE

    def _infer_key_factors(self, evidence: List[EvidenceItem]) -> List[str]:
        """Infer key factors from evidence.

        Args:
            evidence: Evidence items

        Returns:
            List of key factors
        """
        # Sort by weight and get top factors
        sorted_evidence = sorted(evidence, key=lambda e: e.weight, reverse=True)
        return [
            f"{e.evidence_type}: {e.value}"
            for e in sorted_evidence[:5]
        ]


class ClinicalExplanationEnhancer:
    """
    Enhances explanations with clinical context and terminology.

    Provides clinically-appropriate explanations suitable for
    professional review and documentation.
    """

    # Clinical terminology mappings
    CLINICAL_TERMS = {
        'cognitive_distortion': {
            'all_or_nothing': 'dichotomous thinking',
            'catastrophizing': 'magnification/catastrophization',
            'mind_reading': 'arbitrary inference',
            'emotional_reasoning': 'emotional reasoning',
            'should_statements': 'imperatives/should statements'
        },
        'attachment': {
            'anxious': 'anxious-preoccupied attachment pattern',
            'avoidant': 'dismissive-avoidant attachment pattern',
            'disorganized': 'fearful-avoidant/disorganized attachment pattern',
            'secure': 'secure attachment pattern'
        },
        'trauma': {
            'avoidance': 'trauma-related avoidance behaviors',
            'hypervigilance': 'hyperarousal symptoms',
            'dissociation': 'dissociative symptoms',
            'flashback': 'intrusive re-experiencing symptoms'
        }
    }

    # DSM-5/ICD-11 aligned severity levels
    SEVERITY_MAPPINGS = {
        'minimal': {'clinical': 'subclinical', 'severity': 1},
        'mild': {'clinical': 'mild', 'severity': 2},
        'moderate': {'clinical': 'moderate', 'severity': 3},
        'severe': {'clinical': 'severe', 'severity': 4},
        'extreme': {'clinical': 'extreme', 'severity': 5}
    }

    def enhance_explanation(
        self,
        explanation: ExplanationResult,
        clinical_context: Optional[Dict[str, Any]] = None
    ) -> ExplanationResult:
        """
        Enhance explanation with clinical terminology and context.

        Args:
            explanation: Original explanation
            clinical_context: Additional clinical context

        Returns:
            Enhanced ExplanationResult
        """
        clinical_context = clinical_context or {}

        # Enhance summary with clinical terms
        enhanced_summary = self._add_clinical_terminology(
            explanation.summary,
            explanation.finding_type
        )

        # Add clinical considerations
        clinical_considerations = self._generate_clinical_considerations(
            explanation.finding_type,
            explanation.finding_value,
            explanation.confidence
        )

        # Enhance detailed explanation
        enhanced_detailed = explanation.detailed_explanation
        if clinical_considerations:
            enhanced_detailed += "\n\nClinical Considerations:\n"
            enhanced_detailed += '\n'.join(f"- {c}" for c in clinical_considerations)

        # Add clinical limitations
        clinical_limitations = self._add_clinical_limitations(explanation.limitations)

        # Create enhanced result
        return ExplanationResult(
            finding_type=explanation.finding_type,
            finding_value=explanation.finding_value,
            confidence=explanation.confidence,
            confidence_level=explanation.confidence_level,
            summary=enhanced_summary,
            detailed_explanation=enhanced_detailed,
            key_factors=explanation.key_factors,
            evidence=explanation.evidence,
            decision_path=explanation.decision_path,
            explanation_type=ExplanationType.CLINICAL,
            supporting_quotes=explanation.supporting_quotes,
            alternative_interpretations=explanation.alternative_interpretations,
            limitations=clinical_limitations
        )

    def _add_clinical_terminology(self, text: str, finding_type: str) -> str:
        """Add clinical terminology to text.

        Args:
            text: Original text
            finding_type: Type of finding

        Returns:
            Enhanced text
        """
        terms = self.CLINICAL_TERMS.get(finding_type, {})
        enhanced = text

        for common_term, clinical_term in terms.items():
            if common_term.lower() in enhanced.lower():
                # Add clinical term in parentheses
                enhanced = enhanced.replace(
                    common_term,
                    f"{common_term} ({clinical_term})"
                )

        return enhanced

    def _generate_clinical_considerations(
        self,
        finding_type: str,
        finding_value: Any,
        confidence: float
    ) -> List[str]:
        """Generate clinical considerations.

        Args:
            finding_type: Type of finding
            finding_value: Finding value
            confidence: Confidence score

        Returns:
            List of clinical considerations
        """
        considerations = []

        if finding_type == 'cognitive_distortion':
            considerations.append(
                "Consider CBT-based interventions if distortion patterns persist."
            )
            considerations.append(
                "Assess for co-occurring mood or anxiety disorders."
            )

        elif finding_type == 'trauma':
            considerations.append(
                "Trauma-informed care approach recommended."
            )
            considerations.append(
                "Consider referral for specialized trauma assessment."
            )

        elif finding_type == 'attachment':
            considerations.append(
                "Attachment patterns may inform therapeutic approach selection."
            )

        if confidence < 0.6:
            considerations.append(
                "Lower confidence indicates need for comprehensive clinical assessment."
            )

        return considerations

    def _add_clinical_limitations(self, limitations: List[str]) -> List[str]:
        """Add clinical-specific limitations.

        Args:
            limitations: Existing limitations

        Returns:
            Enhanced limitations list
        """
        clinical_limitations = limitations.copy()

        clinical_limitations.extend([
            "Automated analysis cannot replace clinical judgment.",
            "Findings should be integrated with comprehensive clinical assessment.",
            "Cultural competence considerations are essential in interpretation."
        ])

        return clinical_limitations


def create_explanation_generator() -> ExplanationGenerator:
    """Factory function to create an explanation generator.

    Returns:
        ExplanationGenerator instance
    """
    return ExplanationGenerator()


# Alias for backward compatibility
ExplainabilityEngine = ExplanationGenerator
