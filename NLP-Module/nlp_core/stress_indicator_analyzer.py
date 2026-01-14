#!/usr/bin/env python3
"""
Stress Indicator Analyzer Module
Identifies stress markers using Holmes-Rahe adaptation, chronic vs acute stress differentiation,
stress response types (fight/flight/freeze/fawn), burnout stages (Maslach), allostatic load,
stress contagion, toxic stress, and adaptive vs maladaptive coping ratios.
Based on stress theory, burnout literature, and neurobiology research.

References:
- Holmes, T. H., & Rahe, R. H. (1967). The Social Readjustment Rating Scale
- Lazarus, R. S., & Folkman, S. (1984). Stress, Appraisal, and Coping
- Maslach, C., Jackson, S. E., & Leiter, M. P. (1996). Maslach Burnout Inventory
- McEwen, B. S. (1998). Protective and damaging effects of stress mediators
- Van der Kolk, B. (2014). The Body Keeps the Score. Polyvagal theory
"""

import logging
import re
from typing import Dict, List, Optional, Any, Tuple, TYPE_CHECKING
from dataclasses import dataclass, field
from collections import defaultdict
import statistics

if TYPE_CHECKING:
    from .schemas.unified_output import UnifiedNLPOutput

# Import clinical accuracy modules for proper BHS and MBI scoring
from .clinical_accuracy_improvements import (
    BeckHopelessnessScaleDetector,
    MaslachBurnoutInventoryDetector,
    BHSSeverity,
    BurnoutSeverity,
)

logger = logging.getLogger(__name__)


@dataclass
class StressIndicator:
    """Represents a detected stress indicator"""
    indicator_type: str  # stress_vocabulary, urgency, overwhelm, coping, health, external_pressure, deadline_pressure
    stress_category: str  # work, relational, health, financial, time-related
    text_segment: str
    message_index: int
    confidence: float  # 0-1
    severity: str  # mild, moderate, severe
    supporting_evidence: List[str] = field(default_factory=list)


@dataclass
class StressProfile:
    """Overall stress profile for a speaker"""
    speaker_name: str
    overall_stress_level: float = 0.0  # 0-1
    perceived_stress_severity: str = "none"  # none, mild, moderate, high, severe
    stress_source_diversity: int = 0  # How many different stress sources
    urgency_language_prevalence: float = 0.0  # 0-1
    overwhelm_level: float = 0.0  # 0-1
    coping_strategy_count: int = 0
    healthy_coping_attempts: int = 0
    unhealthy_coping_references: int = 0
    health_concern_mentions: int = 0
    sleep_issue_indicators: int = 0
    external_pressure_count: int = 0
    deadline_pressure_count: int = 0
    financial_stress_markers: int = 0
    relational_stress_markers: int = 0
    work_stress_markers: int = 0
    burnout_indicators: int = 0
    recovery_capacity: float = 0.5  # Estimated ability to recover
    support_seeking_behavior: float = 0.0

    # Advanced stress dimensions
    stress_chronicity: str = "acute"  # acute, chronic, recurrent
    stress_response_type: Optional[str] = None  # fight, flight, freeze, fawn
    allostatic_load_score: float = 0.0  # 0-1, cumulative stress burden
    stress_contagion_vulnerability: float = 0.0  # 0-1, susceptibility to others' stress
    toxic_stress_markers: int = 0  # Indicators of chronic toxic stress

    # Burnout assessment (Maslach Burnout Inventory dimensions)
    emotional_exhaustion: float = 0.0  # 0-1
    depersonalization_cynicism: float = 0.0  # 0-1
    reduced_personal_accomplishment: float = 0.0  # 0-1
    burnout_stage: str = "no_burnout"  # no_burnout, early_warning, stage1, stage2, stage3
    burnout_severity: str = "none"  # none, mild, moderate, severe

    # Stress response and coping
    adaptive_coping_ratio: float = 0.0  # 0-1, healthy coping/(healthy+unhealthy)
    maladaptive_coping_markers: int = 0
    stress_resilience_factors: int = 0  # Protective factors present
    vulnerability_factors: int = 0  # Risk factors present

    # Physiological stress markers
    physical_stress_symptoms: int = 0  # Headaches, pain, fatigue, etc.
    stress_related_illness_risk: str = "low"  # low, moderate, high


class StressIndicatorAnalyzer:
    """
    Analyzes stress indicators using evidence-based patterns.
    Based on stress theory, burnout literature (Maslach), and coping theory (Lazarus & Folkman).
    """

    # Stress vocabulary patterns
    STRESS_VOCABULARY_PATTERNS = [
        r'\b(stress|stressed|stressful|anxiety|anxious|pressure|pressured)\b',
        r'\b(overwhelming|overwhelmed|burden|burdened|overloaded|drowning)\b',
        r'\b(exhausted|exhaustion|burned\s+out|burnout|fatigue|fatigued)\b',
        r'\b(worried|worry|concerned|concerned|anxious|nervous|tense)\b',
        r'\b(chaos|chaotic|hectic|frantic|crazy|insane|mad)\b',
        r'\b(panic|panicking|panicked|panic\s+attack)\b',
        r'\b(impossible|too\s+much|can\'t\s+handle|can\'t\s+cope)\b',
    ]

    # Urgency language patterns
    URGENCY_PATTERNS = [
        r'\b(urgent|urgently|immediately|asap|right\s+now|this\s+second)\b',
        r'\b(rushing|rush|hurry|hurried|quick|quicksand|race\s+against)\b',
        r'\b(deadline|deadlines|due\s+soon|running\s+out\s+of\s+time)\b',
        r'\b(no\s+time|time\s+is\s+running\s+out|countdown|last\s+minute)\b',
        r'\b(critical|critical\s+situation|critical\s+timing)\b',
        r'\b(emergency|emergencies|crisis|urgent\s+crisis)\b',
        r'\b(can\'t\s+wait|can\'t\s+delay|must\s+be\s+now|must\s+happen\s+now)\b',
    ]

    # Overwhelm indicators
    OVERWHELM_PATTERNS = [
        r'\b(too\s+much|too\s+many|too\s+hard|too\s+difficult|too\s+complex)\b',
        r'\b(can\'t\s+handle|can\'t\s+cope|can\'t\s+manage|can\'t\s+deal)\b',
        r'\b(drowning|sinking|suffocating|drowning\s+in)\b',
        r'\b(all\s+at\s+once|everything\s+at\s+once|hit\s+me\s+all\s+at\s+once)\b',
        r'\b(lost\s+control|out\s+of\s+control|spinning|chaos)\b',
        r'\b(don\'t\s+know\s+where\s+to\s+start|so\s+much\s+to\s+do|endless\s+list)\b',
    ]

    # Coping mechanism references
    HEALTHY_COPING_PATTERNS = [
        r'\b(exercise|workout|gym|run|walk|yoga|meditation)\b',
        r'\b(talk\s+to|share\s+with|confide\s+in|support)\b',
        r'\b(take\s+a\s+break|rest|relax|self\s+care|treat\s+myself)\b',
        r'\b(breathing|breathe|deep\s+breath|deep\s+breaths)\b',
        r'\b(journaling|journal|write|writing|talk\s+to\s+therapist|therapy)\b',
        r'\b(hobby|hobbies|hobby|passion|interest)\b',
        r'\b(time\s+out|step\s+back|pause|slow\s+down)\b',
        r'\b(positive\s+thinking|reframe|perspective|silver\s+lining)\b',
    ]

    UNHEALTHY_COPING_PATTERNS = [
        r'\b(drinking|drink\s+to|alcohol|drunk|wine|beer)\b',
        r'\b(smoking|cigarette|drug|drugs|high|stoned)\b',
        r'\b(sleep\s+too\s+much|oversleep|binge|binge\s+eating|comfort\s+eat)\b',
        r'\b(isolate|isolation|withdraw|avoid\s+people)\b',
        r'\b(work\s+too\s+much|overwork|no\s+break|no\s+time\s+off)\b',
        r'\b(snap\s+at|yell|anger|lose\s+temper|aggressive)\b',
    ]

    # Sleep and health mentions
    SLEEP_HEALTH_PATTERNS = [
        r'\b(can\'t\s+sleep|insomnia|sleeping\s+issues|sleep\s+problem)\b',
        r'\b(sleep\s+deprived|sleep\s+deprivation|not\s+sleeping|no\s+sleep)\b',
        r'\b(nightmares|bad\s+dreams|waking\s+up|wake\s+up\s+at|wake\s+in)\b',
        r'\b(tired|exhausted|fatigue|fatigued|drowsy|can\'t\s+wake\s+up)\b',
        r'\b(headaches?|migraines|backache|back\s+pain|pain)\b',
        r'\b(sick|illness|ill|cold|flu|getting\s+sick)\b',
        r'\b(appetite|eating|eat\s+less|eat\s+more|not\s+eating)\b',
        r'\b(physical\s+health|health\s+issues|health\s+problems|medical)\b',
    ]

    # External pressure sources
    EXTERNAL_PRESSURE_PATTERNS = [
        r'\b(boss|manager|supervisor|work\s+demands|workload)\b',
        r'\b(family\s+pressure|family\s+expectations|parents?\s+want|spouse\s+wants)\b',
        r'\b(expectations|expectation|should|must|have\s+to|supposed\s+to)\b',
        r'\b(demands\s+on|demands\s+from|pressure\s+from|pressure\s+to)\b',
        r'\b(obligations|obligated|committed|commitment|commitments)\b',
        r'\b(expectations\s+are|expectations\s+of|expected\s+to|expected\s+that)\b',
    ]

    # Deadline and time pressure
    DEADLINE_PRESSURE_PATTERNS = [
        r'\b(deadline|deadlines|due\s+date|due\s+by)\b',
        r'\b(day\s+after\s+tomorrow|next\s+week|next\s+month|soon)\b',
        r'\b(running\s+out\s+of\s+time|time\s+is\s+running\s+out|countdown)\b',
        r'\b(in\s+\d+\s+(days?|weeks?|months?)|by\s+\w+day|before\s+\w+)\b',
        r'\b(last\s+minute|last\s+second|down\s+to\s+the\s+wire)\b',
        r'\b(tomorrow|this\s+week|this\s+month|this\s+year)\b',
    ]

    # Financial stress
    FINANCIAL_STRESS_PATTERNS = [
        r'\b(money|financial|finances|debt|bills|mortgage|rent)\b',
        r'\b(afford|can\'t\s+afford|expensive|cost|costs|paying)\b',
        r'\b(broke|broke|no\s+money|running\s+out\s+of\s+money|poor)\b',
        r'\b(financial\s+pressure|financial\s+stress|money\s+stress)\b',
    ]

    # Relational stress
    RELATIONAL_STRESS_PATTERNS = [
        r'\b(conflict|argument|fighting|fight|disagree|disagreement)\b',
        r'\b(relationship\s+issues|relationship\s+problems|relationship\s+stress)\b',
        r'\b(marriage|divorce|separation|custody|family\s+issues)\b',
        r'\b(difficult\s+person|difficult\s+relationship|toxic)\b',
        r'\b(communication\s+breakdown|can\'t\s+talk|talking\s+to\s+them)\b',
    ]

    # Work stress
    WORK_STRESS_PATTERNS = [
        r'\b(work\s+stress|work\s+pressure|workplace\s+stress|job\s+stress)\b',
        r'\b(boss|manager|coworker|colleague|team)\b',
        r'\b(workload|overwhelm\s+at\s+work|too\s+much\s+work|work\s+overload)\b',
        r'\b(performance|performance\s+review|evaluation|meeting\s+deadlines)\b',
        r'\b(project|projects|assignments|tasks|responsibility|responsibilities)\b',
    ]

    # Burnout indicators - Maslach Burnout Inventory (MBI-22) aligned
    BURNOUT_PATTERNS = [
        r'\b(burned\s+out|burnout|burn\s+out|feeling\s+burned\s+out)\b',
        r'\b(cynical|cynicism|detached|depersonalization)\b',
        r'\b(no\s+longer\s+care|don\'t\s+care\s+anymore|stopped\s+caring)\b',
        r'\b(exhausted|exhaustion|drained|completely\s+drained)\b',
        r'\b(ineffective|ineffectual|can\'t\s+do|can\'t\s+accomplish)\b',
        # NEW: MBI-22 Emotional Exhaustion dimension patterns
        r'\b(emotionally\s+exhausted|emotionally\s+depleted|emotionally\s+drained)',
        r'\b(used\s+up|at\s+the\s+end\s+of\s+my\s+rope|nothing\s+left\s+to\s+give)',
        r'\b(working\s+with\s+people|dealing\s+with\s+people)\s+(is|drains|exhausts)',
        # NEW: MBI-22 Depersonalization/Cynicism dimension
        r'\b(treating\s+like\s+objects|don\'t\s+care\s+about\s+clients|impersonal|detached\s+from)',
        r'\b(callous|hardened|become\s+cynical)\s+(toward|about|since)',
        # NEW: MBI-22 Reduced Personal Accomplishment dimension
        r'\b(not\s+making\s+a\s+difference|no\s+impact|what\'s\s+the\s+point)',
        r'\b(lost\s+sense\s+of|no\s+sense\s+of)\s+(purpose|meaning|accomplishment)',
        r'\b(going\s+through\s+the\s+motions|just\s+showing\s+up|punching\s+the\s+clock)',
    ]

    # Support seeking
    SUPPORT_SEEKING_PATTERNS = [
        r'\b(help|need\s+help|asking\s+for\s+help|seek\s+help)\b',
        r'\b(support|need\s+support|seeking\s+support|emotional\s+support)\b',
        r'\b(therapist|therapy|counselor|counseling|doctor|medical)\b',
        r'\b(talk\s+to|share\s+with|confide\s+in|open\s+up\s+to)\b',
    ]

    # Stress response types (autonomic nervous system responses)
    # Fight response (aggressive/assertive)
    FIGHT_RESPONSE_PATTERNS = [
        r'\b(angry|furious|aggressive|want\s+to\s+fight|confront|argue)\b',
        r'\b(won\'t\s+tolerate|demand|push\s+back|stand\s+up)\b',
        r'\b(reaction|react|defensive|stand\s+my\s+ground)\b',
    ]

    # Flight response (escape/avoidance)
    FLIGHT_RESPONSE_PATTERNS = [
        r'\b(escape|run\s+away|leave|get\s+out|withdraw|avoid)\b',
        r'\b(want\s+to\s+leave|can\'t\s+stay|need\s+to\s+go|leave\s+town)\b',
        r'\b(distract|busy\s+myself|keep\s+moving|can\'t\s+sit\s+still)\b',
    ]

    # Freeze response (immobilization/numbness)
    FREEZE_RESPONSE_PATTERNS = [
        r'\b(paralyzed|frozen|stuck|can\'t\s+move|immobilized)\b',
        r'\b(blank|nothing|shutdown|dissociated|numb)\b',
        r'\b(can\'t\s+act|stuck\s+in|overwhelmed\s+by)\b',
    ]

    # Fawn response (people-pleasing/compliance)
    FAWN_RESPONSE_PATTERNS = [
        r'\b(appease|keep\s+peace|avoid\s+conflict|make\s+them\s+happy)\b',
        r'\b(put\s+others\s+first|sacrifice|give\s+in|go\s+along)\b',
        r'\b(don\'t\s+want\s+to\s+upset|trying\s+to\s+please|do\s+what|take\s+care\s+of)\b',
    ]

    # Chronic/toxic stress markers
    CHRONIC_STRESS_PATTERNS = [
        r'\b(ongoing|constant|persistent|endless|never\s+ends)\b',
        r'\b(for\s+years|for\s+months|long\s+time|lasting)\b',
        r'\b(used\s+to\s+it|normal\s+now|just\s+how\s+it\s+is)\b',
    ]

    # Allostatic load (cumulative stress burden) patterns - McEwen Framework
    ALLOSTATIC_LOAD_PATTERNS = [
        r'\b(multiple|layers|everything|all\s+at\s+once|piling\s+up)\b',
        r'\b(no\s+break|no\s+relief|never\s+stop|constant\s+demands)\b',
        r'\b(on\s+top\s+of|in\s+addition\s+to|more\s+and\s+more|keep\s+adding)\b',
        # NEW: Expanded allostatic load patterns (PSS-10 aligned)
        r'\b(cumulative|compounding|stacking)\s+(stress|pressure|demands|weight)',
        r'\b(wear\s+and\s+tear|wearing\s+me\s+down|ground\s+down)\s+(by|from)',
        r'\b(chronic|sustained|prolonged|unrelenting)\s+(stress|pressure|demands)',
        r'\b(body\s+is|my\s+body\'s)\s+(breaking\s+down|giving\s+out|failing|protesting)',
        r'\b(stress\s+is\s+taking|toll\s+on)\s+(my\s+)?(body|health|mind)',
    ]

    # NEW: Perceived Stress Scale (PSS-10) aligned patterns
    PSS_UPSET_PATTERNS = [
        r'\b(upset|unsettled|rattled|disturbed)\s+(by|because|about)\s+\w+\s+(unexpected|surprise)',
        r'\b(unable\s+to\s+control|can\'t\s+control|out\s+of\s+control)\s+(important\s+things|my\s+life)',
        r'\b(nervous|anxious|on\s+edge)\s+(and|or)\s+(stressed|tense)',
        r'\b(can\'t\s+cope|unable\s+to\s+cope|struggling\s+to\s+cope)\s+with\s+\w+',
        r'\b(felt\s+confident|feel\s+confident)\s+about\s+(handling|dealing)',  # Reverse scored
        r'\b(things\s+are\s+going|everything\'s\s+going)\s+(my\s+way|well)',  # Reverse scored
    ]

    # NEW: Holmes-Rahe Life Stress patterns (major life events)
    HOLMES_RAHE_PATTERNS = [
        r'\b(death|died|passed\s+away|lost)\s+(of\s+)?(spouse|partner|parent|child|sibling|loved\s+one)',
        r'\b(divorce|separated|separation|marriage\s+ending|relationship\s+ended)',
        r'\b(fired|laid\s+off|lost\s+my\s+job|terminated|let\s+go)',
        r'\b(major\s+illness|serious\s+illness|diagnosed\s+with|health\s+crisis)',
        r'\b(jail|prison|incarcerated|legal\s+trouble|arrested)',
        r'\b(foreclosure|bankruptcy|major\s+financial|financial\s+ruin)',
        r'\b(pregnant|pregnancy|having\s+a\s+baby|new\s+baby)',
        r'\b(moving|relocated|moved\s+to|new\s+home|new\s+city)',
    ]

    # Stress resilience/protective factors
    RESILIENCE_PATTERNS = [
        r'\b(strong|resilient|manage|handling|coping|getting\s+by)\b',
        r'\b(support|family|friends|help|lean\s+on)\b',
        r'\b(time\s+off|rest|vacation|break|relax)\b',
    ]

    # Maslach Burnout Dimensions
    EMOTIONAL_EXHAUSTION_PATTERNS = [
        r'\b(exhausted|drained|tired|fatigued|worn\s+out)\b',
        r'\b(nothing\s+left|empty|burned\s+out|burned\s+down)\b',
    ]

    DEPERSONALIZATION_PATTERNS = [
        r'\b(cynical|don\'t\s+care|detached|not\s+interested|don\'t\s+care\s+anymore)\b',
        r'\b(treated\s+like|just\s+a|losing\s+patience|frustrated\s+with)\b',
    ]

    REDUCED_ACCOMPLISHMENT_PATTERNS = [
        r'\b(unproductive|ineffective|nothing\s+matters|waste\s+of\s+time)\b',
        r'\b(not\s+good\s+enough|failing|can\'t\s+do\s+anything)\b',
    ]

    def __init__(self):
        """Initialize stress indicator analyzer with clinical scoring modules."""
        # Initialize clinical-grade MBI detector for proper burnout staging
        self._mbi_detector = MaslachBurnoutInventoryDetector()
        # Initialize BHS detector for hopelessness assessment
        self._bhs_detector = BeckHopelessnessScaleDetector()
        logger.info("StressIndicatorAnalyzer initialized with MBI and BHS clinical modules")

    def analyze_stress_indicators(self, messages: List[Dict]) -> Dict[str, Any]:
        """
        Analyze stress indicators across a conversation.

        Args:
            messages: List of message dictionaries with 'text' and 'sender' keys

        Returns:
            Dict with detected stress indicators and profiles per speaker
        """
        logger.info(f"Analyzing stress indicators in {len(messages)} messages")

        all_indicators: Dict[str, List[StressIndicator]] = defaultdict(list)
        stress_profiles: Dict[str, StressProfile] = {}
        # Collect full text per speaker for MBI/BHS analysis
        speaker_texts: Dict[str, List[str]] = defaultdict(list)

        for idx, message in enumerate(messages):
            text = message.get('text', '')
            sender = message.get('sender', 'Unknown')

            if not text.strip():
                continue

            # Collect text for clinical analysis
            speaker_texts[sender].append(text)

            # Detect all stress indicators
            indicators = self._detect_message_indicators(text, idx, sender)
            all_indicators[sender].extend(indicators)

        # Build profiles for each speaker with MBI/BHS clinical analysis
        for speaker, indicators in all_indicators.items():
            combined_text = ' '.join(speaker_texts.get(speaker, []))
            stress_profiles[speaker] = self._build_stress_profile(
                speaker, indicators, combined_text
            )

        logger.info(
            f"Detected {sum(len(i) for i in all_indicators.values())} total stress indicators"
        )

        return {
            'stress_indicators_by_speaker': dict(all_indicators),
            'stress_profiles': stress_profiles,
            'summary': self._generate_summary(stress_profiles),
        }

    def _detect_message_indicators(
        self, text: str, message_index: int, sender: str
    ) -> List[StressIndicator]:
        """Detect all stress indicators in a single message."""
        indicators: List[StressIndicator] = []

        # Stress vocabulary
        stress_vocab_results = self._detect_stress_vocabulary(text, message_index)
        indicators.extend(stress_vocab_results)

        # Urgency language
        urgency_results = self._detect_urgency_language(text, message_index)
        indicators.extend(urgency_results)

        # Overwhelm
        overwhelm_results = self._detect_overwhelm(text, message_index)
        indicators.extend(overwhelm_results)

        # Coping mechanisms
        coping_results = self._detect_coping_mechanisms(text, message_index)
        indicators.extend(coping_results)

        # Sleep/health mentions
        health_results = self._detect_health_mentions(text, message_index)
        indicators.extend(health_results)

        # External pressure
        pressure_results = self._detect_external_pressure(text, message_index)
        indicators.extend(pressure_results)

        # Deadline pressure
        deadline_results = self._detect_deadline_pressure(text, message_index)
        indicators.extend(deadline_results)

        # Financial stress
        financial_results = self._detect_financial_stress(text, message_index)
        indicators.extend(financial_results)

        # Relational stress
        relational_results = self._detect_relational_stress(text, message_index)
        indicators.extend(relational_results)

        # Work stress
        work_results = self._detect_work_stress(text, message_index)
        indicators.extend(work_results)

        # Burnout
        burnout_results = self._detect_burnout(text, message_index)
        indicators.extend(burnout_results)

        return indicators

    def _detect_stress_vocabulary(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect stress vocabulary patterns."""
        indicators: List[StressIndicator] = []

        for pattern in self.STRESS_VOCABULARY_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                severity = self._determine_stress_severity(match.group())

                indicators.append(
                    StressIndicator(
                        indicator_type='stress_vocabulary',
                        stress_category='general',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.75,
                        severity=severity,
                        supporting_evidence=['stress language'],
                    )
                )

        return indicators

    def _detect_urgency_language(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect urgency language patterns."""
        indicators: List[StressIndicator] = []

        for pattern in self.URGENCY_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='urgency',
                        stress_category='time-related',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.72,
                        severity='moderate',
                        supporting_evidence=['urgency language'],
                    )
                )

        return indicators

    def _detect_overwhelm(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect overwhelm indicators."""
        indicators: List[StressIndicator] = []

        for pattern in self.OVERWHELM_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='overwhelm',
                        stress_category='general',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.78,
                        severity='severe',
                        supporting_evidence=['overwhelm expressed'],
                    )
                )

        return indicators

    def _detect_coping_mechanisms(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect coping mechanism references."""
        indicators: List[StressIndicator] = []

        for pattern in self.HEALTHY_COPING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='coping',
                        stress_category='general',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.70,
                        severity='mild',
                        supporting_evidence=['healthy coping attempt'],
                    )
                )

        for pattern in self.UNHEALTHY_COPING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='coping',
                        stress_category='general',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.65,
                        severity='severe',
                        supporting_evidence=['unhealthy coping pattern'],
                    )
                )

        return indicators

    def _detect_health_mentions(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect sleep and health mentions."""
        indicators: List[StressIndicator] = []

        for pattern in self.SLEEP_HEALTH_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicator_type = 'health'
                stress_category = 'health'

                indicators.append(
                    StressIndicator(
                        indicator_type=indicator_type,
                        stress_category=stress_category,
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.72,
                        severity='moderate',
                        supporting_evidence=['health/sleep impact'],
                    )
                )

        return indicators

    def _detect_external_pressure(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect external pressure sources."""
        indicators: List[StressIndicator] = []

        for pattern in self.EXTERNAL_PRESSURE_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='external_pressure',
                        stress_category='general',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.68,
                        severity='moderate',
                        supporting_evidence=['external pressure'],
                    )
                )

        return indicators

    def _detect_deadline_pressure(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect deadline and time pressure."""
        indicators: List[StressIndicator] = []

        for pattern in self.DEADLINE_PRESSURE_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='deadline_pressure',
                        stress_category='time-related',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.75,
                        severity='moderate',
                        supporting_evidence=['deadline pressure'],
                    )
                )

        return indicators

    def _detect_financial_stress(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect financial stress markers."""
        indicators: List[StressIndicator] = []

        for pattern in self.FINANCIAL_STRESS_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='external_pressure',
                        stress_category='financial',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.70,
                        severity='moderate',
                        supporting_evidence=['financial stress'],
                    )
                )

        return indicators

    def _detect_relational_stress(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect relational stress markers."""
        indicators: List[StressIndicator] = []

        for pattern in self.RELATIONAL_STRESS_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='external_pressure',
                        stress_category='relational',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.72,
                        severity='moderate',
                        supporting_evidence=['relational conflict/stress'],
                    )
                )

        return indicators

    def _detect_work_stress(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect work stress markers."""
        indicators: List[StressIndicator] = []

        for pattern in self.WORK_STRESS_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='external_pressure',
                        stress_category='work',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.73,
                        severity='moderate',
                        supporting_evidence=['work-related stress'],
                    )
                )

        return indicators

    def _detect_burnout(self, text: str, message_index: int) -> List[StressIndicator]:
        """Detect burnout indicators."""
        indicators: List[StressIndicator] = []

        for pattern in self.BURNOUT_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    StressIndicator(
                        indicator_type='stress_vocabulary',
                        stress_category='work',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.80,
                        severity='severe',
                        supporting_evidence=['burnout indicators'],
                    )
                )

        return indicators

    def _determine_stress_severity(self, text: str) -> str:
        """Determine severity from stress language."""
        severe_terms = ['panic', 'panic attack', 'completely overwhelmed', 'burnout', 'exhausted']
        moderate_terms = ['stress', 'anxious', 'worried', 'pressure', 'overwhelmed']

        text_lower = text.lower()

        if any(term in text_lower for term in severe_terms):
            return 'severe'
        elif any(term in text_lower for term in moderate_terms):
            return 'moderate'
        return 'mild'

    def _extract_context(self, text: str, position: int, context_length: int = 60) -> str:
        """Extract context around a match position."""
        start = max(0, position - context_length)
        end = min(len(text), position + context_length)
        return text[start:end].strip()

    def _build_stress_profile(
        self, speaker_name: str, indicators: List[StressIndicator], combined_text: str = ""
    ) -> StressProfile:
        """Build stress profile for a speaker with clinical MBI/BHS scoring.

        Args:
            speaker_name: Name of the speaker
            indicators: List of detected stress indicators
            combined_text: Combined text from all speaker messages for MBI/BHS analysis

        Returns:
            StressProfile with computed burnout stages and clinical scores
        """
        profile = StressProfile(speaker_name=speaker_name)

        if not indicators and not combined_text:
            return profile

        # Count each type
        stress_types: Dict[str, int] = defaultdict(int)
        categories: Dict[str, int] = defaultdict(int)
        severity_scores = {'mild': 1, 'moderate': 2, 'severe': 3}
        severity_values = []

        for indicator in indicators:
            stress_types[indicator.indicator_type] += 1
            categories[indicator.stress_category] += 1
            severity_values.append(severity_scores.get(indicator.severity, 1))

        # Count specific markers
        profile.external_pressure_count = stress_types.get('external_pressure', 0)
        profile.deadline_pressure_count = stress_types.get('deadline_pressure', 0)
        profile.financial_stress_markers = sum(
            1 for ind in indicators if ind.stress_category == 'financial'
        )
        profile.relational_stress_markers = sum(
            1 for ind in indicators if ind.stress_category == 'relational'
        )
        profile.work_stress_markers = sum(
            1 for ind in indicators if ind.stress_category == 'work'
        )
        profile.health_concern_mentions = stress_types.get('health', 0)
        profile.sleep_issue_indicators = sum(
            1 for ind in indicators
            if 'sleep' in ind.text_segment.lower() or 'insomnia' in ind.text_segment.lower()
        )

        # Coping strategies
        profile.coping_strategy_count = stress_types.get('coping', 0)
        profile.healthy_coping_attempts = sum(
            1 for ind in indicators
            if ind.indicator_type == 'coping' and 'healthy' in str(ind.supporting_evidence).lower()
        )
        profile.unhealthy_coping_references = sum(
            1 for ind in indicators
            if ind.indicator_type == 'coping' and 'unhealthy' in str(ind.supporting_evidence).lower()
        )

        # Burnout
        profile.burnout_indicators = sum(
            1 for ind in indicators if 'burnout' in ind.text_segment.lower()
        )

        # Diversity of stress sources
        profile.stress_source_diversity = len(categories)

        # Overall stress level
        total = len(indicators)
        if total == 0:
            profile.overall_stress_level = 0.0
        else:
            # Weighted calculation
            overwhelm_weight = stress_types.get('overwhelm', 0) * 2
            stress_vocab_weight = stress_types.get('stress_vocabulary', 0)
            other_weight = total - stress_types.get('overwhelm', 0) - stress_types.get('stress_vocabulary', 0)

            profile.overall_stress_level = min(
                (overwhelm_weight + stress_vocab_weight + other_weight) / (total + 5), 1.0
            )

        # Perceived stress severity
        if profile.overall_stress_level < 0.2:
            profile.perceived_stress_severity = 'none'
        elif profile.overall_stress_level < 0.4:
            profile.perceived_stress_severity = 'mild'
        elif profile.overall_stress_level < 0.6:
            profile.perceived_stress_severity = 'moderate'
        elif profile.overall_stress_level < 0.8:
            profile.perceived_stress_severity = 'high'
        else:
            profile.perceived_stress_severity = 'severe'

        # Urgency prevalence
        profile.urgency_language_prevalence = stress_types.get('urgency', 0) / max(total, 1)

        # Overwhelm level
        profile.overwhelm_level = stress_types.get('overwhelm', 0) / max(total, 1)

        # Recovery capacity (inverse relationship to stress)
        profile.recovery_capacity = max(0.0, 1.0 - profile.overall_stress_level)

        # Support seeking behavior
        profile.support_seeking_behavior = 0.0  # Would require additional indicators

        # =================================================================
        # CLINICAL MBI (Maslach Burnout Inventory) ANALYSIS
        # =================================================================
        # Compute proper burnout_stage using MBI-16 clinical scoring
        if combined_text:
            try:
                mbi_result = self._mbi_detector.analyze_text(combined_text)

                # Map MBI dimension scores to profile (0-1 normalized from 0-6 scale)
                profile.emotional_exhaustion = mbi_result.emotional_exhaustion_score / 6.0
                profile.depersonalization_cynicism = mbi_result.cynicism_score / 6.0
                # Professional efficacy is reverse-scored: low PE = high burnout indicator
                # Invert it: (6 - score) / 6 gives burnout indicator where high = more burnout risk
                profile.reduced_personal_accomplishment = (6.0 - mbi_result.professional_efficacy_score) / 6.0

                # Map MBI burnout_stage (0-5) to profile's burnout_stage string
                # 0=honeymoon, 1=onset, 2=chronic, 3=crisis, 4=enmeshment, 5=habitual
                stage_mapping = {
                    0: "no_burnout",
                    1: "early_burnout",
                    2: "moderate_burnout",
                    3: "moderate_burnout",
                    4: "severe_burnout",
                    5: "severe_burnout"
                }
                profile.burnout_stage = stage_mapping.get(mbi_result.burnout_stage, "no_burnout")

                # Map MBI overall_severity to burnout_severity
                severity_mapping = {
                    BurnoutSeverity.NO_BURNOUT: "none",
                    BurnoutSeverity.LOW: "mild",
                    BurnoutSeverity.MODERATE: "moderate",
                    BurnoutSeverity.HIGH: "severe",
                    BurnoutSeverity.SEVERE: "severe"
                }
                profile.burnout_severity = severity_mapping.get(
                    mbi_result.overall_severity, "none"
                )

                # Calculate allostatic load from MBI dimensions
                # Higher combined scores = higher allostatic load
                profile.allostatic_load_score = min(1.0, (
                    profile.emotional_exhaustion * 0.4 +
                    profile.depersonalization_cynicism * 0.3 +
                    profile.reduced_personal_accomplishment * 0.3
                ))

                logger.debug(
                    f"MBI analysis for {speaker_name}: "
                    f"EE={profile.emotional_exhaustion:.2f}, "
                    f"CY={profile.depersonalization_cynicism:.2f}, "
                    f"PE_inv={profile.reduced_personal_accomplishment:.2f}, "
                    f"stage={profile.burnout_stage}"
                )
            except Exception as e:
                logger.warning(f"MBI analysis failed for {speaker_name}: {e}")
                # Keep default values on failure

        # =================================================================
        # STRESS RESPONSE TYPE DETECTION
        # =================================================================
        # Detect fight/flight/freeze/fawn based on patterns in combined text
        if combined_text:
            profile.stress_response_type = self._detect_stress_response_type(combined_text)

        # =================================================================
        # ADAPTIVE COPING RATIO
        # =================================================================
        healthy = profile.healthy_coping_attempts
        unhealthy = profile.unhealthy_coping_references
        if healthy + unhealthy > 0:
            profile.adaptive_coping_ratio = healthy / (healthy + unhealthy)
        else:
            profile.adaptive_coping_ratio = 0.5  # Neutral when no coping detected

        return profile

    def _detect_stress_response_type(self, text: str) -> Optional[str]:
        """Detect dominant stress response type (fight/flight/freeze/fawn).

        Based on polyvagal theory and trauma response patterns.

        Args:
            text: Text to analyze

        Returns:
            Dominant stress response type or None if unclear
        """
        text_lower = text.lower()
        response_scores = {
            'fight': 0,
            'flight': 0,
            'freeze': 0,
            'fawn': 0
        }

        # Fight response patterns
        for pattern in self.FIGHT_RESPONSE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                response_scores['fight'] += 1

        # Flight response patterns
        for pattern in self.FLIGHT_RESPONSE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                response_scores['flight'] += 1

        # Freeze response patterns
        for pattern in self.FREEZE_RESPONSE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                response_scores['freeze'] += 1

        # Fawn response patterns
        for pattern in self.FAWN_RESPONSE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                response_scores['fawn'] += 1

        # Return dominant response type if clear winner, else None
        max_score = max(response_scores.values())
        if max_score >= 2:  # Require at least 2 matches for confident classification
            dominant = max(response_scores, key=response_scores.get)
            return dominant
        elif max_score == 1:
            # Single match - lower confidence
            dominant = max(response_scores, key=response_scores.get)
            return dominant

        return None

    def _generate_summary(self, stress_profiles: Dict[str, StressProfile]) -> Dict[str, Any]:
        """Generate summary statistics."""
        if not stress_profiles:
            return {
                'total_speakers_analyzed': 0,
                'high_stress_speakers': 0,
                'avg_stress_level': 0.0,
            }

        stress_levels = [p.overall_stress_level for p in stress_profiles.values()]
        high_stress_count = sum(
            1 for p in stress_profiles.values()
            if p.overall_stress_level > 0.6
        )

        severity_distribution = defaultdict(int)
        for profile in stress_profiles.values():
            severity_distribution[profile.perceived_stress_severity] += 1

        avg_work_stress = statistics.mean(
            [p.work_stress_markers for p in stress_profiles.values()]
        ) if stress_profiles else 0.0

        avg_relational_stress = statistics.mean(
            [p.relational_stress_markers for p in stress_profiles.values()]
        ) if stress_profiles else 0.0

        coping_attempts = sum(
            p.healthy_coping_attempts + p.unhealthy_coping_references
            for p in stress_profiles.values()
        )

        burnout_count = sum(
            1 for p in stress_profiles.values()
            if p.burnout_indicators > 0
        )

        return {
            'total_speakers_analyzed': len(stress_profiles),
            'high_stress_speakers': high_stress_count,
            'avg_stress_level': statistics.mean(stress_levels) if stress_levels else 0.0,
            'perceived_stress_distribution': dict(severity_distribution),
            'avg_work_stress_markers': avg_work_stress,
            'avg_relational_stress_markers': avg_relational_stress,
            'total_coping_attempts': coping_attempts,
            'speakers_with_coping_strategies': sum(
                1 for p in stress_profiles.values()
                if p.coping_strategy_count > 0
            ),
            'speakers_showing_burnout_indicators': burnout_count,
            'sleep_issue_prevalence': sum(
                1 for p in stress_profiles.values()
                if p.sleep_issue_indicators > 0
            ),
        }

    def to_unified_output(
        self,
        result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> "UnifiedNLPOutput":
        """Convert analyzer output to unified format.

        Args:
            result: Result dictionary from analyze_stress_indicators()
            messages: Original messages (optional)
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput: Standardized output format
        """
        from .schemas.adapters import StressIndicatorAdapter

        # Convert StressIndicator dataclasses to dicts if needed
        converted_indicators = {}
        for speaker, indicators in result.get('stress_indicators_by_speaker', {}).items():
            converted_indicators[speaker] = [
                {
                    'indicator_type': ind.indicator_type,
                    'stress_category': ind.stress_category,
                    'text_segment': ind.text_segment,
                    'message_index': ind.message_index,
                    'confidence': ind.confidence,
                    'severity': ind.severity,
                    'supporting_evidence': ind.supporting_evidence,
                } if hasattr(ind, 'indicator_type') else ind
                for ind in indicators
            ]

        # Convert StressProfile dataclasses to dicts if needed
        converted_profiles = {}
        for speaker, profile in result.get('stress_profiles', {}).items():
            if hasattr(profile, 'speaker_name'):
                converted_profiles[speaker] = {
                    'speaker_name': profile.speaker_name,
                    'overall_stress_level': profile.overall_stress_level,
                    'perceived_stress_severity': profile.perceived_stress_severity,
                    'stress_source_diversity': profile.stress_source_diversity,
                    'urgency_language_prevalence': profile.urgency_language_prevalence,
                    'overwhelm_level': profile.overwhelm_level,
                    'coping_strategy_count': profile.coping_strategy_count,
                    'healthy_coping_attempts': profile.healthy_coping_attempts,
                    'unhealthy_coping_references': profile.unhealthy_coping_references,
                    'health_concern_mentions': profile.health_concern_mentions,
                    'sleep_issue_indicators': profile.sleep_issue_indicators,
                    'external_pressure_count': profile.external_pressure_count,
                    'deadline_pressure_count': profile.deadline_pressure_count,
                    'financial_stress_markers': profile.financial_stress_markers,
                    'relational_stress_markers': profile.relational_stress_markers,
                    'work_stress_markers': profile.work_stress_markers,
                    'burnout_indicators': profile.burnout_indicators,
                    'recovery_capacity': profile.recovery_capacity,
                    'support_seeking_behavior': profile.support_seeking_behavior,
                    'stress_chronicity': profile.stress_chronicity,
                    'stress_response_type': profile.stress_response_type,
                    'allostatic_load_score': profile.allostatic_load_score,
                    'emotional_exhaustion': profile.emotional_exhaustion,
                    'depersonalization_cynicism': profile.depersonalization_cynicism,
                    'reduced_personal_accomplishment': profile.reduced_personal_accomplishment,
                    'burnout_stage': profile.burnout_stage,
                }
            else:
                converted_profiles[speaker] = profile

        result_dict = {
            'stress_indicators_by_speaker': converted_indicators,
            'stress_profiles': converted_profiles,
            'summary': result.get('summary', {}),
        }

        return StressIndicatorAdapter.to_unified(result_dict, messages=messages, processing_time_ms=processing_time_ms)
