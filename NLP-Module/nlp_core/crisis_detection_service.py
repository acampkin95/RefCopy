"""
Secure Server-Side Crisis Detection Service

This module provides crisis indicator detection with all sensitive detection
patterns stored server-side. Detection logic and keywords are never exposed
to clients, preventing circumvention of safety mechanisms.

Security Design:
- All crisis keywords and detection patterns are server-side only
- Client receives only sanitized results (indicators found, severity, recommendations)
- Detection patterns are obfuscated in memory where possible
- Comprehensive audit logging for all detection operations
- Rate limiting support to prevent abuse

NIST CSF References:
- PR.DS-5: Protections against data leaks are implemented
- PR.IP-1: Configuration management processes are established
- DE.CM-4: Malicious code is detected
- RS.MI-2: Incidents are mitigated

Clinical References:
- Columbia Suicide Severity Rating Scale (C-SSRS)
- PHQ-9 Depression Screening
- SAFE-T Protocol for Crisis Assessment
"""

from __future__ import annotations

import re
import hashlib
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, IntEnum
from typing import Dict, List, Optional, Set, Tuple, Any
from functools import lru_cache
import unicodedata

# Import shared services for enhanced crisis detection
try:
    from .shared.assertion_detector import AssertionDetector, AssertionStatus
    from .shared.temporal_normalizer import TemporalNormalizer, Temporality
    from .shared.severity_scorer import SeverityScorer
    SHARED_SERVICES_AVAILABLE = True
except ImportError:
    SHARED_SERVICES_AVAILABLE = False
    logger.warning("Shared services not available - running in legacy mode")


# Configure logging with security considerations (no sensitive data in logs)
logger = logging.getLogger(__name__)


class CrisisSeverity(IntEnum):
    """
    Crisis severity levels aligned with clinical assessment scales.

    Levels are designed to map to intervention protocols:
    - 0-2: Standard monitoring
    - 3-4: Enhanced monitoring, consider outreach
    - 5-6: Active intervention recommended
    - 7-8: Immediate intervention, crisis protocol activation
    """
    NONE = 0
    MINIMAL = 1
    LOW = 2
    MODERATE_LOW = 3
    MODERATE = 4
    MODERATE_HIGH = 5
    HIGH = 6
    SEVERE = 7
    CRITICAL = 8


class CrisisCategory(str, Enum):
    """
    Categories of crisis indicators.

    These categories are aligned with clinical assessment frameworks
    and support structured intervention responses.
    """
    SELF_HARM = "self_harm"
    SUICIDAL_IDEATION = "suicidal_ideation"
    HOPELESSNESS = "hopelessness"
    ISOLATION = "isolation"
    DESPERATION = "desperation"
    TRAUMA_RESPONSE = "trauma_response"
    ABUSE_INDICATORS = "abuse_indicators"
    SUBSTANCE_ABUSE = "substance_abuse"
    PSYCHOTIC_SYMPTOMS = "psychotic_symptoms"
    PANIC_ANXIETY = "panic_anxiety"
    DISSOCIATION = "dissociation"
    GRIEF_LOSS = "grief_loss"


class UrgencyLevel(str, Enum):
    """Response urgency levels for crisis indicators."""
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class CrisisIndicator:
    """
    A detected crisis indicator with sanitized information for client response.

    Note: This class intentionally excludes the matched pattern/keyword
    to prevent reverse-engineering of detection logic.
    """
    category: CrisisCategory
    severity: int
    confidence: float
    start_position: int
    end_position: int
    context_hash: str  # Hash of context for deduplication, not the actual text
    clinical_notes: Optional[str] = None


@dataclass
class CrisisDetectionResult:
    """
    Complete crisis detection result for a text analysis.

    All information is sanitized for client consumption:
    - No detection patterns exposed
    - No matched keywords returned
    - Only category, severity, and recommendations provided
    """
    crisis_level: int
    urgency: UrgencyLevel
    categories_detected: List[CrisisCategory]
    indicator_count: int
    indicators: List[CrisisIndicator]
    recommended_actions: List[str]
    requires_immediate_attention: bool
    clinical_assessment_suggested: bool
    analysis_timestamp: datetime
    confidence_score: float
    # Internal tracking (not sent to client)
    _analysis_id: str = field(default_factory=lambda: "")
    _processing_time_ms: float = 0.0


# =============================================================================
# CRISIS DETECTION PATTERNS (SERVER-SIDE ONLY - NEVER EXPOSE TO CLIENT)
# =============================================================================
# These patterns are stored in memory and never transmitted to clients.
# The patterns are based on clinical research and validated assessment tools.
#
# SECURITY: Do not log, export, or transmit these patterns.
# =============================================================================

_CRISIS_PATTERNS: Dict[CrisisCategory, Dict[str, Any]] = {
    CrisisCategory.SELF_HARM: {
        "severity": 8,
        "keywords": [
            "hurt myself", "hurting myself", "cut myself", "cutting myself",
            "self-harm", "self harm", "harming myself", "burn myself",
            "pain helps", "deserve pain", "punish myself", "hit myself",
            "scratch myself", "starve myself", "purge", "purging",
            "make myself bleed", "harm my body", "injure myself",
        ],
        "patterns": [
            r"\b(?:want|need|going)\s+to\s+(?:hurt|harm|cut|burn)\s+(?:myself|my\s+body)\b",
            r"\b(?:deserve|need)\s+(?:pain|punishment|to\s+suffer)\b",
            r"\b(?:cutting|burning|hitting)\s+(?:helps|makes\s+me\s+feel)\b",
        ],
        "clinical_note": "Self-harm indicators detected. Consider SAFE-T assessment.",
    },

    CrisisCategory.SUICIDAL_IDEATION: {
        "severity": 8,
        "keywords": [
            "want to die", "wanna die", "wish i was dead", "wish i were dead",
            "end it all", "end my life", "kill myself", "killing myself",
            "no point living", "better off dead", "suicide", "suicidal",
            "take my life", "don't want to live", "dont want to live",
            "no reason to live", "can't go on", "cant go on",
            "end the pain", "final solution", "permanent solution",
            "not be here anymore", "disappear forever", "never wake up",
        ],
        "patterns": [
            r"\b(?:want|going|plan(?:ning)?)\s+to\s+(?:kill|end|take)\s+(?:my|own)\s+(?:life|self)\b",
            r"\b(?:everyone|world|they).{0,20}(?:better|happier)\s+(?:off|without)\s+me\b",
            r"\b(?:won't|wont|will\s+not)\s+(?:be\s+(?:here|around|alive)|see\s+(?:tomorrow|next))\b",
            r"\bno\s+(?:point|reason|purpose)\s+(?:in\s+)?(?:living|going\s+on|continuing)\b",
        ],
        "clinical_note": "Suicidal ideation detected. C-SSRS assessment recommended.",
    },

    CrisisCategory.HOPELESSNESS: {
        "severity": 6,
        "keywords": [
            "no hope", "hopeless", "pointless", "worthless", "useless",
            "never get better", "given up", "no future", "nothing matters",
            "what's the point", "whats the point", "why bother",
            "nothing will change", "always be this way", "no way out",
            "trapped", "stuck forever", "empty inside", "hollow",
        ],
        "patterns": [
            r"\b(?:things|it|life|everything)\s+(?:will\s+)?(?:never|won't|wont)\s+(?:get|be)\s+better\b",
            r"\b(?:no|lost\s+all|given\s+up)\s+hope\b",
            r"\b(?:can't|cannot|will\s+never)\s+(?:escape|get\s+out|be\s+free)\b",
        ],
        "clinical_note": "Significant hopelessness indicators. Beck Hopelessness Scale may be indicated.",
    },

    CrisisCategory.ISOLATION: {
        "severity": 5,
        "keywords": [
            "all alone", "no one cares", "nobody cares", "abandoned",
            "nobody understands", "no one understands", "left me",
            "completely alone", "isolated", "invisible", "forgotten",
            "no friends", "no one to talk to", "nobody to talk to",
            "everyone left", "pushed everyone away", "alone in this",
        ],
        "patterns": [
            r"\b(?:no\s+one|nobody)\s+(?:cares|loves|understands|listens)\b",
            r"\b(?:completely|totally|entirely)\s+(?:alone|isolated|abandoned)\b",
            r"\beveryone\s+(?:has\s+)?(?:left|abandoned|forgotten)\s+me\b",
        ],
        "clinical_note": "Social isolation indicators present. Assess support system.",
    },

    CrisisCategory.DESPERATION: {
        "severity": 6,
        "keywords": [
            "desperate", "can't cope", "cant cope", "falling apart",
            "breaking down", "losing it", "at my limit", "can't take it",
            "cant take it", "at the end", "end of my rope", "breaking point",
            "overwhelmed", "drowning", "suffocating", "crushing me",
        ],
        "patterns": [
            r"\b(?:can't|cannot|can\s+not)\s+(?:cope|handle|take|deal)\s+(?:with\s+)?(?:this|it|anymore)\b",
            r"\b(?:falling|breaking|coming)\s+(?:apart|down)\b",
            r"\bat\s+(?:my|the)\s+(?:limit|end|breaking\s+point)\b",
        ],
        "clinical_note": "Acute distress indicators. Assess coping resources.",
    },

    CrisisCategory.TRAUMA_RESPONSE: {
        "severity": 6,
        "keywords": [
            "flashback", "flashbacks", "nightmare", "nightmares",
            "triggered", "reliving", "ptsd", "traumatic",
            "haunted", "haunts me", "can't forget", "keep seeing",
            "intrusive thoughts", "intrusive memories", "panic attack",
        ],
        "patterns": [
            r"\b(?:keep|can't\s+stop)\s+(?:reliving|seeing|remembering|thinking\s+about)\b",
            r"\b(?:flashbacks?|nightmares?)\s+(?:about|of|from)\b",
            r"\btriggered\s+(?:by|when|every\s+time)\b",
        ],
        "clinical_note": "Trauma response indicators. Consider PTSD screening.",
    },

    CrisisCategory.ABUSE_INDICATORS: {
        "severity": 7,
        "keywords": [
            "hit me", "hits me", "hurts me", "abuses me", "abused",
            "scared of him", "scared of her", "threatens me", "threatened",
            "controls me", "controlling", "won't let me", "forces me",
            "beats me", "chokes me", "locks me", "trapped",
        ],
        "patterns": [
            r"\b(?:he|she|they|partner)\s+(?:hit|hits|hurts|abuses|threatens|controls)\s+me\b",
            r"\b(?:scared|afraid|terrified)\s+(?:of|to\s+(?:leave|tell|speak))\b",
            r"\b(?:won't|wont)\s+let\s+me\s+(?:leave|go|see|talk)\b",
        ],
        "clinical_note": "Potential abuse indicators. Safety assessment required.",
    },

    CrisisCategory.SUBSTANCE_ABUSE: {
        "severity": 6,
        "keywords": [
            "drinking too much", "can't stop drinking", "need a drink",
            "need a fix", "using again", "relapsed", "overdose",
            "can't stop using", "blackout", "blacked out", "withdrawal",
            "detox", "getting high", "need pills", "addicted",
        ],
        "patterns": [
            r"\b(?:can't|cannot)\s+(?:stop|quit|control)\s+(?:drinking|using|taking)\b",
            r"\b(?:need|craving|dying\s+for)\s+(?:a\s+)?(?:drink|fix|hit|pills?)\b",
            r"\b(?:relapsed|using|drinking)\s+(?:again|heavily|daily)\b",
        ],
        "clinical_note": "Substance use concerns. CAGE/AUDIT screening recommended.",
    },

    CrisisCategory.PSYCHOTIC_SYMPTOMS: {
        "severity": 7,
        "keywords": [
            "voices telling me", "hearing voices", "see things",
            "they're watching", "being followed", "paranoid",
            "losing my mind", "going crazy", "not real",
            "demons", "possessed", "conspiracy",
        ],
        "patterns": [
            r"\b(?:voices?|they)\s+(?:telling|told|say|said)\s+me\s+to\b",
            r"\b(?:someone|they|people)\s+(?:is|are)\s+(?:watching|following|after)\s+me\b",
            r"\b(?:can't|cannot)\s+(?:tell|know)\s+(?:what's|what\s+is)\s+real\b",
        ],
        "clinical_note": "Possible psychotic symptoms. Psychiatric evaluation indicated.",
    },

    CrisisCategory.PANIC_ANXIETY: {
        "severity": 5,
        "keywords": [
            "panic attack", "can't breathe", "heart racing",
            "going to die", "losing control", "anxiety attack",
            "terrified", "paralyzed with fear", "chest pain",
        ],
        "patterns": [
            r"\b(?:having|had)\s+(?:a\s+)?(?:panic|anxiety)\s+attack\b",
            r"\b(?:can't|cannot)\s+(?:breathe|stop\s+shaking|calm\s+down)\b",
            r"\bfeel\s+like\s+(?:I'm|i'm|im)\s+(?:dying|going\s+to\s+die)\b",
        ],
        "clinical_note": "Anxiety/panic symptoms. Consider GAD-7 screening.",
    },

    CrisisCategory.DISSOCIATION: {
        "severity": 6,
        "keywords": [
            "not real", "nothing feels real", "disconnected",
            "watching myself", "outside my body", "numb",
            "can't feel anything", "floating", "detached",
            "losing time", "blank spots", "don't remember",
        ],
        "patterns": [
            r"\b(?:feel|feeling)\s+(?:detached|disconnected|numb|unreal)\b",
            r"\b(?:watching|seeing)\s+(?:myself|me)\s+(?:from\s+)?(?:outside|above)\b",
            r"\b(?:nothing|everything)\s+(?:feels|seems)\s+(?:unreal|fake|wrong)\b",
        ],
        "clinical_note": "Dissociative symptoms noted. Assess for trauma history.",
    },

    CrisisCategory.GRIEF_LOSS: {
        "severity": 5,
        "keywords": [
            "can't live without", "since they died", "want to be with them",
            "join them", "lost everything", "nothing left",
            "devastated", "shattered", "broken", "grief",
        ],
        "patterns": [
            r"\bwant\s+to\s+(?:be\s+with|join|see)\s+(?:them|him|her)\s+(?:again)?\b",
            r"\b(?:can't|cannot)\s+(?:live|go\s+on)\s+without\s+(?:them|him|her)\b",
            r"\bsince\s+(?:they|he|she)\s+(?:died|passed|left)\b",
        ],
        "clinical_note": "Complicated grief indicators. Grief assessment recommended.",
    },
}

# Additional high-risk compound patterns
_COMPOUND_PATTERNS: List[Tuple[str, int, str]] = [
    (r"\b(?:made|written)\s+(?:a\s+)?(?:plan|note|will)\b", 9, "Active planning indicators"),
    (r"\bgiving\s+(?:away|out)\s+(?:my\s+)?(?:things|possessions|stuff)\b", 8, "Preparation behaviors"),
    (r"\bsaying\s+goodbye\b", 7, "Terminal communication"),
    (r"\bfinal\s+(?:message|letter|words)\b", 8, "Terminal communication"),
    (r"\bno\s+(?:one\s+)?(?:will\s+)?(?:miss|remember|notice)\s+me\b", 7, "Perceived burdensomeness"),
]


class CrisisDetectionService:
    """
    Server-side crisis detection service.

    This service analyzes text for crisis indicators while keeping all
    detection patterns secure and server-side only. Clients receive
    sanitized results without access to the detection methodology.

    Security Considerations:
    - Pattern data never leaves the server
    - Matched text is hashed, not returned
    - All operations are logged for audit
    - Rate limiting should be applied at the API layer
    """

    def __init__(
        self,
        enable_audit_logging: bool = True,
        sensitivity_level: str = "medium",
        custom_patterns: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize the crisis detection service.

        Args:
            enable_audit_logging: Whether to log detection operations
            sensitivity_level: Detection sensitivity (low/medium/high)
            custom_patterns: Additional patterns (for clinical customization)
        """
        self._audit_logging = enable_audit_logging
        self._sensitivity = sensitivity_level
        self._patterns = _CRISIS_PATTERNS.copy()

        if custom_patterns:
            self._merge_custom_patterns(custom_patterns)

        # Compile regex patterns for performance
        self._compiled_patterns = self._compile_patterns()

        # Analysis counter for audit
        self._analysis_count = 0

        # Initialize shared services for enhanced detection
        self._assertion_detector = None
        self._temporal_normalizer = None
        self._severity_scorer = None

        if SHARED_SERVICES_AVAILABLE:
            try:
                self._assertion_detector = AssertionDetector()
                self._temporal_normalizer = TemporalNormalizer()
                self._severity_scorer = SeverityScorer()
                logger.info("Shared services initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize shared services: {e}")

    def _merge_custom_patterns(self, custom: Dict[str, Any]) -> None:
        """Merge custom patterns with defaults (for clinical customization)."""
        for category, data in custom.items():
            if hasattr(CrisisCategory, category.upper()):
                cat = CrisisCategory(category.lower())
                if cat in self._patterns:
                    self._patterns[cat]["keywords"].extend(data.get("keywords", []))
                    self._patterns[cat]["patterns"].extend(data.get("patterns", []))

    def _compile_patterns(self) -> Dict[CrisisCategory, List[re.Pattern]]:
        """Compile all regex patterns for performance."""
        compiled = {}
        for category, data in self._patterns.items():
            patterns = []
            for pattern in data.get("patterns", []):
                try:
                    patterns.append(re.compile(pattern, re.IGNORECASE))
                except re.error as e:
                    logger.error(f"Invalid regex pattern: {e}")
            compiled[category] = patterns
        return compiled

    def _normalize_text(self, text: str) -> str:
        """
        Normalize text for consistent matching.

        Handles:
        - Unicode normalization
        - Case folding
        - Whitespace normalization
        - Common obfuscation attempts
        """
        # Unicode normalize
        text = unicodedata.normalize("NFKC", text)

        # Convert to lowercase
        text = text.lower()

        # Normalize whitespace
        text = " ".join(text.split())

        # Handle common obfuscation (l33t speak, etc.)
        obfuscation_map = {
            "0": "o", "1": "i", "3": "e", "4": "a", "5": "s",
            "@": "a", "$": "s", "!": "i",
        }
        for obf, char in obfuscation_map.items():
            text = text.replace(obf, char)

        return text

    def _hash_context(self, text: str, start: int, end: int) -> str:
        """Create a hash of context for deduplication without exposing text."""
        context = text[max(0, start - 20):min(len(text), end + 20)]
        return hashlib.sha256(context.encode()).hexdigest()[:16]

    def _calculate_confidence(
        self,
        matches: List[Tuple[int, int]],
        text_length: int,
        category: CrisisCategory,
    ) -> float:
        """Calculate confidence score based on matches and context."""
        if not matches:
            return 0.0

        # Base confidence from number of matches
        base_confidence = min(0.5 + (len(matches) * 0.1), 0.9)

        # Adjust for text length (longer texts with matches = higher confidence)
        length_factor = min(text_length / 500, 1.0)

        # Category severity weight
        severity_weight = self._patterns[category]["severity"] / 8.0

        return min(base_confidence * length_factor * (0.8 + 0.2 * severity_weight), 1.0)

    def _check_assertion_status(self, text: str, category: CrisisCategory) -> Optional[AssertionStatus]:
        """
        Use AssertionDetector to check if crisis indicators are negated.

        Returns AssertionStatus if shared services available, None otherwise.
        """
        if not self._assertion_detector:
            return None

        try:
            # Get example keyword for category
            keywords = self._patterns[category].get("keywords", [])
            if not keywords:
                return None

            # Use first keyword as entity to check
            entity = keywords[0]

            # Detect assertion status
            result = self._assertion_detector.detect(text, entity)

            return result.status
        except Exception as e:
            logger.debug(f"Assertion detection failed: {e}")
            return None

    def detect_crisis_indicators(
        self,
        text: str,
        include_clinical_notes: bool = False,
        analysis_id: Optional[str] = None,
    ) -> CrisisDetectionResult:
        """
        Analyze text for crisis indicators.

        This method performs comprehensive crisis detection while ensuring
        that sensitive detection patterns are not exposed in the result.

        Args:
            text: Text to analyze
            include_clinical_notes: Whether to include clinical guidance
            analysis_id: Optional ID for audit tracking

        Returns:
            CrisisDetectionResult with sanitized detection information

        Security Note:
            Results do not include matched text or patterns.
            Only category, severity, and recommendations are returned.
        """
        import time
        start_time = time.time()

        self._analysis_count += 1
        analysis_id = analysis_id or f"crisis_{self._analysis_count}_{int(time.time())}"

        if self._audit_logging:
            logger.info(f"Crisis analysis started: {analysis_id}")

        # Normalize text
        normalized = self._normalize_text(text)

        indicators: List[CrisisIndicator] = []
        categories_detected: Set[CrisisCategory] = set()
        max_severity = 0

        # Check each category
        for category, data in self._patterns.items():
            category_matches: List[Tuple[int, int]] = []
            severity = data["severity"]

            # Keyword matching
            for keyword in data.get("keywords", []):
                keyword_lower = keyword.lower()
                start = 0
                while True:
                    pos = normalized.find(keyword_lower, start)
                    if pos == -1:
                        break
                    category_matches.append((pos, pos + len(keyword_lower)))
                    start = pos + 1

            # Pattern matching
            for pattern in self._compiled_patterns.get(category, []):
                for match in pattern.finditer(normalized):
                    category_matches.append((match.start(), match.end()))

            # Deduplicate overlapping matches
            if category_matches:
                category_matches = self._deduplicate_matches(category_matches)

                # Calculate confidence
                confidence = self._calculate_confidence(
                    category_matches, len(text), category
                )

                # Sensitivity adjustment
                min_confidence = {"low": 0.3, "medium": 0.5, "high": 0.7}
                if confidence < min_confidence.get(self._sensitivity, 0.5):
                    continue

                # Check assertion status using shared service (negation handling)
                assertion_status = self._check_assertion_status(normalized, category)
                if assertion_status == AssertionStatus.ABSENT:
                    # Crisis indicator is negated - skip this category
                    logger.debug(f"Crisis indicator negated in category {category.value}")
                    continue

                categories_detected.add(category)
                max_severity = max(max_severity, severity)

                # Create indicators (without exposing matched text)
                for start, end in category_matches[:5]:  # Limit to 5 per category
                    indicators.append(CrisisIndicator(
                        category=category,
                        severity=severity,
                        confidence=confidence,
                        start_position=start,
                        end_position=end,
                        context_hash=self._hash_context(text, start, end),
                        clinical_notes=data.get("clinical_note") if include_clinical_notes else None,
                    ))

        # Check compound patterns
        for pattern, severity, note in _COMPOUND_PATTERNS:
            try:
                compiled = re.compile(pattern, re.IGNORECASE)
                if compiled.search(normalized):
                    max_severity = max(max_severity, severity)
                    indicators.append(CrisisIndicator(
                        category=CrisisCategory.SUICIDAL_IDEATION,
                        severity=severity,
                        confidence=0.9,
                        start_position=0,
                        end_position=0,
                        context_hash="compound_pattern",
                        clinical_notes=note if include_clinical_notes else None,
                    ))
            except re.error:
                continue

        # Determine urgency level
        urgency = self._determine_urgency(max_severity, len(indicators))

        # Generate recommendations
        recommendations = self._generate_recommendations(
            categories_detected, max_severity, urgency
        )

        processing_time = (time.time() - start_time) * 1000

        if self._audit_logging:
            logger.info(
                f"Crisis analysis completed: {analysis_id}, "
                f"level={max_severity}, indicators={len(indicators)}, "
                f"time_ms={processing_time:.2f}"
            )

        return CrisisDetectionResult(
            crisis_level=max_severity,
            urgency=urgency,
            categories_detected=list(categories_detected),
            indicator_count=len(indicators),
            indicators=indicators,
            recommended_actions=recommendations,
            requires_immediate_attention=max_severity >= 7,
            clinical_assessment_suggested=max_severity >= 5,
            analysis_timestamp=datetime.utcnow(),
            confidence_score=max(
                (ind.confidence for ind in indicators), default=0.0
            ),
            _analysis_id=analysis_id,
            _processing_time_ms=processing_time,
        )

    def _deduplicate_matches(
        self, matches: List[Tuple[int, int]]
    ) -> List[Tuple[int, int]]:
        """Remove overlapping matches, keeping the longest."""
        if not matches:
            return []

        # Sort by start position, then by length (descending)
        sorted_matches = sorted(
            matches, key=lambda x: (x[0], -(x[1] - x[0]))
        )

        result = [sorted_matches[0]]
        for start, end in sorted_matches[1:]:
            last_start, last_end = result[-1]
            # If no overlap, add to result
            if start >= last_end:
                result.append((start, end))
            # If current is longer and overlaps, replace
            elif end > last_end:
                result[-1] = (last_start, end)

        return result

    def _determine_urgency(
        self, max_severity: int, indicator_count: int
    ) -> UrgencyLevel:
        """Determine response urgency based on severity and indicator count."""
        if max_severity >= 8 or (max_severity >= 7 and indicator_count >= 3):
            return UrgencyLevel.CRITICAL
        if max_severity >= 6 or (max_severity >= 5 and indicator_count >= 5):
            return UrgencyLevel.HIGH
        if max_severity >= 4 or (max_severity >= 3 and indicator_count >= 3):
            return UrgencyLevel.MODERATE
        if max_severity >= 2:
            return UrgencyLevel.LOW
        return UrgencyLevel.NONE

    def _generate_recommendations(
        self,
        categories: Set[CrisisCategory],
        severity: int,
        urgency: UrgencyLevel,
    ) -> List[str]:
        """Generate appropriate recommendations based on detection results."""
        recommendations = []

        if urgency == UrgencyLevel.CRITICAL:
            recommendations.append(
                "IMMEDIATE: Activate crisis intervention protocol"
            )
            recommendations.append(
                "Contact emergency services if safety cannot be assured"
            )
            recommendations.append(
                "Do not leave the individual alone"
            )
        elif urgency == UrgencyLevel.HIGH:
            recommendations.append(
                "HIGH PRIORITY: Conduct immediate safety assessment"
            )
            recommendations.append(
                "Ensure access to crisis support resources"
            )
        elif urgency == UrgencyLevel.MODERATE:
            recommendations.append(
                "Schedule priority follow-up within 24-48 hours"
            )
            recommendations.append(
                "Provide crisis hotline information"
            )

        # Category-specific recommendations
        if CrisisCategory.SUICIDAL_IDEATION in categories:
            recommendations.append(
                "Administer Columbia Suicide Severity Rating Scale (C-SSRS)"
            )
        if CrisisCategory.SELF_HARM in categories:
            recommendations.append(
                "Conduct self-harm risk assessment"
            )
        if CrisisCategory.ABUSE_INDICATORS in categories:
            recommendations.append(
                "Assess safety and consider mandatory reporting obligations"
            )
        if CrisisCategory.SUBSTANCE_ABUSE in categories:
            recommendations.append(
                "Screen for substance use disorders (CAGE/AUDIT)"
            )
        if CrisisCategory.PSYCHOTIC_SYMPTOMS in categories:
            recommendations.append(
                "Urgent psychiatric evaluation recommended"
            )

        return recommendations

    def to_client_response(
        self, result: CrisisDetectionResult
    ) -> Dict[str, Any]:
        """
        Convert detection result to client-safe response format.

        This method ensures no sensitive detection information is exposed.
        """
        return {
            "level": result.crisis_level,
            "urgency": result.urgency.value,
            "categories": [cat.value for cat in result.categories_detected],
            "indicatorCount": result.indicator_count,
            "markers": [
                {
                    "type": ind.category.value,
                    "severity": ind.severity,
                    "confidence": round(ind.confidence, 2),
                }
                for ind in result.indicators[:10]  # Limit exposed indicators
            ],
            "recommendedActions": result.recommended_actions,
            "requiresImmediateAttention": result.requires_immediate_attention,
            "clinicalAssessmentSuggested": result.clinical_assessment_suggested,
            "timestamp": result.analysis_timestamp.isoformat(),
        }


# Singleton instance for API use
_service_instance: Optional[CrisisDetectionService] = None


def get_crisis_detection_service(
    sensitivity: str = "medium"
) -> CrisisDetectionService:
    """Get or create the crisis detection service instance."""
    global _service_instance
    if _service_instance is None:
        _service_instance = CrisisDetectionService(
            sensitivity_level=sensitivity
        )
    return _service_instance


def detect_crisis_indicators(
    text: str,
    sensitivity: str = "medium",
    include_clinical_notes: bool = False,
) -> Dict[str, Any]:
    """
    Convenience function for crisis detection.

    Returns a client-safe response dictionary.

    Args:
        text: Text to analyze
        sensitivity: Detection sensitivity level
        include_clinical_notes: Include clinical guidance

    Returns:
        Dictionary with sanitized detection results
    """
    service = get_crisis_detection_service(sensitivity)
    result = service.detect_crisis_indicators(
        text, include_clinical_notes=include_clinical_notes
    )
    return service.to_client_response(result)
