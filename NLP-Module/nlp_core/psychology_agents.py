"""
Dual NLP psychology specialist agents for cross-checking and confidence uplift.

Agents:
- PsychologyNLP_A: clinical perspective, bias reduction
- PsychologyNLP_B: forensic / deception-focused

Each agent consumes message dictionaries with sender + text and returns
structured findings that can feed the follow-up DB table and audit stream.
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional, Union, TYPE_CHECKING
from dataclasses import dataclass, field, asdict

from .deception_analyzer import DeceptionAnalyzer
from .manipulation_detector import ManipulationDetector
from .grooming_detector import GroomingDetector
from .intent_classifier import IntentClassifier
from .risk_scorer import BehavioralRiskScorer

if TYPE_CHECKING:
    from .schemas.unified_output import UnifiedNLPOutput


@dataclass
class PsychologyAgentResult:
    agent_name: str
    high_risk_messages: List[Dict[str, Any]] = field(default_factory=list)
    speaker_profiles: Dict[str, Any] = field(default_factory=dict)
    confidence_notes: List[str] = field(default_factory=list)
    anomalies: List[Dict[str, Any]] = field(default_factory=list)


class PsychologyAgentBase:
    def __init__(self, name: str):
        self.name = name
        self.deception = DeceptionAnalyzer()
        self.manipulation = ManipulationDetector()
        self.grooming = GroomingDetector()
        self.intent = IntentClassifier()
        self.risk_scorer = BehavioralRiskScorer()

    def analyze(self, messages: List[Dict[str, Any]]) -> PsychologyAgentResult:
        result = PsychologyAgentResult(agent_name=self.name)
        if not messages:
            return result

        deception_results = self.deception.analyze_conversation(messages)
        manipulation_results = self.manipulation.analyze_conversation(messages)
        grooming_results = self.grooming.analyze_conversation(messages)
        intent_results = self.intent.analyze_conversation_intents(messages)

        # Aggregate high risk signals
        for entry in deception_results.get("high_deception_messages", []):
            result.high_risk_messages.append({"type": "deception", **entry})
        for entry in grooming_results.get("high_risk_messages", []):
            result.high_risk_messages.append({"type": "grooming", **entry})

        # Speaker profiles
        result.speaker_profiles = {
            "deception": deception_results.get("per_speaker_deception", {}),
            "manipulation": manipulation_results.get("per_speaker_manipulation", {}),
            "grooming": grooming_results.get("per_speaker_grooming", {}),
            "intent": intent_results.get("per_speaker_intents", intent_results.get("speaker_intents", {})),
        }

        # Confidence notes
        result.confidence_notes.append(
            f"Overall deception credibility: {deception_results.get('overall_credibility')}"
        )
        result.confidence_notes.append(
            f"Grooming overall risk: {grooming_results.get('overall_risk', 'unknown')}"
        )

        # Anomalies: deviation from baseline or mixed signals
        for flag in deception_results.get("inconsistency_flags", []):
            result.anomalies.append({"type": "style_shift", **flag})

        # Compute aggregate risk per message using existing scorer if needed
        for idx, msg in enumerate(messages):
            assessment = self.risk_scorer.assess_risk(message_text=msg.get("text", ""))
            if getattr(assessment, "risk_level", "") in ("high", "critical"):
                result.high_risk_messages.append(
                    {
                        "type": "aggregate_risk",
                        "index": idx,
                        "risk_level": assessment.risk_level,
                        "score": assessment.overall_risk,
                    }
                )
        return result

    def to_unified_output(
        self,
        result: Union[PsychologyAgentResult, Dict[str, Any]],
        messages: Optional[List[Dict[str, Any]]] = None,
        processing_time_ms: float = 0.0
    ) -> "UnifiedNLPOutput":
        """
        Convert PsychologyAgent output to unified NLP output format.

        Args:
            result: PsychologyAgentResult dataclass or dict representation
            messages: Original messages analyzed (optional)
            processing_time_ms: Time taken for analysis

        Returns:
            UnifiedNLPOutput: Standardized output format
        """
        from .schemas.adapters import PsychologyAgentAdapter

        # Convert dataclass to dict if needed
        if hasattr(result, '__dataclass_fields__'):
            result_dict = asdict(result)
        elif isinstance(result, dict):
            result_dict = result
        else:
            result_dict = {}

        return PsychologyAgentAdapter.to_unified(result_dict, messages, processing_time_ms)


class PsychologyAgentClinical(PsychologyAgentBase):
    def __init__(self):
        super().__init__("PsychologyNLP_A")


class PsychologyAgentForensic(PsychologyAgentBase):
    def __init__(self):
        super().__init__("PsychologyNLP_B")


__all__ = [
    "PsychologyAgentClinical",
    "PsychologyAgentForensic",
    "PsychologyAgentResult",
]
