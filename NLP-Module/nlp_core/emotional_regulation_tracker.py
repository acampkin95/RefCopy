#!/usr/bin/env python3
"""
Emotional Regulation Tracker Module
Analyzes emotional regulation capacity, volatility, and coping patterns using DBT skills.
Detects emotional granularity, alexithymia indicators, emotion suppression vs expression,
emotional contagion, affect tolerance, emotional numbing, window of tolerance.
Based on Gross & John emotion regulation, DBT (Linehan), emotion theory, and neurobiology.

References:
- Gross, J. J., & John, O. P. (2003). Individual differences in emotion regulation
- Linehan, M. M. (1993). Cognitive-behavioral treatment of borderline personality disorder
- Siegel, D. J. (2012). The Developing Mind. Window of Tolerance concept
- Levine, P. A. (2015). Trauma and Memory. Somatic Experiencing
- Ekman, P. (1992). An argument for basic emotions
"""

import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import statistics

logger = logging.getLogger(__name__)


@dataclass
class EmotionalEvent:
    """Represents an emotional event or shift"""
    event_type: str  # escalation, de_escalation, volatility, recovery, regulation_attempt
    emotion_level: float  # 0-1, where 1 is most intense
    emotional_tone: str  # positive, negative, neutral, mixed
    text_segment: str
    message_index: int
    regulation_strategy: Optional[str] = None
    effectiveness: Optional[str] = None  # effective, ineffective, unknown


@dataclass
class RegulationProfile:
    """Overall emotional regulation profile for a speaker"""
    speaker_name: str
    overall_volatility: float = 0.0  # 0-1, higher = more volatile
    mood_swing_frequency: int = 0
    emotional_baseline: float = 0.0  # 0-1 emotional intensity baseline
    peak_emotion_level: float = 0.0  # 0-1 maximum intensity
    trough_emotion_level: float = 0.0  # 0-1 minimum intensity
    recovery_capability: float = 0.5  # 0-1, ability to calm down
    self_soothing_competence: float = 0.0  # Evidence of self-soothing
    escalation_risk: float = 0.0  # 0-1 risk of further escalation
    flooding_indicators: int = 0
    total_regulation_attempts: int = 0
    successful_regulation_attempts: int = 0
    regulation_success_rate: float = 0.0
    coping_strategies: Dict[str, int] = field(default_factory=dict)
    emotional_flexibility: float = 0.5  # 0-1, ability to shift emotions

    # Advanced emotion regulation dimensions
    emotional_granularity: int = 0  # Number of distinct emotions identified
    emotion_vocabulary_richness: float = 0.0  # 0-1, sophistication of emotion words
    alexithymia_indicators: int = 0  # Difficulty identifying/expressing emotions
    alexithymia_score: float = 0.0  # 0-1, estimated alexithymia level
    emotion_suppression_score: float = 0.0  # 0-1, tendency to suppress emotions
    emotion_expression_score: float = 0.0  # 0-1, tendency to express emotions
    emotional_numbing_indicators: int = 0  # Trauma-related affect dampening
    affect_tolerance: float = 0.5  # 0-1, ability to tolerate strong emotions
    window_of_tolerance_width: float = 0.5  # 0-1, nervous system stability

    # DBT Skills utilization
    dbt_mindfulness_indicators: int = 0  # Awareness without judgment
    dbt_distress_tolerance_markers: int = 0  # Coping with crisis
    dbt_emotion_regulation_skills: int = 0  # Active regulation attempts
    dbt_interpersonal_effectiveness: int = 0  # Relationship-based skills
    dbt_skills_utilization: float = 0.0  # Overall DBT skill use

    # Emotional contagion and empathy
    emotional_contagion_score: float = 0.0  # 0-1, susceptibility to others' emotions
    empathy_indicators: int = 0  # Evidence of empathic responding
    emotional_responsiveness: float = 0.5  # 0-1, reciprocal emotional engagement

    # Hyper/hypo-arousal states
    hyperarousal_indicators: int = 0  # Over-activation indicators
    hypoarousal_indicators: int = 0  # Under-activation/numbing indicators
    arousal_dysregulation: str = "balanced"  # balanced, hyper, hypo, dysregulated


class EmotionalRegulationTracker:
    """
    Tracks emotional regulation patterns and capacity using evidence-based indicators.
    Based on Gross & John's process model of emotion regulation.
    """

    # Emotional volatility indicators
    VOLATILITY_PATTERNS = [
        r'\b(suddenly|abruptly|out\s+of\s+nowhere)\s+\w+\s+(angry|upset|sad|happy)',
        r'\b(mood\s+swings?|emotional\s+roller\s+coaster|ups\s+and\s+downs)\b',
        r'\b(one\s+minute|one\s+second)\s+\w+\s+(happy|sad|angry)',
        r'\b(changed|shifted)\s+\w+(quickly|drastically|suddenly)\b',
    ]

    # Self-soothing language patterns
    SELF_SOOTHING_PATTERNS = [
        r'\b(calm\s+down|take\s+a\s+breath|breathe|relax|collect\s+myself)\b',
        r'\b(deep\s+breath|breathing\s+exercise|meditation|yoga)\b',
        r'\b(walk|exercise|go\s+for\s+a|physical\s+activity)\b',
        r'\b(talk\s+to|share\s+with|confide\s+in)\s+\w+',
        r'\b(time\s+out|step\s+back|pause|take\s+time)\b',
        r'\b(help\s+myself|distract|focus\s+on|think\s+about)\b',
        r'\b(self\s+care|treat\s+myself|rest|sleep|eat)\b',
    ]

    # Escalation patterns (emotional intensity increasing)
    ESCALATION_PATTERNS = [
        r'\b(more\s+and\s+more|increasingly|getting\s+worse)\s+\w+\s+(angry|upset|frustrated)',
        r'\b(can\'t\s+take\s+it|can\'t\s+handle|can\'t\s+stand)\s+\w+',
        r'\b(furious|enraged|infuriated|livid|devastated|shattered)\b',
        r'\b(worse|worse\s+than)\s+\w+(ever|before|before)\b',
        r'\b(building\s+up|building\s+pressure|pressure\s+building)\b',
        r'\b(breaking\s+point|snapping|exploding|going\s+crazy)\b',
    ]

    # De-escalation attempts
    DE_ESCALATION_PATTERNS = [
        r'\b(I\'m\s+trying|I\'m\s+attempting)\s+to\s+(stay\s+calm|not\s+get|not\s+be)',
        r'\b(trying\s+to|trying|attempt)\s+(understand|see|listen|hear)',
        r'\b(slow\s+down|take\s+time|pause|wait|think)\b',
        r'\b(let\s+me|let\'s)\s+(think|talk|discuss|calm\s+down)',
        r'\b(I\s+get\s+it|I\s+understand|I\s+hear\s+you)\b',
        r'\b(sorry|apology|wrong|my\s+fault|I\s+was\s+wrong)\b',
        r'\b(let\'s\s+move\s+on|let\'s\s+forget|let\'s\s+try\s+again)\b',
    ]

    # Emotional flooding (overwhelm) indicators
    FLOODING_PATTERNS = [
        r'\b(overwhelm|overwhelmed|drowning|suffocating|lost)\b',
        r'\b(can\'t\s+think|can\'t\s+focus|can\'t\s+breathe|can\'t\s+cope)\b',
        r'\b(shutting\s+down|shutting\s+off|numb|empty|blank)\b',
        r'\b(too\s+much|too\s+many|too\s+hard|too\s+painful)\b',
        r'\b(breaking\s+down|breaking\s+apart|falling\s+apart|losing\s+it)\b',
        r'\b(all\s+at\s+once|everything\s+at\s+once|hit\s+me\s+all\s+at\s+once)\b',
    ]

    # Recovery patterns
    RECOVERY_PATTERNS = [
        r'\b(feel\s+better|feeling\s+better|better\s+now|improved|improving)\b',
        r'\b(moved\s+past|got\s+over|let\s+it\s+go|accepted|moved\s+forward)\b',
        r'\b(calm\s+now|calm\s+again|peaceful|content|at\s+peace)\b',
        r'\b(time\s+helped|helped\s+me|support\s+helped)\b',
        r'\b(perspective|see\s+things\s+differently|understand\s+now)\b',
    ]

    # Cognitive reappraisal (healthy coping)
    COGNITIVE_REAPPRAISAL_PATTERNS = [
        r'\b(maybe|perhaps|could\s+be|might\s+be)\s+\w+',
        r'\b(another\s+way\s+to\s+look\s+at|perspective|view)\b',
        r'\b(understand\s+why|see\s+their\s+point|understand\s+them)\b',
        r'\b(it\'s\s+not\s+that|it\'s\s+not\s+all)\b',
        r'\b(silver\s+lining|bright\s+side|positive\s+side)\b',
    ]

    # Rumination (unhealthy coping)
    RUMINATION_PATTERNS = [
        r'\b(can\'t\s+stop\s+thinking|can\'t\s+get|keep\s+thinking)\s+\w+',
        r'\b(replaying|replay|keep\s+replaying|going\s+over)\b',
        r'\b(stuck\s+on|fixated\s+on|obsessing)\b',
        r'\b(why\s+me|why\s+did|why\s+can\'t|what\s+if)\b',
        r'\b(always\s+thinking\s+about|can\'t\s+stop\s+thinking)\b',
    ]

    # Avoidance (unhealthy coping)
    AVOIDANCE_PATTERNS = [
        r'\b(don\'t\s+want\s+to|avoid|avoid\s+talking|don\'t\s+want\s+to\s+deal)\b',
        r'\b(not\s+dealing\s+with|pretend|ignore|block\s+out)\b',
        r'\b(don\'t\s+bring\s+it\s+up|let\'s\s+not\s+discuss|change\s+subject)\b',
    ]

    # Emotional granularity patterns (specific emotion names)
    EMOTION_SPECIFICITY_PATTERNS = [
        r'\b(angry|frustrated|irritated|annoyed|livid|furious|enraged)\b',
        r'\b(sad|depressed|melancholy|sorrowful|despondent|devastated)\b',
        r'\b(anxious|worried|nervous|fearful|terrified|panicked)\b',
        r'\b(happy|joyful|excited|thrilled|delighted|content)\b',
        r'\b(ashamed|embarrassed|guilty|humiliated|mortified)\b',
        r'\b(confused|uncertain|bewildered|lost|disoriented)\b',
    ]

    # Alexithymia patterns (difficulty identifying emotions)
    ALEXITHYMIA_PATTERNS = [
        r'\b(can\'t\s+identify|don\'t\s+know\s+what|can\'t\s+name|not\s+sure\s+what)\s+\w+(feel|emotion)',
        r'\b(numb|empty|hollow|blank|nothing)\b',
        r'\b(don\'t\s+feel|can\'t\s+feel|stopped\s+feeling|not\s+feeling)\b',
        r'\b(disconnected\s+from|separated\s+from)\s+(body|emotions|feelings)',
    ]

    # DBT Mindfulness patterns
    DBT_MINDFULNESS_PATTERNS = [
        r'\b(aware|notice|observe|notice\s+without|mindfulness|present)\b',
        r'\b(without\s+judgment|acceptance|let\s+it\s+go|non-judgmental)\b',
        r'\b(observe\s+thoughts|watching\s+emotions|seeing\s+clearly)\b',
    ]

    # DBT Distress Tolerance patterns
    DBT_DISTRESS_TOLERANCE_PATTERNS = [
        r'\b(survive|endure|getting\s+through|persist|cope\s+with)\b',
        r'\b(self\s+soothe|TIPP|distraction|opposite\s+action)\b',
        r'\b(this\s+will\s+pass|temporary|won\'t\s+last)\b',
    ]

    # DBT Emotion Regulation patterns - Linehan Framework (1993)
    DBT_EMOTION_REGULATION_PATTERNS = [
        r'\b(check\s+the\s+facts|change\s+my\s+thoughts|opposite\s+action)\b',
        r'\b(validate|self\s+compassion|treat\s+myself\s+kindly)\b',
        r'\b(reduce\s+vulnerability|ABC|please|build\s+mastery)\b',
        # NEW: Expanded DBT Emotion Regulation skills
        r'\b(accumulate\s+positive|build\s+positive\s+experiences|pleasant\s+activities)',
        r'\b(cope\s+ahead|plan\s+for|prepare\s+for)\s+(difficult|emotional|stressful)',
        r'\b(problem\s+solving|solve\s+the\s+problem|address\s+the\s+situation)',
        r'\b(letting\s+go|let\s+it\s+go|acceptance|radical\s+acceptance)',
        r'\b(wise\s+mind|balanced\s+view|middle\s+path|dialectical)',
    ]

    # NEW: Gross Process Model of Emotion Regulation
    GROSS_SITUATION_SELECTION = [
        r'\b(avoid|avoiding|avoided)\s+(the\s+)?(situation|place|person|trigger)',
        r'\b(choose|chose|choosing)\s+to\s+(not|be\s+around|stay\s+away)',
        r'\b(remove|removed|removing)\s+myself\s+from',
    ]

    GROSS_SITUATION_MODIFICATION = [
        r'\b(change|changed|changing)\s+the\s+(situation|circumstances|environment)',
        r'\b(take\s+control|took\s+control|taking\s+control)\s+of',
        r'\b(modify|modified|modifying)\s+(the\s+)?(situation|environment)',
    ]

    GROSS_ATTENTION_DEPLOYMENT = [
        r'\b(distract|distracted|distracting)\s+(myself|me)',
        r'\b(focus|focused|focusing)\s+on\s+(something\s+else|the\s+positive|other\s+things)',
        r'\b(redirect|redirected|redirecting)\s+(my\s+)?(attention|thoughts|focus)',
        r'\b(ruminate|ruminating|rumination|dwelling)\s+on',  # Maladaptive
    ]

    GROSS_COGNITIVE_CHANGE = [
        r'\b(reframe|reframed|reframing|reappraise|reappraised|reappraising)',
        r'\b(think\s+about\s+it\s+differently|see\s+it\s+differently|new\s+perspective)',
        r'\b(silver\s+lining|bright\s+side|positive\s+aspect)',
        r'\b(catastrophize|catastrophizing)',  # Maladaptive
    ]

    GROSS_RESPONSE_MODULATION = [
        r'\b(suppress|suppressed|suppressing)\s+(my\s+)?(emotions|feelings)',
        r'\b(express|expressed|expressing)\s+(my\s+)?(emotions|feelings)',
        r'\b(bottle|bottled|bottling)\s+(up|it\s+up)',
        r'\b(let\s+it\s+out|express|vent|release)\s+(my\s+)?(emotions|feelings)',
    ]

    # Emotional suppression patterns
    SUPPRESSION_PATTERNS = [
        r'\b(hold\s+it\s+in|keep\s+it|bottle\s+up|suppress|push\s+down|don\'t\s+show)\b',
        r'\b(mask|hide|pretend|fake\s+it|act\s+normal)\b',
        r'\b(not\s+supposed\s+to|shouldn\'t\s+feel|shouldn\'t\s+cry|be\s+strong)\b',
    ]

    # Emotional expression patterns
    EXPRESSION_PATTERNS = [
        r'\b(let\s+it\s+out|cry|express|share|talk\s+about|open\s+up)\b',
        r'\b(saying\s+how\s+I\s+feel|telling\s+you|honest\s+about|vulnerable)\b',
        r'\b(break\s+down|lose\s+it|let\s+loose)\b',
    ]

    # Hyperarousal patterns
    HYPERAROUSAL_PATTERNS = [
        r'\b(on\s+edge|jittery|tense|keyed\s+up|wired|restless)\b',
        r'\b(racing\s+thoughts|can\'t\s+slow\s+down|mind\s+won\'t\s+stop)\b',
        r'\b(racing\s+heart|pounding\s+heart|trembling|sweating)\b',
    ]

    # Hypoarousal/numbing patterns - Window of Tolerance (Siegel)
    HYPOAROUSAL_PATTERNS = [
        r'\b(numb|frozen|shutdown|spacey|foggy|hazy|out\s+of\s+it)\b',
        r'\b(slow\s+motion|sluggish|lethargic|can\'t\s+move)\b',
        r'\b(blank\s+mind|can\'t\s+think|dissociated|absent)\b',
        # NEW: Expanded hypoarousal patterns (dorsal vagal response)
        r'\b(collapsed|collapsing|shut\s+down|shutting\s+down)\s+(emotionally|mentally)',
        r'\b(disconnected|disconnecting)\s+(from\s+)?(my\s+)?(body|emotions|feelings)',
        r'\b(flat|flatness|affective\s+blunting|emotional\s+flatness)',
        r'\b(depersonalized|depersonalization|feeling\s+unreal|detached)',
    ]

    # NEW: Window of Tolerance indicators (Siegel, 2012)
    WITHIN_WINDOW_PATTERNS = [
        r'\b(feeling\s+grounded|staying\s+present|in\s+the\s+moment)',
        r'\b(able\s+to\s+think|clear\s+headed|thinking\s+clearly)',
        r'\b(managing|coping|handling)\s+(the\s+)?(emotions|feelings|stress)',
        r'\b(calm\s+but\s+alert|present\s+and\s+aware|centered)',
    ]

    OUTSIDE_WINDOW_HIGH = [
        r'\b(hyperaroused|over[\-\s]activated|too\s+activated)',
        r'\b(fight\s+or\s+flight|panic|panic\s+mode)',
        r'\b(can\'t\s+calm\s+down|can\'t\s+regulate|out\s+of\s+control)',
        r'\b(exploding|explosive|ready\s+to\s+explode)',
    ]

    OUTSIDE_WINDOW_LOW = [
        r'\b(hypoaroused|under[\-\s]activated|shut\s+down)',
        r'\b(freeze\s+response|playing\s+dead|immobilized)',
        r'\b(disconnected|checked\s+out|not\s+here)',
        r'\b(collapsed|collapsing|imploding)',
    ]

    def __init__(self):
        """Initialize emotional regulation tracker"""
        logger.info("EmotionalRegulationTracker initialized")

    def track_emotional_regulation(self, messages: List[Dict]) -> Dict[str, Any]:
        """
        Track emotional regulation patterns across a conversation.

        Args:
            messages: List of message dictionaries with 'text' and 'sender' keys

        Returns:
            Dict with emotional events, profiles, and analysis
        """
        logger.info(f"Tracking emotional regulation in {len(messages)} messages")

        all_events: Dict[str, List[EmotionalEvent]] = defaultdict(list)
        emotional_profiles: Dict[str, RegulationProfile] = {}
        emotion_trajectory: Dict[str, List[float]] = defaultdict(list)

        for idx, message in enumerate(messages):
            text = message.get('text', '')
            sender = message.get('sender', 'Unknown')

            if not text.strip():
                continue

            # Detect emotional events
            events = self._detect_emotional_events(text, idx, sender)
            all_events[sender].extend(events)

            # Track emotional intensity
            intensity = self._calculate_emotional_intensity(text)
            emotion_trajectory[sender].append(intensity)

        # Build profiles for each speaker
        for speaker in set(msg.get('sender', 'Unknown') for msg in messages):
            events = all_events.get(speaker, [])
            trajectory = emotion_trajectory.get(speaker, [])
            emotional_profiles[speaker] = self._build_regulation_profile(
                speaker, events, trajectory
            )

        logger.info(f"Detected {sum(len(e) for e in all_events.values())} total emotional events")

        return {
            'emotional_events_by_speaker': dict(all_events),
            'regulation_profiles': emotional_profiles,
            'emotion_trajectories': dict(emotion_trajectory),
            'summary': self._generate_summary(emotional_profiles),
        }

    def _detect_emotional_events(
        self, text: str, message_index: int, sender: str
    ) -> List[EmotionalEvent]:
        """Detect all emotional events in a single message."""
        events: List[EmotionalEvent] = []

        # Check for volatility
        volatility_events = self._detect_volatility(text, message_index)
        events.extend(volatility_events)

        # Check for escalation
        escalation_events = self._detect_escalation(text, message_index)
        events.extend(escalation_events)

        # Check for de-escalation
        de_escalation_events = self._detect_de_escalation(text, message_index)
        events.extend(de_escalation_events)

        # Check for flooding
        flooding_events = self._detect_flooding(text, message_index)
        events.extend(flooding_events)

        # Check for recovery
        recovery_events = self._detect_recovery(text, message_index)
        events.extend(recovery_events)

        # Check for self-soothing
        soothing_events = self._detect_self_soothing(text, message_index)
        events.extend(soothing_events)

        return events

    def _detect_volatility(self, text: str, message_index: int) -> List[EmotionalEvent]:
        """Detect emotional volatility (sudden shifts)."""
        events: List[EmotionalEvent] = []

        for pattern in self.VOLATILITY_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                events.append(
                    EmotionalEvent(
                        event_type='volatility',
                        emotion_level=0.7,
                        emotional_tone='mixed',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                    )
                )

        return events

    def _detect_escalation(self, text: str, message_index: int) -> List[EmotionalEvent]:
        """Detect emotional escalation."""
        events: List[EmotionalEvent] = []

        for pattern in self.ESCALATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                intensity = self._calculate_pattern_intensity(match.group())
                events.append(
                    EmotionalEvent(
                        event_type='escalation',
                        emotion_level=intensity,
                        emotional_tone='negative',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                    )
                )

        return events

    def _detect_de_escalation(self, text: str, message_index: int) -> List[EmotionalEvent]:
        """Detect de-escalation attempts."""
        events: List[EmotionalEvent] = []

        for pattern in self.DE_ESCALATION_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                events.append(
                    EmotionalEvent(
                        event_type='de_escalation',
                        emotion_level=0.4,
                        emotional_tone='positive',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        regulation_strategy='de_escalation',
                        effectiveness='potential',
                    )
                )

        return events

    def _detect_flooding(self, text: str, message_index: int) -> List[EmotionalEvent]:
        """Detect emotional flooding (overwhelm)."""
        events: List[EmotionalEvent] = []

        for pattern in self.FLOODING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                events.append(
                    EmotionalEvent(
                        event_type='flooding',
                        emotion_level=0.9,
                        emotional_tone='negative',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                    )
                )

        return events

    def _detect_recovery(self, text: str, message_index: int) -> List[EmotionalEvent]:
        """Detect emotional recovery."""
        events: List[EmotionalEvent] = []

        for pattern in self.RECOVERY_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                events.append(
                    EmotionalEvent(
                        event_type='recovery',
                        emotion_level=0.3,
                        emotional_tone='positive',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        regulation_strategy='recovery',
                        effectiveness='effective',
                    )
                )

        return events

    def _detect_self_soothing(self, text: str, message_index: int) -> List[EmotionalEvent]:
        """Detect self-soothing strategies."""
        events: List[EmotionalEvent] = []

        for pattern in self.SELF_SOOTHING_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                events.append(
                    EmotionalEvent(
                        event_type='regulation_attempt',
                        emotion_level=0.5,
                        emotional_tone='neutral',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        regulation_strategy='self_soothing',
                        effectiveness='potential',
                    )
                )

        return events

    def _calculate_emotional_intensity(self, text: str) -> float:
        """Calculate overall emotional intensity of a message."""
        intensity = 0.5  # baseline

        # Negative intensity markers
        negative_markers = [
            ('furious', 0.95), ('devastating', 0.9), ('horrific', 0.88),
            ('terrible', 0.8), ('awful', 0.75), ('angry', 0.7),
            ('frustrated', 0.6), ('upset', 0.55)
        ]

        # Positive intensity markers
        positive_markers = [
            ('wonderful', 0.85), ('amazing', 0.8), ('excited', 0.75),
            ('happy', 0.65), ('glad', 0.55), ('content', 0.45)
        ]

        for marker, value in negative_markers:
            if marker.lower() in text.lower():
                intensity = max(intensity, value)

        for marker, value in positive_markers:
            if marker.lower() in text.lower():
                intensity = max(intensity, value)

        return min(intensity, 1.0)

    def _calculate_pattern_intensity(self, pattern_text: str) -> float:
        """Calculate intensity from a pattern match."""
        intensity = 0.6

        intense_words = ['furious', 'enraged', 'devastated', 'breaking', 'destroying']
        for word in intense_words:
            if word.lower() in pattern_text.lower():
                intensity = max(intensity, 0.85)

        return min(intensity, 1.0)

    def _extract_context(self, text: str, position: int, context_length: int = 60) -> str:
        """Extract context around a match position."""
        start = max(0, position - context_length)
        end = min(len(text), position + context_length)
        return text[start:end].strip()

    def _build_regulation_profile(
        self,
        speaker_name: str,
        events: List[EmotionalEvent],
        emotion_trajectory: List[float],
    ) -> RegulationProfile:
        """Build emotional regulation profile for a speaker."""
        profile = RegulationProfile(speaker_name=speaker_name)

        if not events and not emotion_trajectory:
            return profile

        # Calculate volatility
        if len(emotion_trajectory) > 1:
            profile.overall_volatility = statistics.stdev(emotion_trajectory) if len(emotion_trajectory) > 1 else 0.0
            profile.emotional_baseline = statistics.mean(emotion_trajectory)
            profile.peak_emotion_level = max(emotion_trajectory) if emotion_trajectory else 0.0
            profile.trough_emotion_level = min(emotion_trajectory) if emotion_trajectory else 0.0

        # Count mood swings
        mood_swings = 0
        for i in range(1, len(emotion_trajectory)):
            if emotion_trajectory[i] > emotion_trajectory[i-1] + 0.2:
                mood_swings += 1
            elif emotion_trajectory[i] < emotion_trajectory[i-1] - 0.2:
                mood_swings += 1
        profile.mood_swing_frequency = mood_swings

        # Analyze events
        escalation_count = sum(1 for e in events if e.event_type == 'escalation')
        de_escalation_count = sum(1 for e in events if e.event_type == 'de_escalation')
        soothing_count = sum(1 for e in events if e.regulation_strategy == 'self_soothing')
        flooding_count = sum(1 for e in events if e.event_type == 'flooding')
        recovery_count = sum(1 for e in events if e.event_type == 'recovery')

        profile.flooding_indicators = flooding_count
        profile.escalation_risk = min(escalation_count / max(len(events), 1), 1.0)
        profile.self_soothing_competence = soothing_count / max(len(events), 1)
        profile.total_regulation_attempts = de_escalation_count + soothing_count + recovery_count
        profile.successful_regulation_attempts = recovery_count + (de_escalation_count // 2)

        if profile.total_regulation_attempts > 0:
            profile.regulation_success_rate = (
                profile.successful_regulation_attempts / profile.total_regulation_attempts
            )

        # Recovery capability
        if escalation_count > 0:
            profile.recovery_capability = recovery_count / escalation_count if escalation_count > 0 else 0.5

        # Identify coping strategies
        coping_strategies: Dict[str, int] = defaultdict(int)
        for event in events:
            if event.regulation_strategy:
                coping_strategies[event.regulation_strategy] += 1

        # Detect cognitive reappraisal and rumination from text
        # This would require access to full messages - simplified for this implementation

        profile.coping_strategies = dict(coping_strategies)

        # Emotional flexibility (ability to vary emotional responses)
        emotional_variance = profile.overall_volatility
        profile.emotional_flexibility = min(0.7, emotional_variance)  # Capped at 0.7

        return profile

    def _generate_summary(self, regulation_profiles: Dict[str, RegulationProfile]) -> Dict[str, Any]:
        """Generate summary statistics."""
        if not regulation_profiles:
            return {
                'total_speakers_analyzed': 0,
                'avg_volatility': 0.0,
                'high_volatility_speakers': 0,
            }

        volatilities = [p.overall_volatility for p in regulation_profiles.values()]
        escalation_risks = [p.escalation_risk for p in regulation_profiles.values()]
        success_rates = [
            p.regulation_success_rate for p in regulation_profiles.values()
            if p.total_regulation_attempts > 0
        ]

        return {
            'total_speakers_analyzed': len(regulation_profiles),
            'avg_volatility': statistics.mean(volatilities) if volatilities else 0.0,
            'avg_escalation_risk': statistics.mean(escalation_risks) if escalation_risks else 0.0,
            'avg_regulation_success_rate': statistics.mean(success_rates) if success_rates else 0.0,
            'high_volatility_speakers': sum(1 for v in volatilities if v > 0.3),
            'speakers_with_regulation_attempts': sum(
                1 for p in regulation_profiles.values()
                if p.total_regulation_attempts > 0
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
            result: Output from track_emotional_regulation()
            messages: Original messages (optional)
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput instance
        """
        from nlp.schemas.adapters import EmotionalRegulationAdapter
        return EmotionalRegulationAdapter.to_unified(result, messages, processing_time_ms)
