#!/usr/bin/env python3
"""
Quality Gates and Clinical Validation (P2-003, P2-004 Resolution)

Implements:
1. Confidence thresholds between passes (P2-003)
2. Clinical quality gates for high-risk findings validation (P2-004)
3. Inter-pass confidence propagation
4. Alert/flag system for low-confidence high-risk findings

Quality Gate Types:
- CONFIDENCE_THRESHOLD: Minimum confidence required to proceed
- CLINICAL_VALIDATION: Required for high-risk clinical findings
- CROSS_VALIDATION: Multiple passes must agree
- EVIDENCE_MINIMUM: Minimum evidence count required
"""

import logging
from typing import Dict, List, Any, Optional, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from .unified_risk_taxonomy import RiskLevel, convert_risk_level
from .confidence_framework import ConfidenceLevel, Evidence, Finding

logger = logging.getLogger(__name__)


class QualityGateType(Enum):
    """Types of quality gates"""
    CONFIDENCE_THRESHOLD = "confidence_threshold"
    CLINICAL_VALIDATION = "clinical_validation"
    CROSS_VALIDATION = "cross_validation"
    EVIDENCE_MINIMUM = "evidence_minimum"
    RISK_ESCALATION = "risk_escalation"


class GateStatus(Enum):
    """Quality gate evaluation status"""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    BYPASSED = "bypassed"  # Gate skipped due to configuration
    NOT_APPLICABLE = "not_applicable"


@dataclass
class QualityGateResult:
    """Result of a quality gate evaluation"""
    gate_name: str
    gate_type: QualityGateType
    status: GateStatus
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def passed(self) -> bool:
        return self.status in (GateStatus.PASSED, GateStatus.BYPASSED)

    @property
    def requires_attention(self) -> bool:
        return self.status in (GateStatus.FAILED, GateStatus.WARNING)


@dataclass
class ConfidencePropagation:
    """
    Tracks confidence propagation between passes.

    Confidence scores are propagated from earlier passes to inform
    later passes. Low confidence in early passes reduces confidence
    in dependent passes.
    """
    source_pass: int
    source_confidence: float
    target_pass: int
    propagation_weight: float = 1.0
    propagated_confidence: float = 0.0

    def calculate_propagated_confidence(self) -> float:
        """Calculate propagated confidence with weight adjustment"""
        self.propagated_confidence = self.source_confidence * self.propagation_weight
        return self.propagated_confidence


# Quality gate configuration
@dataclass
class QualityGateConfig:
    """Configuration for a quality gate"""
    gate_name: str
    gate_type: QualityGateType
    enabled: bool = True
    threshold: float = 0.5
    required_passes: List[int] = field(default_factory=list)
    applies_to_risk_levels: List[RiskLevel] = field(default_factory=list)
    applies_to_passes: List[int] = field(default_factory=list)
    action_on_failure: str = "warn"  # warn, block, flag_for_review


# Default quality gate configurations
DEFAULT_QUALITY_GATES: List[QualityGateConfig] = [
    # Confidence threshold gates
    QualityGateConfig(
        gate_name="minimum_confidence_behavioral",
        gate_type=QualityGateType.CONFIDENCE_THRESHOLD,
        threshold=0.50,
        applies_to_passes=[4, 5, 6],  # Behavioral passes
        action_on_failure="warn"
    ),
    QualityGateConfig(
        gate_name="minimum_confidence_clinical",
        gate_type=QualityGateType.CONFIDENCE_THRESHOLD,
        threshold=0.60,
        applies_to_passes=[21, 22, 23, 24, 25],  # Clinical passes
        action_on_failure="warn"
    ),
    QualityGateConfig(
        gate_name="minimum_confidence_risk",
        gate_type=QualityGateType.CONFIDENCE_THRESHOLD,
        threshold=0.65,
        applies_to_passes=[8, 20],  # Risk assessment, final assessment
        action_on_failure="flag_for_review"
    ),

    # Clinical validation gates
    QualityGateConfig(
        gate_name="clinical_validation_high_risk",
        gate_type=QualityGateType.CLINICAL_VALIDATION,
        threshold=0.70,
        applies_to_risk_levels=[RiskLevel.HIGH, RiskLevel.CRITICAL],
        required_passes=[21, 22, 23, 24, 25],  # All clinical passes
        action_on_failure="flag_for_review"
    ),
    QualityGateConfig(
        gate_name="clinical_validation_trauma",
        gate_type=QualityGateType.CLINICAL_VALIDATION,
        threshold=0.75,
        applies_to_passes=[24],  # Trauma detection
        applies_to_risk_levels=[RiskLevel.MODERATE, RiskLevel.HIGH, RiskLevel.CRITICAL],
        action_on_failure="flag_for_review"
    ),

    # Cross-validation gates
    QualityGateConfig(
        gate_name="cross_validation_behavioral",
        gate_type=QualityGateType.CROSS_VALIDATION,
        threshold=0.60,
        required_passes=[4, 5, 6, 17],  # Behavioral + cross-validation pass
        applies_to_risk_levels=[RiskLevel.HIGH, RiskLevel.CRITICAL],
        action_on_failure="warn"
    ),

    # Evidence minimum gates
    QualityGateConfig(
        gate_name="evidence_minimum_critical",
        gate_type=QualityGateType.EVIDENCE_MINIMUM,
        threshold=3.0,  # Minimum 3 evidence items
        applies_to_risk_levels=[RiskLevel.CRITICAL],
        action_on_failure="flag_for_review"
    ),
    QualityGateConfig(
        gate_name="evidence_minimum_high",
        gate_type=QualityGateType.EVIDENCE_MINIMUM,
        threshold=2.0,  # Minimum 2 evidence items
        applies_to_risk_levels=[RiskLevel.HIGH],
        action_on_failure="warn"
    ),
]


@dataclass
class FlaggedFinding:
    """
    A finding flagged for review due to quality gate concerns.

    This addresses P2-004: Alert/flag system for low-confidence high-risk findings.
    """
    finding_id: str
    finding_type: str
    risk_level: RiskLevel
    confidence_score: float
    confidence_level: ConfidenceLevel
    flagged_reason: str
    gate_results: List[QualityGateResult]
    requires_clinical_review: bool = False
    requires_manual_review: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def is_low_confidence_high_risk(self) -> bool:
        """Check if this is a concerning low-confidence high-risk finding"""
        return (
            self.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL) and
            self.confidence_score < 0.65
        )


class QualityGateEvaluator:
    """
    Evaluates quality gates for pass results.

    Implements inter-pass quality gates with confidence thresholds
    and clinical validation requirements.
    """

    # Confidence thresholds by risk level
    CONFIDENCE_THRESHOLDS = {
        RiskLevel.MINIMAL: 0.30,
        RiskLevel.LOW: 0.40,
        RiskLevel.MODERATE: 0.50,
        RiskLevel.HIGH: 0.65,
        RiskLevel.CRITICAL: 0.75
    }

    def __init__(self, gates: Optional[List[QualityGateConfig]] = None):
        """Initialize quality gate evaluator"""
        self.gates = gates or DEFAULT_QUALITY_GATES
        self.gate_results: List[QualityGateResult] = []
        self.flagged_findings: List[FlaggedFinding] = []
        self.confidence_propagations: List[ConfidencePropagation] = []

    def evaluate_gate(
        self,
        gate: QualityGateConfig,
        pass_number: int,
        pass_result: Dict[str, Any],
        risk_level: Optional[RiskLevel] = None,
        confidence: float = 0.0,
        evidence_count: int = 0,
        cross_validation_results: Optional[Dict[int, float]] = None
    ) -> QualityGateResult:
        """
        Evaluate a single quality gate.

        Args:
            gate: Gate configuration
            pass_number: Current pass number
            pass_result: Result from the pass
            risk_level: Current risk level
            confidence: Current confidence score
            evidence_count: Number of evidence items
            cross_validation_results: Results from cross-validation passes

        Returns:
            QualityGateResult
        """
        # Check if gate is enabled
        if not gate.enabled:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.BYPASSED,
                message="Gate is disabled"
            )

        # Check if gate applies to this pass
        if gate.applies_to_passes and pass_number not in gate.applies_to_passes:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.NOT_APPLICABLE,
                message=f"Gate does not apply to pass {pass_number}"
            )

        # Check if gate applies to this risk level
        if gate.applies_to_risk_levels and risk_level not in gate.applies_to_risk_levels:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.NOT_APPLICABLE,
                message=f"Gate does not apply to risk level {risk_level.value if risk_level else 'unknown'}"
            )

        # Evaluate based on gate type
        if gate.gate_type == QualityGateType.CONFIDENCE_THRESHOLD:
            return self._evaluate_confidence_threshold(gate, confidence)

        elif gate.gate_type == QualityGateType.CLINICAL_VALIDATION:
            return self._evaluate_clinical_validation(
                gate, confidence, cross_validation_results
            )

        elif gate.gate_type == QualityGateType.CROSS_VALIDATION:
            return self._evaluate_cross_validation(gate, cross_validation_results)

        elif gate.gate_type == QualityGateType.EVIDENCE_MINIMUM:
            return self._evaluate_evidence_minimum(gate, evidence_count)

        else:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.NOT_APPLICABLE,
                message=f"Unknown gate type: {gate.gate_type}"
            )

    def _evaluate_confidence_threshold(
        self,
        gate: QualityGateConfig,
        confidence: float
    ) -> QualityGateResult:
        """Evaluate confidence threshold gate"""
        if confidence >= gate.threshold:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.PASSED,
                message=f"Confidence {confidence:.2f} >= threshold {gate.threshold:.2f}",
                details={'confidence': confidence, 'threshold': gate.threshold}
            )
        elif confidence >= gate.threshold * 0.8:  # Within 80% of threshold
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.WARNING,
                message=f"Confidence {confidence:.2f} below threshold {gate.threshold:.2f}",
                details={'confidence': confidence, 'threshold': gate.threshold}
            )
        else:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.FAILED,
                message=f"Confidence {confidence:.2f} significantly below threshold {gate.threshold:.2f}",
                details={'confidence': confidence, 'threshold': gate.threshold}
            )

    def _evaluate_clinical_validation(
        self,
        gate: QualityGateConfig,
        confidence: float,
        cross_validation_results: Optional[Dict[int, float]]
    ) -> QualityGateResult:
        """Evaluate clinical validation gate"""
        if not cross_validation_results:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.WARNING,
                message="No clinical validation results available",
                details={'required_passes': gate.required_passes}
            )

        # Check that required clinical passes have been run
        missing_passes = [
            p for p in gate.required_passes
            if p not in cross_validation_results
        ]

        if missing_passes:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.WARNING,
                message=f"Missing clinical passes: {missing_passes}",
                details={'missing_passes': missing_passes}
            )

        # Calculate average clinical confidence
        clinical_confidences = [
            cross_validation_results[p]
            for p in gate.required_passes
            if p in cross_validation_results
        ]
        avg_clinical_confidence = (
            sum(clinical_confidences) / len(clinical_confidences)
            if clinical_confidences else 0.0
        )

        if avg_clinical_confidence >= gate.threshold:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.PASSED,
                message=f"Clinical validation passed ({avg_clinical_confidence:.2f})",
                details={
                    'avg_confidence': avg_clinical_confidence,
                    'threshold': gate.threshold,
                    'clinical_passes': len(clinical_confidences)
                }
            )
        else:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.FAILED,
                message=f"Clinical validation failed ({avg_clinical_confidence:.2f} < {gate.threshold})",
                details={
                    'avg_confidence': avg_clinical_confidence,
                    'threshold': gate.threshold
                }
            )

    def _evaluate_cross_validation(
        self,
        gate: QualityGateConfig,
        cross_validation_results: Optional[Dict[int, float]]
    ) -> QualityGateResult:
        """Evaluate cross-validation gate"""
        if not cross_validation_results:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.WARNING,
                message="No cross-validation results available"
            )

        # Count passes that meet threshold
        passes_meeting_threshold = sum(
            1 for p in gate.required_passes
            if p in cross_validation_results and
            cross_validation_results[p] >= gate.threshold
        )

        required_count = len(gate.required_passes) // 2 + 1  # Majority

        if passes_meeting_threshold >= required_count:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.PASSED,
                message=f"Cross-validation passed ({passes_meeting_threshold}/{len(gate.required_passes)} passes)",
                details={
                    'passes_meeting_threshold': passes_meeting_threshold,
                    'required_count': required_count
                }
            )
        else:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.FAILED,
                message=f"Cross-validation failed ({passes_meeting_threshold}/{len(gate.required_passes)} passes)",
                details={
                    'passes_meeting_threshold': passes_meeting_threshold,
                    'required_count': required_count
                }
            )

    def _evaluate_evidence_minimum(
        self,
        gate: QualityGateConfig,
        evidence_count: int
    ) -> QualityGateResult:
        """Evaluate evidence minimum gate"""
        required_evidence = int(gate.threshold)

        if evidence_count >= required_evidence:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.PASSED,
                message=f"Evidence count {evidence_count} >= required {required_evidence}",
                details={'evidence_count': evidence_count, 'required': required_evidence}
            )
        else:
            return QualityGateResult(
                gate_name=gate.gate_name,
                gate_type=gate.gate_type,
                status=GateStatus.FAILED,
                message=f"Evidence count {evidence_count} < required {required_evidence}",
                details={'evidence_count': evidence_count, 'required': required_evidence}
            )

    def evaluate_all_gates(
        self,
        pass_number: int,
        pass_result: Dict[str, Any],
        risk_level: Optional[RiskLevel] = None,
        confidence: float = 0.0,
        evidence_count: int = 0,
        cross_validation_results: Optional[Dict[int, float]] = None
    ) -> List[QualityGateResult]:
        """
        Evaluate all applicable quality gates.

        Returns:
            List of QualityGateResult for all applicable gates
        """
        results = []

        for gate in self.gates:
            result = self.evaluate_gate(
                gate=gate,
                pass_number=pass_number,
                pass_result=pass_result,
                risk_level=risk_level,
                confidence=confidence,
                evidence_count=evidence_count,
                cross_validation_results=cross_validation_results
            )
            results.append(result)
            self.gate_results.append(result)

        return results

    def check_low_confidence_high_risk(
        self,
        finding_id: str,
        finding_type: str,
        risk_level: RiskLevel,
        confidence: float,
        gate_results: List[QualityGateResult]
    ) -> Optional[FlaggedFinding]:
        """
        Check if finding is low-confidence high-risk and flag if necessary.

        This implements P2-004: Alert/flag system for low-confidence high-risk findings.

        Args:
            finding_id: Unique finding identifier
            finding_type: Type of finding
            risk_level: Risk level of finding
            confidence: Confidence score
            gate_results: Results from quality gate evaluation

        Returns:
            FlaggedFinding if flagged, None otherwise
        """
        # Determine confidence level
        if confidence >= 0.90:
            confidence_level = ConfidenceLevel.VERY_HIGH
        elif confidence >= 0.75:
            confidence_level = ConfidenceLevel.HIGH
        elif confidence >= 0.50:
            confidence_level = ConfidenceLevel.MEDIUM
        elif confidence >= 0.25:
            confidence_level = ConfidenceLevel.LOW
        else:
            confidence_level = ConfidenceLevel.VERY_LOW

        # Check for low-confidence high-risk
        is_high_risk = risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        is_low_confidence = confidence < self.CONFIDENCE_THRESHOLDS.get(risk_level, 0.65)

        if is_high_risk and is_low_confidence:
            flagged = FlaggedFinding(
                finding_id=finding_id,
                finding_type=finding_type,
                risk_level=risk_level,
                confidence_score=confidence,
                confidence_level=confidence_level,
                flagged_reason=(
                    f"High-risk finding ({risk_level.value}) with low confidence "
                    f"({confidence:.2f} < {self.CONFIDENCE_THRESHOLDS.get(risk_level, 0.65):.2f})"
                ),
                gate_results=gate_results,
                requires_clinical_review=risk_level == RiskLevel.CRITICAL,
                requires_manual_review=True
            )
            self.flagged_findings.append(flagged)
            logger.warning(
                f"FLAGGED: {finding_type} - {flagged.flagged_reason}"
            )
            return flagged

        # Also flag if any gate failed on a high-risk finding
        failed_gates = [g for g in gate_results if g.status == GateStatus.FAILED]
        if is_high_risk and failed_gates:
            flagged = FlaggedFinding(
                finding_id=finding_id,
                finding_type=finding_type,
                risk_level=risk_level,
                confidence_score=confidence,
                confidence_level=confidence_level,
                flagged_reason=f"High-risk finding with failed quality gates: {[g.gate_name for g in failed_gates]}",
                gate_results=gate_results,
                requires_clinical_review=risk_level == RiskLevel.CRITICAL,
                requires_manual_review=True
            )
            self.flagged_findings.append(flagged)
            logger.warning(
                f"FLAGGED: {finding_type} - {flagged.flagged_reason}"
            )
            return flagged

        return None

    def propagate_confidence(
        self,
        source_pass: int,
        source_confidence: float,
        target_pass: int,
        weight: float = 1.0
    ) -> float:
        """
        Propagate confidence from source pass to target pass.

        Args:
            source_pass: Pass number providing confidence
            source_confidence: Confidence from source pass
            target_pass: Pass number receiving propagated confidence
            weight: Weight for propagation (0-1)

        Returns:
            Propagated confidence value
        """
        propagation = ConfidencePropagation(
            source_pass=source_pass,
            source_confidence=source_confidence,
            target_pass=target_pass,
            propagation_weight=weight
        )
        propagated = propagation.calculate_propagated_confidence()
        self.confidence_propagations.append(propagation)

        logger.debug(
            f"Propagated confidence: Pass {source_pass} -> Pass {target_pass}: "
            f"{source_confidence:.2f} * {weight:.2f} = {propagated:.2f}"
        )

        return propagated

    def calculate_aggregate_confidence(
        self,
        pass_confidences: Dict[int, float],
        weights: Optional[Dict[int, float]] = None
    ) -> float:
        """
        Calculate aggregate confidence from multiple passes.

        Args:
            pass_confidences: Dict mapping pass number to confidence
            weights: Optional weights for each pass

        Returns:
            Aggregate confidence score
        """
        if not pass_confidences:
            return 0.0

        if weights is None:
            weights = {p: 1.0 for p in pass_confidences}

        total_weight = sum(weights.get(p, 1.0) for p in pass_confidences)
        if total_weight == 0:
            return 0.0

        weighted_sum = sum(
            conf * weights.get(p, 1.0)
            for p, conf in pass_confidences.items()
        )

        return weighted_sum / total_weight

    def get_gate_summary(self) -> Dict[str, Any]:
        """Get summary of gate evaluation results"""
        return {
            'total_gates_evaluated': len(self.gate_results),
            'passed': sum(1 for r in self.gate_results if r.status == GateStatus.PASSED),
            'failed': sum(1 for r in self.gate_results if r.status == GateStatus.FAILED),
            'warnings': sum(1 for r in self.gate_results if r.status == GateStatus.WARNING),
            'bypassed': sum(1 for r in self.gate_results if r.status == GateStatus.BYPASSED),
            'flagged_findings': len(self.flagged_findings),
            'confidence_propagations': len(self.confidence_propagations)
        }

    def get_flagged_findings_report(self) -> List[Dict[str, Any]]:
        """Get report of all flagged findings"""
        return [
            {
                'finding_id': f.finding_id,
                'finding_type': f.finding_type,
                'risk_level': f.risk_level.value,
                'confidence_score': f.confidence_score,
                'confidence_level': f.confidence_level.value,
                'flagged_reason': f.flagged_reason,
                'requires_clinical_review': f.requires_clinical_review,
                'requires_manual_review': f.requires_manual_review,
                'timestamp': f.timestamp
            }
            for f in self.flagged_findings
        ]

    def clear(self):
        """Clear all gate results and flagged findings"""
        self.gate_results = []
        self.flagged_findings = []
        self.confidence_propagations = []


# Global evaluator instance
_global_gate_evaluator = QualityGateEvaluator()


def get_gate_evaluator() -> QualityGateEvaluator:
    """Get global quality gate evaluator instance"""
    return _global_gate_evaluator


def evaluate_quality_gates(
    pass_number: int,
    pass_result: Dict[str, Any],
    risk_level: Optional[RiskLevel] = None,
    confidence: float = 0.0,
    evidence_count: int = 0,
    cross_validation_results: Optional[Dict[int, float]] = None
) -> List[QualityGateResult]:
    """Convenience function to evaluate quality gates"""
    return _global_gate_evaluator.evaluate_all_gates(
        pass_number=pass_number,
        pass_result=pass_result,
        risk_level=risk_level,
        confidence=confidence,
        evidence_count=evidence_count,
        cross_validation_results=cross_validation_results
    )


logger.info("Quality Gates loaded - confidence thresholds and clinical validation enabled")
