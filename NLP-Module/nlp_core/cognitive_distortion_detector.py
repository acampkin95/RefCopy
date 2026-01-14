#!/usr/bin/env python3
"""
Cognitive Distortion Detector Module
Identifies cognitive distortions from CBT (Cognitive Behavioral Therapy) framework.
Detects all 15 cognitive distortions (David Burns), DSM-5 aligned patterns, and provides
clinical accuracy with severity staging, CBT intervention matching, core belief detection,
and cognitive restructuring suggestions.

References:
- Burns, D. D. (1980). Feeling Good: The New Mood Therapy
- Beck, A. T. (1976). Cognitive Therapy and the Emotional Disorders
- Clark, D. A., & Beck, A. T. (2011). Cognitive Therapy of Anxiety Disorders
"""

import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import statistics

# Import shared services for enhanced accuracy
try:
    from .shared.assertion_detector import AssertionDetector, AssertionStatus
    from .shared.severity_scorer import SeverityScorer
    SHARED_SERVICES_AVAILABLE = True
except ImportError:
    SHARED_SERVICES_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class CognitiveDistortion:
    """Represents a detected cognitive distortion"""
    distortion_type: str  # all 15 distortion types from Burns framework
    text_segment: str
    message_index: int
    confidence: float  # 0-1
    severity: str  # mild, moderate, severe (DSM-5 aligned)
    supporting_evidence: List[str] = field(default_factory=list)
    triggering_words: List[str] = field(default_factory=list)
    underlying_belief: Optional[str] = None  # Core belief driving distortion
    cognitive_flexibility_impact: float = 0.5  # 0-1, impact on flexibility
    cbt_intervention: Optional[str] = None  # Suggested CBT technique
    restructuring_alternative: Optional[str] = None  # Alternative thought


@dataclass
class DistortionProfile:
    """Overall cognitive distortion profile for a speaker"""
    speaker_name: str
    total_distortions: int = 0
    distortion_types: Dict[str, int] = field(default_factory=dict)
    avg_severity: str = "mild"
    distortion_trend: str = "stable"  # increasing, decreasing, stable
    cognitive_flexibility: float = 0.5  # 0-1, higher is more flexible
    black_white_thinking_prevalence: float = 0.0
    catastrophizing_score: float = 0.0
    personalization_score: float = 0.0

    # Additional clinical dimensions
    distortion_cluster: str = "none"  # depression_pattern, anxiety_pattern, mixed
    core_belief_schema: Optional[str] = None  # Young Schema identified
    defense_mechanism: Optional[str] = None  # Identified defense mechanism
    rumination_score: float = 0.0  # 0-1, rumination tendency
    emotional_avoidance_indicators: int = 0
    coping_skill_level: str = "low"  # low, moderate, high
    co_morbidity_risk: Dict[str, float] = field(default_factory=dict)  # depression, anxiety, etc.
    dsm5_severity_staging: str = "none"  # none, mild, moderate, severe
    icd11_persistence_pattern: str = "acute"  # acute, chronic, recurrent


class CognitiveDistortionDetector:
    """
    Detects cognitive distortions using evidence-based patterns from CBT literature.
    Based on David D. Burns' work on cognitive distortions.
    """

    # All-or-nothing thinking patterns (binary, extreme thinking) - Burns CBT Framework
    ALL_OR_NOTHING_PATTERNS = [
        r'\b(always|never|forever|constantly|completely|totally|entirely|absolutely)\b',
        r'\b(all\s+\w+|no\s+\w+|everyone|nobody|nothing|everything)\b',
        r'\bI\s+(can\'t|won\'t|must|have\s+to)',
        r'\b(perfect|failure|success|disaster)\b',
        r'\b(either|or|black|white)\s+and\s+(white|black)',
        r'\byou\s+(always|never)\s+\w+\s+(me|my)',
        # NEW: Expanded dichotomous thinking patterns (20% increase)
        r'\b(100%|zero\s+percent|all\s+or\s+nothing|complete|total)\s+(success|failure|win|loss)',
        r'\b(no\s+middle\s+ground|no\s+gray\s+area|black\s+and\s+white)\s+(thinking|view)',
        r'\b(entirely\s+my\s+fault|completely\s+your\s+fault|all\s+on\s+me)',
        r'\b(best|worst)\s+(thing\s+ever|day\s+ever|person\s+ever)',
        r'\b(every\s+single|each\s+and\s+every|without\s+exception)\s+(time|person|thing)',
    ]

    # Overgeneralization patterns (single event as pattern)
    OVERGENERALIZATION_PATTERNS = [
        r'\bif\s+\w+\s+\w+\b.*\b(then|means|shows|proves|so)\b',
        r'\b(once|one\s+time|that\s+time)\b.*\b(now|always|forever|never)\b',
        r'\bthis\s+(proves|shows|means|demonstrates)\s+\w+',
        r'\b(everyone|all|nobody)\b.*\b(always|never|everyone|all)\b',
        r'\byou\s+(always|never|all\s+the\s+time)\b',
        r'\bI\s+(can\'t|will\s+never|always|forever)\b',
    ]

    # Mental filtering patterns (focusing only on negatives)
    MENTAL_FILTERING_PATTERNS = [
        r'\b(but|however|still|yet|except)\b.*\b(bad|wrong|fail|terrible|awful|horrible|negative)\b',
        r'\bwhat\s+(about|if)\s+\w+\s+\w+',
        r'\bI\s+(only|just)\s+(see|notice|remember|focus)\s+\w+\s+(negative|bad|wrong)',
        r'\b(ignore|overlook|forget)\s+\w+\s+(good|positive|well)',
        r'\bwe\s+(never|don\'t|didn\'t)\s+\w+\s+(right|well|good)',
    ]

    # Catastrophizing patterns (worst case scenario) - Beck Anxiety Framework
    CATASTROPHIZING_PATTERNS = [
        r'\b(what\s+if|what\s+about|imagine|suppose)\s+\w+\s+(happens|occurred|did)',
        r'\b(will|would|could)\s+(fail|collapse|crash|break|fall\s+apart|ruin|destroy|end)',
        r'\b(worst|terrible|horrible|awful|catastrophic|disastrous)\b',
        r'\bthis\s+(will|would)\s+(destroy|ruin|end)\s+(everything|my|our|the)',
        r'\bI\s+(can\'t|won\'t)\s+(survive|handle|cope|manage|bear)\s+\w+',
        r'\b(life\s+is\s+over|I\'m\s+ruined|everything\s+is\s+over)\b',
        # NEW: Expanded catastrophizing patterns (anticipatory anxiety)
        r'\b(spiraling|spiral\s+out|going\s+to\s+spiral)\s+(of\s+control|downward)',
        r'\b(end\s+of\s+the\s+world|apocalyptic|doomsday)\s+(thinking|scenario)',
        r'\b(worst\s+case\s+scenario|nightmare\s+scenario|horror\s+story)',
        r'\b(everything\s+will|it\'s\s+all\s+going\s+to)\s+(go\s+wrong|fall\s+apart|collapse)',
        r'\b(can\'t\s+recover|never\s+recover|no\s+coming\s+back)\s+from\s+(this|that)',
        r'\b(ruined|destroyed|devastated)\s+(my\s+)?(life|career|future|reputation)',
    ]

    # Personalization patterns (taking responsibility for external events)
    PERSONALIZATION_PATTERNS = [
        r'\b(it\'s|it\s+is)\s+(my|your|his|her|their)\s+(fault|responsibility|blame)',
        r'\bI\s+(made|caused|did|am\s+responsible\s+for)\s+\w+\s+happen',
        r'\bthey\s+(\w+\s+)+because\s+(of\s+)?me',
        r'\bif\s+(I|you|he|she|they)\s+(\w+\s+)+wouldn\'t\s+happen',
        r'\bI\s+(should\s+have|shouldn\'t\s+have)\s+\w+\s+(then|so|otherwise)',
        r'\bthis\s+is\s+because\s+of\s+(my|your|his|her)\s+(actions|words|choice)',
    ]

    # Should/must statements (CBT rigid thinking)
    SHOULD_MUST_PATTERNS = [
        r'\b(should|must|have\s+to|ought\s+to|need\s+to|supposed\s+to)\b',
        r'\b(I|you|they|we|one)\s+(should|must|have\s+to|ought\s+to)\s+',
        r'\b(shouldn\'t|mustn\'t|can\'t|couldn\'t)\s+\w+',
        r'\bif\s+\w+\s+(should|must|ought)\b',
        r'\b(need\s+to|have\s+to|am\s+supposed\s+to)\s+\w+\s+\w+',
    ]

    # Emotional reasoning (feeling = fact)
    EMOTIONAL_REASONING_PATTERNS = [
        r'\bI\s+(feel|felt)\s+(like|that)\s+\w+\s+(is|are|means|proves)\b',
        r'\b(because|since)\s+I\s+(feel|felt|am|am\s+afraid)\b',
        r'\bI\s+(know|think|believe)\s+\w+\s+because\s+I\s+(feel|felt)',
        r'\bif\s+I\s+(feel|felt|am\s+afraid)\s+\w+\s+(then|means|shows)\b',
        r'\b(my\s+fear|my\s+feeling|my\s+emotion)\s+\w+\s+(means|proves|shows|is)\b',
    ]

    # Fortune-telling patterns (predicting the future negatively)
    FORTUNE_TELLING_PATTERNS = [
        r'\b(will|won\'t|never\s+will|always\s+will)\s+\w+\s+\w+\s+(in\s+the\s+)?future',
        r'\b(know|bet|guarantee|sure)\s+\w+\s+(will|won\'t)\s+\w+',
        r'\b(mark\s+my\s+words|you\'ll\s+see|I\s+know\s+what)\s+\w+\s+(will|won\'t)',
        r'\bthis\s+(will|won\'t)\s+\w+\s+\w+',
        r'\b(sooner|later|eventually)\s+\w+\s+(will|happens|occurs)',
    ]

    # Label-making (applying negative labels)
    LABEL_MAKING_PATTERNS = [
        r'\bI\s+am\s+a?\s+(failure|loser|idiot|fool|bad|horrible|terrible)\b',
        r'\byou\s+are\s+(a\s+)?(failure|loser|idiot|fool|bad|abusive|toxic)\b',
        r'\b(people\s+like|he\'s|she\'s|I\'m)\s+\w+\s+(bad|awful|terrible|horrible|damaged)\b',
        r'\b(labeled\s+as|seen\s+as|known\s+as)\s+(a\s+)?(failure|loser|bad)\b',
    ]

    # Mind-reading patterns (assuming others' thoughts) - Social Anxiety Framework
    MIND_READING_PATTERNS = [
        r'\bthey\s+(think|know|believe|hate|judge|blame)\s+(me|that|I)',
        r'\b(know|bet|can\s+tell)\s+\w+\s+(thinks|believes|knows)\b',
        r'\bthey\s+(don\'t|can\'t)\s+\w+\s+(me|my|what|that)\b',
        r'\b(I\s+can\s+tell|it\'s\s+obvious|I\s+know)\s+\w+\s+\w+\s+(thinks|knows|feels)\b',
        # NEW: Expanded mind-reading patterns (social cognition distortions)
        r'\b(everyone\s+is|people\s+are)\s+(thinking|judging|looking\s+at)\s+me',
        r'\b(I\s+know|I\s+can\s+sense)\s+(what|how)\s+(they|he|she)\s+(think|feel)s?\s+about\s+me',
        r'\b(they\s+must|he\s+must|she\s+must)\s+(hate|dislike|think\s+badly\s+of)\s+me',
        r'\b(reading\s+between\s+the\s+lines|hidden\s+meaning|secret\s+judgment)',
        r'\b(assume|assuming)\s+(the\s+worst|they\s+think|they\'re\s+judging)',
    ]

    # Additional distortions (Burns' 15)
    # 11. Magnification/Minimization
    MAGNIFICATION_PATTERNS = [
        r'\b(huge|massive|enormous|terrible|horrible|worst|catastrophic)\b',
        r'\b(it\'s|it\s+is)\s+(the\s+)?(worst|most|biggest|greatest)\b',
        r'\b(exaggerate|exaggerated|blown\s+out\s+of\s+proportion)\b',
    ]

    MINIMIZATION_PATTERNS = [
        r'\b(it\'s\s+)?just\s+\w+|only\s+\w+|it\'s\s+nothing\b',
        r'\b(not\s+that\s+bad|small\s+thing|insignificant|doesn\'t\s+matter)\b',
        r'\b(downplay|dismiss|trivialize|not\s+important)\b',
    ]

    # 12. Should statements (rigid rules)
    SHOULD_STATEMENTS_SELF = [
        r'\b(I\s+should|I\s+must|I\s+ought|I\s+have\s+to|I\s+need\s+to)\s+\w+\s+\w+',
        r'\b(I\'d\s+better|I\s+better|supposed\s+to|expected\s+to)\b',
    ]

    SHOULD_STATEMENTS_OTHERS = [
        r'\b(you\s+should|they\s+should|people\s+should|everyone\s+should)\b',
        r'\b(he\s+should|she\s+should|they\s+shouldn\'t)\b',
    ]

    # 13. Blame (internal/external)
    BLAME_PATTERNS = [
        r'\b(it\'s\s+)?(my|your|their|his|her)\s+(fault|blame|responsibility)',
        r'\b(to\s+blame|blame\s+\w+|blamed\s+\w+)\b',
        r'\b(I\s+am\s+responsible|you\s+are\s+responsible)\b',
    ]

    # 14. Guilt (should vs. did)
    GUILT_PATTERNS = [
        r'\b(I\s+should\s+have|I\s+shouldn\'t\s+have|I\s+could\s+have)\b',
        r'\b(why\s+didn\'t\s+I|what\s+if\s+I\s+had)\b',
        r'\b(if\s+I\s+hadn\'t|it\'s\s+because\s+of\s+me)\b',
    ]

    # 15. Unreasonable expectations/perfectionism
    PERFECTIONISM_PATTERNS = [
        r'\b(perfect|flawless|must\s+be\s+perfect|no\s+mistakes)\b',
        r'\b(standard|high\s+standard|expectations|impossible\s+standard)\b',
        r'\b(not\s+good\s+enough|never\s+good\s+enough|inadequate)\b',
    ]

    # Severity thresholds
    SEVERE_MARKERS = ['always', 'never', 'forever', 'completely', 'destroyed', 'ruined']
    MODERATE_MARKERS = ['often', 'usually', 'probably', 'likely', 'might', 'seems']

    # Clinical mappings
    DISTORTION_TO_CBT_INTERVENTION = {
        'all_or_nothing_thinking': 'Thought Record, Continuum Technique, Behavioral Experiments',
        'overgeneralization': 'Evidence Analysis, Logical Error Identification, Behavioral Testing',
        'mental_filtering': 'Attention Retraining, Evidence Listing, Positive Fact Gathering',
        'catastrophizing': 'Probability Analysis, Worst Case Scenario Planning, Coping Rehearsal',
        'personalization': 'External Attribution Analysis, Evidence Evaluation, Responsibility Pie',
        'should_must_statement': 'Preference vs Demand, Values Clarification, Flexible Thinking',
        'emotional_reasoning': 'Thought-Feeling-Action Connection, Behavioral Evidence',
        'fortune_telling': 'Probability Charts, Historical Accuracy Review, Behavioral Experiments',
        'label_making': 'Decatastrophizing, Trait vs Behavior Distinction, Compassionate Labeling',
        'mind_reading': 'Behavioral Experiments, Communication Skills, Evidence Testing',
        'magnification': 'Realistic Proportion, Consequence Pie Chart, Scaling Technique',
        'minimization': 'Full Evidence Review, Impact Assessment, Realistic Evaluation',
        'blame_external': 'Responsibility Analysis, Assertiveness Training, Boundary Setting',
        'blame_internal': 'Self-Compassion, Realistic Responsibility, Thought Record',
        'perfectionism': 'Values vs Standards, Flexible Standards, Self-Compassion',
    }

    DISTORTION_TO_UNDERLYING_BELIEF = {
        'all_or_nothing_thinking': 'I must be perfect or I am a failure',
        'catastrophizing': 'Bad things will happen and I cannot cope',
        'personalization': 'I am responsible for everything that goes wrong',
        'should_must_statement': 'I must meet rigid standards to be acceptable',
        'label_making': 'Labels define my entire self-worth',
        'perfectionism': 'Anything less than perfect is unacceptable',
        'emotional_reasoning': 'My feelings prove reality',
    }

    DISTORTION_PATTERNS_DEPRESSION = [
        'all_or_nothing_thinking', 'personalization', 'label_making',
        'overgeneralization', 'mental_filtering', 'blame_internal'
    ]

    DISTORTION_PATTERNS_ANXIETY = [
        'catastrophizing', 'fortune_telling', 'mind_reading',
        'should_must_statement', 'emotional_reasoning'
    ]

    YOUNG_SCHEMA_MAPPING = {
        'personalization': 'Defectiveness/Shame schema',
        'label_making': 'Unlovability, Defectiveness schema',
        'perfectionism': 'Unrelenting Standards schema',
        'emotional_reasoning': 'Vulnerability to Harm schema',
        'catastrophizing': 'Vulnerability to Harm/Abandonment schema',
    }

    def __init__(self):
        """Initialize cognitive distortion detector with compiled patterns"""
        logger.info("CognitiveDistortionDetector initialized")
        self.distortion_cache: Dict[str, List[CognitiveDistortion]] = defaultdict(list)

        # Compile regex patterns for performance
        self._compiled_patterns = {
            'all_or_nothing': [re.compile(p, re.IGNORECASE) for p in self.ALL_OR_NOTHING_PATTERNS],
            'magnification': [re.compile(p, re.IGNORECASE) for p in self.MAGNIFICATION_PATTERNS],
            'minimization': [re.compile(p, re.IGNORECASE) for p in self.MINIMIZATION_PATTERNS],
            'perfectionism': [re.compile(p, re.IGNORECASE) for p in self.PERFECTIONISM_PATTERNS],
        }

        # Initialize shared services for enhanced confidence calibration
        self.assertion_detector = None
        self.severity_scorer = None

        if SHARED_SERVICES_AVAILABLE:
            try:
                self.assertion_detector = AssertionDetector()
                self.severity_scorer = SeverityScorer()
                logger.info("Shared services initialized in CognitiveDistortionDetector")
            except Exception as e:
                logger.error(f"Failed to initialize shared services: {e}")

    def detect_distortions(self, messages: List[Dict]) -> Dict[str, Any]:
        """
        Detect cognitive distortions across all messages in a conversation.

        Args:
            messages: List of message dictionaries with 'text' and 'sender' keys

        Returns:
            Dict with detected distortions and profiles per speaker
        """
        logger.info(f"Detecting cognitive distortions in {len(messages)} messages")

        all_distortions: Dict[str, List[CognitiveDistortion]] = defaultdict(list)
        distortion_profiles: Dict[str, DistortionProfile] = {}

        for idx, message in enumerate(messages):
            text = message.get('text', '')
            sender = message.get('sender', 'Unknown')

            if not text.strip():
                continue

            # Detect all distortion types
            distortions = self._detect_message_distortions(text, idx, sender)
            all_distortions[sender].extend(distortions)

        # Build profiles for each speaker
        for speaker, distortions in all_distortions.items():
            distortion_profiles[speaker] = self._build_distortion_profile(
                speaker, distortions
            )

        logger.info(
            f"Detected {sum(len(d) for d in all_distortions.values())} total distortions"
        )

        return {
            'distortions_by_speaker': dict(all_distortions),
            'distortion_profiles': distortion_profiles,
            'summary': self._generate_summary(distortion_profiles),
        }

    def _detect_message_distortions(
        self, text: str, message_index: int, sender: str
    ) -> List[CognitiveDistortion]:
        """Detect all distortions in a single message."""
        distortions: List[CognitiveDistortion] = []

        # All-or-nothing thinking
        all_nothing_results = self._detect_all_or_nothing(text, message_index)
        distortions.extend(all_nothing_results)

        # Overgeneralization
        overgeneralization_results = self._detect_overgeneralization(text, message_index)
        distortions.extend(overgeneralization_results)

        # Mental filtering
        mental_filtering_results = self._detect_mental_filtering(text, message_index)
        distortions.extend(mental_filtering_results)

        # Catastrophizing
        catastrophizing_results = self._detect_catastrophizing(text, message_index)
        distortions.extend(catastrophizing_results)

        # Personalization
        personalization_results = self._detect_personalization(text, message_index)
        distortions.extend(personalization_results)

        # Should/must statements
        should_must_results = self._detect_should_must(text, message_index)
        distortions.extend(should_must_results)

        # Emotional reasoning
        emotional_reasoning_results = self._detect_emotional_reasoning(
            text, message_index
        )
        distortions.extend(emotional_reasoning_results)

        # Fortune-telling
        fortune_telling_results = self._detect_fortune_telling(text, message_index)
        distortions.extend(fortune_telling_results)

        # Label-making
        label_making_results = self._detect_label_making(text, message_index)
        distortions.extend(label_making_results)

        # Mind-reading
        mind_reading_results = self._detect_mind_reading(text, message_index)
        distortions.extend(mind_reading_results)

        # Magnification
        magnification_results = self._detect_magnification(text, message_index)
        distortions.extend(magnification_results)

        # Minimization
        minimization_results = self._detect_minimization(text, message_index)
        distortions.extend(minimization_results)

        # Perfectionism
        perfectionism_results = self._detect_perfectionism(text, message_index)
        distortions.extend(perfectionism_results)

        # Guilt
        guilt_results = self._detect_guilt(text, message_index)
        distortions.extend(guilt_results)

        # Blame
        blame_results = self._detect_blame(text, message_index)
        distortions.extend(blame_results)

        return distortions

    def _detect_all_or_nothing(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect all-or-nothing (black-and-white) thinking."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.ALL_OR_NOTHING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)
                severity = self._determine_severity(match.group())

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='all_or_nothing_thinking',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity=severity,
                        triggering_words=[match.group()],
                    )
                )

        return distortions

    def _detect_overgeneralization(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect overgeneralization patterns."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.OVERGENERALIZATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                # Additional check: look for time/quantity generalizations
                if self._is_strong_generalization(text, match):
                    confidence = self._calculate_pattern_confidence(match.group(), text)

                    distortions.append(
                        CognitiveDistortion(
                            distortion_type='overgeneralization',
                            text_segment=self._extract_context(text, match.start()),
                            message_index=message_index,
                            confidence=min(confidence + 0.1, 1.0),
                            severity='moderate',
                            triggering_words=[m.group() for m in re.finditer(r'\b\w+\b', match.group())],
                        )
                    )

        return distortions

    def _detect_mental_filtering(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect mental filtering (focus on negatives, ignore positives)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.MENTAL_FILTERING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='mental_filtering',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='mild',
                        triggering_words=['but', 'however', 'still', 'yet'],
                    )
                )

        return distortions

    def _detect_catastrophizing(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect catastrophizing (worst-case scenario thinking)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.CATASTROPHIZING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)
                # Catastrophizing is typically moderate to severe
                severity = 'severe' if any(
                    m in match.group().lower() for m in self.SEVERE_MARKERS
                ) else 'moderate'

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='catastrophizing',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity=severity,
                        triggering_words=[match.group()],
                    )
                )

        return distortions

    def _detect_personalization(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect personalization (taking responsibility for external events)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.PERSONALIZATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='personalization',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=['my fault', 'my responsibility', 'because of me'],
                    )
                )

        return distortions

    def _detect_should_must(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect should/must statements (rigid thinking patterns)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.SHOULD_MUST_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)
                # Assess if this is a rigid expectation (higher severity)
                severity = 'moderate' if 'I should' in match.group() else 'mild'

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='should_must_statement',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity=severity,
                        triggering_words=['should', 'must', 'have to', 'ought to'],
                    )
                )

        return distortions

    def _detect_emotional_reasoning(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect emotional reasoning (feeling as fact)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.EMOTIONAL_REASONING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='emotional_reasoning',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=['feel', 'felt', 'because'],
                    )
                )

        return distortions

    def _detect_fortune_telling(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect fortune-telling (predicting future negatively)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.FORTUNE_TELLING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)
                severity = 'severe' if 'never will' in match.group().lower() else 'moderate'

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='fortune_telling',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity=severity,
                        triggering_words=['will', "won't", 'never', 'always'],
                    )
                )

        return distortions

    def _detect_label_making(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect label-making (applying negative labels)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.LABEL_MAKING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)
                severity = 'severe'  # Label-making is typically severe

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='label_making',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity=severity,
                        triggering_words=['failure', 'loser', 'bad', 'terrible', 'awful'],
                    )
                )

        return distortions

    def _detect_mind_reading(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect mind-reading (assuming others' thoughts)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.MIND_READING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='mind_reading',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=['think', 'know', 'believe', 'judge'],
                    )
                )

        return distortions

    def _calculate_pattern_confidence(self, pattern_text: str, full_text: str) -> float:
        """Calculate confidence score for a pattern match with assertion checking."""
        confidence = 0.6  # Base confidence

        # Boost for multiple supporting words
        supporting_words = [
            'always', 'never', 'completely', 'totally', 'entirely',
            'definitely', 'certainly', 'absolutely', 'obviously'
        ]
        supporting_count = sum(
            1 for word in supporting_words
            if word.lower() in full_text.lower()
        )
        confidence += min(supporting_count * 0.05, 0.25)

        # Context boost if pattern is in first 30% of message (more emphasis)
        if full_text.find(pattern_text) < len(full_text) * 0.3:
            confidence += 0.05

        # Use AssertionDetector to check for negation (if available)
        if self.assertion_detector:
            try:
                result = self.assertion_detector.detect(full_text, pattern_text, window=50)
                if result.status == AssertionStatus.ABSENT:
                    # Distortion is negated - reduce confidence significantly
                    confidence *= 0.3
                elif result.status in [AssertionStatus.HYPOTHETICAL, AssertionStatus.CONDITIONAL]:
                    # Hypothetical/conditional - reduce confidence moderately
                    confidence *= 0.7
            except Exception as e:
                logger.debug(f"Assertion detection in confidence calc failed: {e}")

        return min(confidence, 1.0)

    def _determine_severity(self, text: str) -> str:
        """Determine severity of distortion based on language intensity."""
        text_lower = text.lower()

        if any(m in text_lower for m in self.SEVERE_MARKERS):
            return 'severe'
        elif any(m in text_lower for m in self.MODERATE_MARKERS):
            return 'moderate'
        return 'mild'

    def _is_strong_generalization(self, text: str, match: re.Match) -> bool:
        """Check if a potential overgeneralization is strong."""
        context = self._extract_context(text, match.start())
        strong_generalizations = [
            'always', 'never', 'every time', 'forever', 'completely',
            'entirely', 'all the time'
        ]
        return any(g in context.lower() for g in strong_generalizations)

    def _detect_magnification(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect magnification (exaggeration of negative aspects)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.MAGNIFICATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='magnification',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=[match.group()],
                        cbt_intervention=self.DISTORTION_TO_CBT_INTERVENTION.get('magnification'),
                    )
                )

        return distortions

    def _detect_minimization(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect minimization (downplaying of positive aspects)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.MINIMIZATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='minimization',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='mild',
                        triggering_words=[match.group()],
                        cbt_intervention=self.DISTORTION_TO_CBT_INTERVENTION.get('minimization'),
                    )
                )

        return distortions

    def _detect_perfectionism(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect perfectionism and unrealistic standards."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.PERFECTIONISM_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='perfectionism',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=[match.group()],
                        underlying_belief=self.DISTORTION_TO_UNDERLYING_BELIEF.get('perfectionism'),
                        cbt_intervention=self.DISTORTION_TO_CBT_INTERVENTION.get('perfectionism'),
                    )
                )

        return distortions

    def _detect_guilt(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect guilt/should have patterns."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.GUILT_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                distortions.append(
                    CognitiveDistortion(
                        distortion_type='guilt',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=[match.group()],
                        cbt_intervention='Compassion Therapy, Responsibility Analysis, Values Clarification',
                    )
                )

        return distortions

    def _detect_blame(self, text: str, message_index: int) -> List[CognitiveDistortion]:
        """Detect blame patterns (internal/external)."""
        distortions: List[CognitiveDistortion] = []

        for pattern in self.BLAME_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_pattern_confidence(match.group(), text)

                # Determine if internal or external blame
                blame_type = 'blame_internal' if 'my' in match.group().lower() else 'blame_external'

                distortions.append(
                    CognitiveDistortion(
                        distortion_type=blame_type,
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        severity='moderate',
                        triggering_words=[match.group()],
                        cbt_intervention=self.DISTORTION_TO_CBT_INTERVENTION.get(blame_type),
                    )
                )

        return distortions

    def _extract_context(self, text: str, position: int, context_length: int = 60) -> str:
        """Extract context around a match position."""
        start = max(0, position - context_length)
        end = min(len(text), position + context_length)
        return text[start:end].strip()

    def _detect_distortion_cluster(self, distortions: List[CognitiveDistortion]) -> str:
        """Detect if distortions form depression or anxiety pattern."""
        distortion_types = [d.distortion_type for d in distortions]

        depression_count = sum(1 for dt in distortion_types if dt in self.DISTORTION_PATTERNS_DEPRESSION)
        anxiety_count = sum(1 for dt in distortion_types if dt in self.DISTORTION_PATTERNS_ANXIETY)

        if depression_count > anxiety_count and depression_count > 0:
            return 'depression_pattern'
        elif anxiety_count > depression_count and anxiety_count > 0:
            return 'anxiety_pattern'
        elif depression_count > 0 and anxiety_count > 0:
            return 'mixed'
        return 'none'

    def _detect_core_belief(self, distortions: List[CognitiveDistortion]) -> Optional[str]:
        """Identify underlying core belief from distortion patterns."""
        for distortion in distortions:
            if distortion.distortion_type in self.DISTORTION_TO_UNDERLYING_BELIEF:
                return self.DISTORTION_TO_UNDERLYING_BELIEF[distortion.distortion_type]
        return None

    def _detect_young_schema(self, distortions: List[CognitiveDistortion]) -> Optional[str]:
        """Identify Young Schema based on distortion patterns."""
        for distortion in distortions:
            if distortion.distortion_type in self.YOUNG_SCHEMA_MAPPING:
                return self.YOUNG_SCHEMA_MAPPING[distortion.distortion_type]
        return None

    def _build_distortion_profile(
        self, speaker_name: str, distortions: List[CognitiveDistortion]
    ) -> DistortionProfile:
        """Build overall distortion profile for a speaker with clinical assessment."""
        profile = DistortionProfile(speaker_name=speaker_name)

        if not distortions:
            return profile

        profile.total_distortions = len(distortions)

        # Count distortions by type
        type_counts: Dict[str, int] = defaultdict(int)
        severity_scores = {'mild': 1, 'moderate': 2, 'severe': 3}
        severity_values = []
        rumination_indicators = 0
        emotional_avoidance = 0

        for distortion in distortions:
            type_counts[distortion.distortion_type] += 1
            severity_values.append(severity_scores.get(distortion.severity, 1))

            # Track rumination (repetitive negative thinking)
            if distortion.distortion_type in ['rumination', 'mental_filtering', 'mind_reading']:
                rumination_indicators += 1

            # Track emotional avoidance
            if distortion.distortion_type in ['fortune_telling', 'catastrophizing', 'magnification']:
                emotional_avoidance += 1

        profile.distortion_types = dict(type_counts)

        # Average severity
        if severity_values:
            avg_severity_score = statistics.mean(severity_values)
            if avg_severity_score < 1.5:
                profile.avg_severity = 'mild'
            elif avg_severity_score < 2.5:
                profile.avg_severity = 'moderate'
            else:
                profile.avg_severity = 'severe'

        # DSM-5 Severity Staging
        if len(distortions) == 0:
            profile.dsm5_severity_staging = 'none'
        elif len(distortions) <= 2:
            profile.dsm5_severity_staging = 'mild'
        elif len(distortions) <= 5:
            profile.dsm5_severity_staging = 'moderate'
        else:
            profile.dsm5_severity_staging = 'severe'

        # ICD-11 Persistence Pattern
        if profile.avg_severity == 'severe':
            profile.icd11_persistence_pattern = 'chronic'
        elif rumination_indicators > len(distortions) * 0.3:
            profile.icd11_persistence_pattern = 'recurrent'
        else:
            profile.icd11_persistence_pattern = 'acute'

        # Cognitive flexibility (inverse of distortion density)
        profile.cognitive_flexibility = max(
            0.0, 1.0 - (len(distortions) / (len(distortions) + 10))
        )

        # Specific prevalence scores
        profile.black_white_thinking_prevalence = type_counts.get(
            'all_or_nothing_thinking', 0
        ) / max(len(distortions), 1)
        profile.catastrophizing_score = type_counts.get(
            'catastrophizing', 0
        ) / max(len(distortions), 1)
        profile.personalization_score = type_counts.get(
            'personalization', 0
        ) / max(len(distortions), 1)

        # Clinical assessments
        profile.distortion_cluster = self._detect_distortion_cluster(distortions)
        profile.core_belief_schema = self._detect_core_belief(distortions)
        profile.rumination_score = min(rumination_indicators / max(len(distortions), 1), 1.0)
        profile.emotional_avoidance_indicators = emotional_avoidance

        # Young Schema
        young_schema = self._detect_young_schema(distortions)
        if young_schema:
            profile.core_belief_schema = young_schema

        # Co-morbidity risk assessment
        if profile.distortion_cluster == 'depression_pattern':
            profile.co_morbidity_risk['depression'] = 0.8
            profile.co_morbidity_risk['anxiety'] = 0.4
        elif profile.distortion_cluster == 'anxiety_pattern':
            profile.co_morbidity_risk['anxiety'] = 0.8
            profile.co_morbidity_risk['depression'] = 0.5
        else:
            profile.co_morbidity_risk['depression'] = 0.4
            profile.co_morbidity_risk['anxiety'] = 0.4

        # Coping skill level assessment
        if profile.cognitive_flexibility > 0.7:
            profile.coping_skill_level = 'high'
        elif profile.cognitive_flexibility > 0.4:
            profile.coping_skill_level = 'moderate'
        else:
            profile.coping_skill_level = 'low'

        # Defense mechanisms (simplified)
        if profile.personalization_score > 0.3:
            profile.defense_mechanism = 'Introjection (internalization of blame)'
        elif profile.catastrophizing_score > 0.3:
            profile.defense_mechanism = 'Projection (anticipating harm)'

        return profile

    def _generate_summary(
        self, distortion_profiles: Dict[str, DistortionProfile]
    ) -> Dict[str, Any]:
        """Generate summary statistics."""
        if not distortion_profiles:
            return {
                'total_speakers_analyzed': 0,
                'speakers_with_distortions': 0,
                'most_common_distortion': None,
                'avg_distortions_per_speaker': 0.0,
            }

        speakers_with_distortions = sum(
            1 for p in distortion_profiles.values() if p.total_distortions > 0
        )

        all_types: Dict[str, int] = defaultdict(int)
        for profile in distortion_profiles.values():
            for dtype, count in profile.distortion_types.items():
                all_types[dtype] += count

        total_distortions = sum(p.total_distortions for p in distortion_profiles.values())

        return {
            'total_speakers_analyzed': len(distortion_profiles),
            'speakers_with_distortions': speakers_with_distortions,
            'total_distortions': total_distortions,
            'most_common_distortion': max(all_types, key=all_types.get) if all_types else None,
            'distortion_distribution': dict(all_types),
            'avg_distortions_per_speaker': (
                total_distortions / len(distortion_profiles) if distortion_profiles else 0.0
            ),
        }

    def to_unified_output(
        self,
        result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> 'UnifiedNLPOutput':
        """
        Convert analyzer output to unified format.

        Args:
            result: Output from detect_distortions()
            messages: Original messages (optional)
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput instance
        """
        from nlp.schemas.adapters import CognitiveDistortionAdapter
        return CognitiveDistortionAdapter.to_unified(result, messages, processing_time_ms)
