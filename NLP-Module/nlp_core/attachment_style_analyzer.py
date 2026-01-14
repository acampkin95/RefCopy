#!/usr/bin/env python3
"""
Attachment Style Analyzer Module
Analyzes attachment patterns using ECR-R framework (Experiences in Close Relationships-Revised).
Detects secure, anxious (preoccupied), avoidant (dismissive), and disorganized (fearful) attachment
with earned secure attachment, disorganized subtypes, relationship patterns, and attachment injuries.

References:
- Bowlby, J. (1969). Attachment and Loss: Volume 1. Basic Books
- Ainsworth, M. D. S. (1978). Infancy in Uganda
- Hazan, C., & Shaver, P. (1987). Romantic Love Conceptualized as an Attachment Process
- Fraley, R. C., & Shaver, P. R. (2000). Adult romantic attachment: Theoretical developments
- Mikulincer, M., & Shaver, P. R. (2007). Attachment in Adulthood
"""

import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import statistics

logger = logging.getLogger(__name__)


@dataclass
class AttachmentIndicator:
    """Represents a detected attachment indicator"""
    indicator_type: str  # secure, anxious, avoidant, disorganized
    attachment_dimension: str  # autonomy, closeness, trust, fear, dependency, working_model_self, working_model_other
    text_segment: str
    message_index: int
    confidence: float  # 0-1
    supporting_evidence: List[str] = field(default_factory=list)
    ecr_r_dimension: Optional[str] = None  # anxiety, avoidance
    attachment_wound_indicator: bool = False  # Possible attachment injury


class ECRRQuadrant:
    """ECR-R four quadrant attachment classification constants."""
    SECURE = "secure"  # Low anxiety, Low avoidance
    ANXIOUS_PREOCCUPIED = "anxious_preoccupied"  # High anxiety, Low avoidance
    DISMISSIVE_AVOIDANT = "dismissive_avoidant"  # Low anxiety, High avoidance
    FEARFUL_AVOIDANT = "fearful_avoidant"  # High anxiety, High avoidance


@dataclass
class AttachmentProfile:
    """Overall attachment style profile for a speaker"""
    speaker_name: str
    primary_style: str = "secure"  # secure, anxious, avoidant, disorganized, mixed, earned_secure
    style_scores: Dict[str, float] = field(default_factory=dict)  # 0-1 for each style
    ecr_r_anxiety: float = 0.0  # ECR-R dimension: fear of abandonment/rejection (0-1)
    ecr_r_avoidance: float = 0.0  # ECR-R dimension: discomfort with closeness (0-1)

    # ECR-R Quadrant Classification (P1-003 fix)
    ecr_r_quadrant: str = ECRRQuadrant.SECURE  # Four-quadrant classification
    ecr_r_quadrant_confidence: float = 0.0  # Confidence in quadrant classification (0-1)
    ecr_r_anxiety_scaled: float = 2.5  # Anxiety on 1-7 scale (ECR-R standard)
    ecr_r_avoidance_scaled: float = 2.5  # Avoidance on 1-7 scale (ECR-R standard)
    ecr_r_model_of_self: float = 1.0  # Internal working model: Positive=1.0, Negative=-1.0
    ecr_r_model_of_other: float = 1.0  # Internal working model: Positive=1.0, Negative=-1.0

    # Specific dimensions
    anxiety_about_relationships: float = 0.0  # 0-1
    avoidance_of_intimacy: float = 0.0  # 0-1
    dependency_level: float = 0.0  # 0-1
    fear_of_abandonment: float = 0.0  # 0-1
    trust_in_others: float = 0.0  # 0-1
    self_reliance: float = 0.0  # 0-1
    working_model_of_self: float = 0.5  # 0-1, positive/negative self-view
    working_model_of_other: float = 0.5  # 0-1, positive/negative view of others

    # Pattern counts
    secure_indicators: int = 0
    anxious_indicators: int = 0
    avoidant_indicators: int = 0
    disorganized_indicators: int = 0

    # Disorganized subtypes
    fearful_avoidant_markers: int = 0  # Want closeness but fear rejection
    earned_secure_indicators: int = 0  # Evidence of earned security despite difficult history
    relationship_injury_markers: int = 0  # Attachment injuries detected

    # Protest behavior
    protest_behavior_score: float = 0.0  # 0-1, likelihood of protest behavior
    protest_behavior_type: Optional[str] = None  # anger, clinging, pursuit, withdrawal

    # Trend analysis
    attachment_stability: str = "stable"  # stable, fluctuating, deteriorating, improving
    relationship_satisfaction_proxy: float = 0.5  # 0-1
    relational_pattern_cycles: List[str] = field(default_factory=list)  # Identified cycles


class AttachmentStyleAnalyzer:
    """
    Analyzes attachment styles using evidence-based patterns from attachment theory.
    Based on Mary Ainsworth's attachment classifications and contemporary research.
    """

    # Secure attachment patterns (ECR-R Low Anxiety + Low Avoidance)
    SECURE_PATTERNS = [
        r'\b(I\s+feel|I\s+am)\s+(comfortable|safe|secure|confident)\s+\w+',
        r'\b(we\s+can|we\s+work|we\s+talk)\s+\w+',
        r'\b(I\s+trust|I\s+believe\s+in)\s+\w+',
        r'\b(open|honest|direct)\s+\w+(communication|talk|conversation)',
        r'\b(I\s+can|I\s+am\s+able)\s+to\s+(be\s+vulnerable|share|express)',
        r'\b(I\s+value|I\s+appreciate)\s+(you|your|our)\b',
        r'\b(I\s+support|I\s+understand)\s+(you|your|their)',
        r'\b(secure|stable|healthy)\s+(relationship|bond|connection)',
        # NEW: Added ECR-R aligned secure patterns (20% expansion)
        r'\b(comfortable\s+with|at\s+ease\s+with)\s+(intimacy|closeness|vulnerability)',
        r'\b(balance|balanced)\s+(between|of)\s+(space|closeness|independence|togetherness)',
        r'\b(I\s+can)\s+(ask\s+for|express)\s+(help|needs|what\s+I\s+need)',
        r'\b(we\s+work\s+through|work\s+out|resolve)\s+(issues|problems|conflicts)\s+(together|as\s+a\s+team)',
        r'\b(feel\s+connected|emotionally\s+available|present\s+with)\s+(you|each\s+other)',
        r'\b(mutual|reciprocal)\s+(respect|support|understanding|care)',
        r'\b(I\s+know|I\s+feel)\s+(you\'ll|you\s+will)\s+(be\s+there|support|understand)',
        r'\b(comfortable\s+depending|okay\s+to\s+depend|safe\s+to\s+rely)\s+on',
    ]

    # Anxious attachment patterns (ECR-R High Anxiety dimension)
    ANXIOUS_PATTERNS = [
        r'\b(need|need\s+to|constantly|always\s+need)\s+\w+\s+(reassurance|confirmation|validation)',
        r'\b(are\s+you|do\s+you|will\s+you)\s+(still|really|truly)\s+(love|care)\s+(me|about\s+me)',
        r'\b(I\s+worry|I\s+am\s+worried|I\s+am\s+afraid)\s+(you\s+)?(will|might)\s+(leave|abandon|forget)',
        r'\b(what\s+if\s+you)\s+(leave|abandon|cheat|replace)',
        r'\b(don\'t|can\'t)\s+\w+\s+(without|without\s+you)',
        r'\b(desperate|clingy|needy|dependent)\b',
        r'\b(I\s+can\'t|I\s+won\'t|I\s+can\'t\s+live)\s+(without\s+)?you',
        r'\b(please\s+don\'t|don\'t\s+leave|stay\s+with)\s+me',
        r'\b(jealous|insecure|anxious)\s+\w+(about\s+)?(you|us|our)',
        r'\b(hypervigilant|monitoring|checking)\s+\w+(on\s+)?(you|your)',
        # NEW: ECR-R Anxiety dimension expansion (preoccupied attachment)
        r'\b(obsess|obsessing|obsessed)\s+(over|about|with)\s+(you|us|where\s+you|what\s+you)',
        r'\b(why\s+haven\'t\s+you|why\s+didn\'t\s+you)\s+(called|texted|responded|replied)',
        r'\b(I\s+need\s+to\s+know|tell\s+me)\s+(you\s+still|you\s+love|where\s+you)',
        r'\b(fear\s+of|afraid\s+of|terrified\s+of)\s+(losing\s+you|being\s+alone|rejection)',
        r'\b(read\s+too\s+much|overthink|overanalyze)\s+(into|your|every)',
        r'\b(constantly\s+seeking|always\s+seeking|seeking)\s+(approval|reassurance|validation)',
        r'\b(feel\s+like|afraid|worried)\s+(you\'re\s+pulling|you\'re\s+drifting|you\'ll\s+leave)',
        r'\b(attachment|anxious)\s+(style|pattern|issues)',
    ]

    # Avoidant attachment patterns (ECR-R High Avoidance dimension)
    AVOIDANT_PATTERNS = [
        r'\b(don\'t\s+need|don\'t\s+want|not\s+interested\s+in)\s+\w+(relationship|closeness|intimacy)',
        r'\b(independent|self\s+sufficient|don\'t\s+rely)\s+\w+',
        r'\b(distance|space|alone|time\s+apart)\b',
        r'\b(emotional|feelings|vulnerability)\s+\w+\s+(difficult|hard|uncomfortable)',
        r'\b(I\s+prefer|I\s+like)\s+(being\s+alone|solitude|my\s+own)\b',
        r'\b(don\'t\s+want|not\s+comfortable\s+with)\s+(intimacy|closeness|affection)',
        r'\b(moving\s+on|moving\s+forward)\s+(without|alone)\b',
        r'\b(cold|distant|emotionally\s+unavailable)\b',
        r'\b(can\'t|won\'t|refuse\s+to)\s+(commit|settle\s+down|get\s+serious)',
        r'\b(independent|self\s+reliant|autonomous)\b',
        # NEW: ECR-R Avoidance dimension expansion (dismissive attachment)
        r'\b(don\'t\s+like|uncomfortable\s+with|hate)\s+(being\s+close|too\s+close|dependency)',
        r'\b(feel\s+suffocated|feel\s+trapped|feel\s+smothered)\s+(by|when)',
        r'\b(keep\s+people|keep\s+them|keep\s+partners)\s+at\s+(a\s+distance|arm\'s\s+length)',
        r'\b(emotions|feelings)\s+(are|seem)\s+(weak|unnecessary|burden|liability)',
        r'\b(prefer\s+not\s+to|rather\s+not|don\'t\s+want\s+to)\s+(depend|rely|lean)\s+on',
        r'\b(fine\s+on\s+my\s+own|better\s+off\s+alone|don\'t\s+need\s+anyone)',
        r'\b(shut\s+down|walls\s+up|protective\s+shell|emotional\s+walls)',
        r'\b(deactivating|deactivate|withdraw|pull\s+away)\s+(when|during)\s+(conflict|stress|emotions)',
    ]

    # Disorganized attachment patterns (ECR-R High Anxiety + High Avoidance = Fearful-Avoidant)
    DISORGANIZED_PATTERNS = [
        r'\b(confused|mixed\s+feelings|don\'t\s+know)\s+\w+(feel|want|need)',
        r'\b(hot\s+and\s+cold|push\s+away|pull\s+close)\b',
        r'\b(love\s+and\s+hate|can\'t\s+live\s+with|can\'t\s+live\s+without)\b',
        r'\b(simultaneous|both|at\s+the\s+same\s+time)\s+(want|need|feel)\b',
        r'\b(contradictory|inconsistent|unpredictable)\s+\w+',
        r'\b(scared|frightened|terrified)\s+(of|by)\s+(intimacy|rejection|abandonment)',
        r'\b(cycle|pattern)\s+(of|repeating)\s+(push\s+pull|approach\s+avoid)',
        r'\b(trauma|abuse|betrayal)\s+\w+(affecting|impacting|influencing)',
        r'\b(trust\s+issues|can\'t\s+trust|don\'t\s+trust)\b',
        # NEW: Fearful-Avoidant (Disorganized) expansion - Main-Hesse research aligned
        r'\b(want\s+closeness|crave\s+intimacy|desire\s+connection)\s+(but|yet)\s+(scared|afraid|terrified)',
        r'\b(approach|come\s+close)\s+(then|and\s+then|but)\s+(avoid|pull\s+away|withdraw)',
        r'\b(freeze|frozen|paralyzed)\s+(in|during|when)\s+(relationship|intimacy|conflict)',
        r'\b(unresolved\s+trauma|childhood\s+trauma|early\s+trauma)\s+(affecting|impacting)',
        r'\b(fearing\s+both|afraid\s+of\s+both)\s+(closeness|intimacy)\s+and\s+(abandonment|rejection)',
        r'\b(sabotage|self[\-\s]sabotage|sabotaging)\s+(relationship|intimacy|connection)',
        r'\b(dissociate|dissociating|dissociation)\s+(during|when|in)\s+(intimacy|conflict|stress)',
        r'\b(caregiver|parent)\s+(was|were)\s+(source\s+of|both\s+fear\s+and\s+comfort)',
    ]

    # Dependency language
    DEPENDENCY_PATTERNS = [
        r'\b(depend|rely|count)\s+(on\s+)?(you|him|her|them)',
        r'\b(without\s+)?you\s+(I\s+)?(can\'t|won\'t|don\'t)\s+\w+',
        r'\b(need\s+you|need\s+your)\s+\w+(support|help|approval|validation)',
        r'\b(lost|empty|incomplete)\s+\w+(without\s+)?you',
        r'\b(emotionally\s+dependent|needy|co\s+dependent)\b',
        r'\b(control|control\s+me|need\s+to\s+control)\b',
    ]

    # Fear of abandonment
    ABANDONMENT_FEAR_PATTERNS = [
        r'\b(afraid|fear|scared)\s+(of|that)\s+(you\s+)?(will\s+)?(leave|abandon|forget)',
        r'\b(terrified|petrified)\s+(of|by)\s+(abandonment|rejection|loss)',
        r'\b(please\s+don\'t|don\'t|never)\s+(leave|go|abandon|forget)\b',
        r'\b(what\s+if\s+you)\s+(left|abandoned|rejected)\s+me',
        r'\b(betrayal|betrayed|let\s+down)\b',
        r'\b(alone|lonely|abandoned|forgotten)\b',
        r'\b(when\s+you\s+leave|if\s+you\s+go|when\s+you\s+left)\b',
    ]

    # Intimacy avoidance
    INTIMACY_AVOIDANCE_PATTERNS = [
        r'\b(emotional\s+distance|keep\s+distance|maintain\s+distance)\b',
        r'\b(too\s+intimate|too\s+close|getting\s+too\s+close)\b',
        r'\b(need\s+space|need\s+breathing\s+room|need\s+to\s+breathe)\b',
        r'\b(vulnerable|exposed|exposed\s+to)\s+\w+',
        r'\b(share|sharing)\s+\w+(difficult|hard|impossible|uncomfortable)',
        r'\b(feelings|emotions|personal)\s+\w+(hard\s+to|difficult\s+to|won\'t)\s+(share|discuss)',
        r'\b(wall|barrier|defend|defend\s+myself)\b',
        r'\b(guard|guarded|protective)\s+\w+(my\s+)?(heart|feelings|emotions)',
    ]

    # Relationship satisfaction proxy patterns
    SATISFACTION_POSITIVE = [
        r'\b(happy|satisfied|content|fulfilled)\s+(in|with|about)\s+(our|this|the)\s+relationship',
        r'\b(grateful|thankful|appreciate)\s+\w+\b',
        r'\b(connected|bonded|close)\s+to\s+you',
        r'\b(support\s+each\s+other|work\s+together|team)\b',
    ]

    SATISFACTION_NEGATIVE = [
        r'\b(unhappy|unsatisfied|miserable)\s+(in|with)\s+(our|this|the)\s+relationship',
        r'\b(fed\s+up|tired|exhausted)\s+(with\s+)?you',
        r'\b(resentful|bitter|angry)\s+\w+\s+(you|your)',
        r'\b(mistake|error|wrong|bad)\s+\w+(relationship|choice)',
    ]

    # Earned secure attachment patterns (positive despite challenges)
    EARNED_SECURE_PATTERNS = [
        r'\b(learned|learned\s+to|I\s+now|I\'ve\s+come\s+to)\s+\w+(trust|believe|see)',
        r'\b(despite|though|even\s+though|after\s+all)\s+\w+',
        r'\b(I\s+understand|I\s+see\s+now|I\s+realize\s+now)\s+\w+',
        r'\b(therapy|counseling|work\s+on|worked\s+on|I\'ve\s+worked)\b',
        r'\b(healthier|better|stronger|more\s+secure)\s+\w+(now|relationship)',
        r'\b(healing|healed|recovered|moving\s+forward)\b',
    ]

    # Protest behavior patterns
    PROTEST_ANGER = [
        r'\b(angry|furious|rage|yell|shout|scream)\b',
        r'\b(you\s+(always|never|always\s+do|never\s+do)|why\s+do\s+you)\b',
        r'\b(demanding|demand|insist|must|have\s+to)\b',
    ]

    PROTEST_CLINGING = [
        r'\b(please|don\'t|can\'t|won\'t|need\s+you)\b',
        r'\b(stay|stay\s+with|don\'t\s+leave|don\'t\s+go)\b',
        r'\b(forever|always|never\s+leave)\b',
    ]

    PROTEST_PURSUIT = [
        r'\b(chase|follow|pursuing|keep\s+trying|won\'t\s+give\s+up)\b',
        r'\b(constant\s+contact|always\s+available|wait\s+for\s+you)\b',
    ]

    PROTEST_WITHDRAWAL = [
        r'\b(ignore|silent|treatment|cold\s+shoulder|shut\s+down)\b',
        r'\b(distance|away|leave|gone|disappear)\b',
    ]

    # Attachment injury patterns (relational betrayal)
    ATTACHMENT_INJURY_PATTERNS = [
        r'\b(betrayed|betrayal|let\s+down|disappointed)\b',
        r'\b(broken\s+trust|broke\s+my\s+trust|trust\s+issue)\b',
        r'\b(unfaithful|unforgive|unforgivable|cruel)\b',
        r'\b(when\s+I\s+needed\s+you|when\s+you\s+abandoned|left\s+me|when\s+you\s+hurt)\b',
    ]

    # Fearful-avoidant (disorganized) subtypes
    FEARFUL_AVOIDANT_PATTERNS = [
        r'\b(want\s+to\s+be\s+close|need\s+closeness|crave.*but.*scared)\b',
        r'\b(push\s+away.*pull\s+close|come\s+closer.*go\s+away)\b',
        r'\b(attraction.*repulsion|love.*fear|need.*afraid)\b',
    ]

    # Working model of self patterns
    POSITIVE_SELF_MODEL = [
        r'\b(worthy|valuable|lovable|capable|strong|confident)\b',
        r'\b(deserve|I\s+deserve|deserve\s+love|deserve\s+respect)\b',
    ]

    NEGATIVE_SELF_MODEL = [
        r'\b(unworthy|unlovable|broken|damaged|flawed|inadequate)\b',
        r'\b(don\'t\s+deserve|not\s+good\s+enough|not\s+lovable)\b',
    ]

    # Working model of other patterns
    POSITIVE_OTHER_MODEL = [
        r'\b(trustworthy|reliable|caring|supportive|good)\b',
        r'\b(can\s+trust|can\s+rely|can\s+count)\s+on',
    ]

    NEGATIVE_OTHER_MODEL = [
        r'\b(untrustworthy|unreliable|selfish|cruel|bad)\b',
        r'\b(can\'t\s+trust|can\'t\s+rely|can\'t\s+count)\s+on',
    ]

    def __init__(self):
        """Initialize attachment style analyzer"""
        logger.info("AttachmentStyleAnalyzer initialized")

    def analyze(self, text: str) -> Dict[str, Any]:
        """
        Analyze a single text for attachment patterns.

        ISSUE-FUNC-004 FIX: This method provides single-text analysis capability
        for use by clinical_psychology_passes.py Pass22_AttachmentStyleAssessment.

        Args:
            text: Single text string to analyze

        Returns:
            Dict with attachment profile data including ECR-R scores
        """
        if not text or not text.strip():
            return self._get_empty_profile_dict()

        # Detect indicators in the text
        indicators = self._detect_message_indicators(text, 0, 'speaker')

        # Build profile from indicators
        profile = self._build_attachment_profile('speaker', indicators)

        # Convert AttachmentProfile to dict for JSON serialization
        return {
            'primary_style': profile.primary_style,
            'style_scores': profile.style_scores,
            'ecr_r_anxiety': profile.ecr_r_anxiety,
            'ecr_r_avoidance': profile.ecr_r_avoidance,
            # ECR-R Quadrant Classification (ISSUE-FUNC-004 FIX)
            'ecr_r_quadrant': profile.ecr_r_quadrant,
            'ecr_r_quadrant_confidence': profile.ecr_r_quadrant_confidence,
            'ecr_r_anxiety_scaled': profile.ecr_r_anxiety_scaled,
            'ecr_r_avoidance_scaled': profile.ecr_r_avoidance_scaled,
            'ecr_r_model_of_self': profile.ecr_r_model_of_self,
            'ecr_r_model_of_other': profile.ecr_r_model_of_other,
            # Indicator counts
            'secure_indicators': profile.secure_indicators,
            'anxious_indicators': profile.anxious_indicators,
            'avoidant_indicators': profile.avoidant_indicators,
            'disorganized_indicators': profile.disorganized_indicators,
            'relationship_injury_markers': profile.relationship_injury_markers,
            'earned_secure_indicators': profile.earned_secure_indicators,
            # Dimensions
            'anxiety_about_relationships': profile.anxiety_about_relationships,
            'avoidance_of_intimacy': profile.avoidance_of_intimacy,
            'fear_of_abandonment': profile.fear_of_abandonment,
            'dependency_level': profile.dependency_level,
            'trust_in_others': profile.trust_in_others,
            'self_reliance': profile.self_reliance,
            'working_model_of_self': profile.working_model_of_self,
            'working_model_of_other': profile.working_model_of_other,
            # Protest behavior
            'protest_behavior_score': profile.protest_behavior_score,
            'protest_behavior_type': profile.protest_behavior_type,
            # Stability
            'attachment_stability': profile.attachment_stability,
            'relationship_satisfaction_proxy': profile.relationship_satisfaction_proxy,
        }

    def _get_empty_profile_dict(self) -> Dict[str, Any]:
        """Return an empty profile dict for cases with no text."""
        return {
            'primary_style': 'unknown',
            'style_scores': {},
            'ecr_r_anxiety': 0.0,
            'ecr_r_avoidance': 0.0,
            'ecr_r_quadrant': ECRRQuadrant.SECURE,
            'ecr_r_quadrant_confidence': 0.0,
            'ecr_r_anxiety_scaled': 2.5,
            'ecr_r_avoidance_scaled': 2.5,
            'ecr_r_model_of_self': 1.0,
            'ecr_r_model_of_other': 1.0,
            'secure_indicators': 0,
            'anxious_indicators': 0,
            'avoidant_indicators': 0,
            'disorganized_indicators': 0,
            'relationship_injury_markers': 0,
            'earned_secure_indicators': 0,
            'anxiety_about_relationships': 0.0,
            'avoidance_of_intimacy': 0.0,
            'fear_of_abandonment': 0.0,
            'dependency_level': 0.0,
            'trust_in_others': 0.5,
            'self_reliance': 0.0,
            'working_model_of_self': 0.5,
            'working_model_of_other': 0.5,
            'protest_behavior_score': 0.0,
            'protest_behavior_type': None,
            'attachment_stability': 'stable',
            'relationship_satisfaction_proxy': 0.5,
        }

    def analyze_attachment_styles(self, messages: List[Dict]) -> Dict[str, Any]:
        """
        Analyze attachment styles across all messages in a conversation.

        Args:
            messages: List of message dictionaries with 'text' and 'sender' keys

        Returns:
            Dict with attachment indicators and profiles per speaker
        """
        logger.info(f"Analyzing attachment styles in {len(messages)} messages")

        all_indicators: Dict[str, List[AttachmentIndicator]] = defaultdict(list)
        attachment_profiles: Dict[str, AttachmentProfile] = {}

        for idx, message in enumerate(messages):
            text = message.get('text', '')
            sender = message.get('sender', 'Unknown')

            if not text.strip():
                continue

            # Detect all attachment indicators
            indicators = self._detect_message_indicators(text, idx, sender)
            all_indicators[sender].extend(indicators)

        # Build profiles for each speaker
        for speaker, indicators in all_indicators.items():
            attachment_profiles[speaker] = self._build_attachment_profile(
                speaker, indicators
            )

        logger.info(
            f"Detected {sum(len(i) for i in all_indicators.values())} total attachment indicators"
        )

        return {
            'indicators_by_speaker': dict(all_indicators),
            'attachment_profiles': attachment_profiles,
            'summary': self._generate_summary(attachment_profiles),
        }

    def _detect_message_indicators(
        self, text: str, message_index: int, sender: str
    ) -> List[AttachmentIndicator]:
        """Detect all attachment indicators in a single message."""
        indicators: List[AttachmentIndicator] = []

        # Secure attachment
        secure_results = self._detect_secure_attachment(text, message_index)
        indicators.extend(secure_results)

        # Anxious attachment
        anxious_results = self._detect_anxious_attachment(text, message_index)
        indicators.extend(anxious_results)

        # Avoidant attachment
        avoidant_results = self._detect_avoidant_attachment(text, message_index)
        indicators.extend(avoidant_results)

        # Disorganized attachment
        disorganized_results = self._detect_disorganized_attachment(text, message_index)
        indicators.extend(disorganized_results)

        # Dependency language
        dependency_results = self._detect_dependency_language(text, message_index)
        indicators.extend(dependency_results)

        # Fear of abandonment
        abandonment_results = self._detect_abandonment_fear(text, message_index)
        indicators.extend(abandonment_results)

        # Intimacy avoidance
        intimacy_results = self._detect_intimacy_avoidance(text, message_index)
        indicators.extend(intimacy_results)

        # Earned secure attachment
        earned_secure_results = self._detect_earned_secure(text, message_index)
        indicators.extend(earned_secure_results)

        # Protest behaviors
        protest_results = self._detect_protest_behaviors(text, message_index)
        indicators.extend(protest_results)

        # Attachment injuries
        injury_results = self._detect_attachment_injuries(text, message_index)
        indicators.extend(injury_results)

        # Fearful-avoidant subtypes
        fearful_avoidant_results = self._detect_fearful_avoidant(text, message_index)
        indicators.extend(fearful_avoidant_results)

        # Working models
        self_model_results = self._detect_self_working_model(text, message_index)
        indicators.extend(self_model_results)

        other_model_results = self._detect_other_working_model(text, message_index)
        indicators.extend(other_model_results)

        return indicators

    def _detect_secure_attachment(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect secure attachment indicators."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.SECURE_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='secure',
                        attachment_dimension='trust',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['secure language pattern'],
                    )
                )

        return indicators

    def _detect_anxious_attachment(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect anxious attachment indicators."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.ANXIOUS_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_attachment_confidence(match.group(), text, 'anxious')

                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='fear_of_abandonment',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        supporting_evidence=['reassurance seeking', 'abandonment concerns'],
                    )
                )

        return indicators

    def _detect_avoidant_attachment(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect avoidant attachment indicators."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.AVOIDANT_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_attachment_confidence(match.group(), text, 'avoidant')

                indicators.append(
                    AttachmentIndicator(
                        indicator_type='avoidant',
                        attachment_dimension='autonomy',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        supporting_evidence=['distance seeking', 'independence emphasis'],
                    )
                )

        return indicators

    def _detect_disorganized_attachment(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect disorganized attachment indicators."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.DISORGANIZED_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_attachment_confidence(match.group(), text, 'disorganized')

                indicators.append(
                    AttachmentIndicator(
                        indicator_type='disorganized',
                        attachment_dimension='trust',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        supporting_evidence=['conflicting needs', 'fear-based approach'],
                    )
                )

        return indicators

    def _detect_dependency_language(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect dependency language patterns."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.DEPENDENCY_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='dependency',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.65,
                        supporting_evidence=['dependency expressed'],
                    )
                )

        return indicators

    def _detect_abandonment_fear(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect fear of abandonment patterns."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.ABANDONMENT_FEAR_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                confidence = self._calculate_attachment_confidence(match.group(), text, 'abandonment_fear')

                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='fear_of_abandonment',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=confidence,
                        supporting_evidence=['abandonment fear', 'rejection sensitivity'],
                    )
                )

        return indicators

    def _detect_intimacy_avoidance(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect intimacy avoidance patterns."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.INTIMACY_AVOIDANCE_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='avoidant',
                        attachment_dimension='intimacy_avoidance',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.65,
                        supporting_evidence=['intimacy avoidance', 'emotional distance'],
                    )
                )

        return indicators

    def _calculate_attachment_confidence(self, pattern_text: str, full_text: str, attachment_type: str) -> float:
        """Calculate confidence for attachment indicator."""
        confidence = 0.6

        # Strengthening evidence
        strengtheners = {
            'anxious': ['always', 'need', 'please', 'desperate', 'can\'t live without'],
            'avoidant': ['never', 'don\'t want', 'independent', 'alone', 'distance'],
            'disorganized': ['confused', 'scared', 'both', 'contradictory'],
        }

        if attachment_type in strengtheners:
            found_strengtheners = sum(
                1 for s in strengtheners[attachment_type]
                if s.lower() in full_text.lower()
            )
            confidence += min(found_strengtheners * 0.05, 0.2)

        return min(confidence, 1.0)

    def _detect_earned_secure(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect earned secure attachment (positive growth despite challenges)."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.EARNED_SECURE_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='secure',
                        attachment_dimension='resilience',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.8,
                        supporting_evidence=['earned security', 'growth despite challenges'],
                    )
                )

        return indicators

    def _detect_protest_behaviors(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect protest behavior patterns."""
        indicators: List[AttachmentIndicator] = []

        # Anger protest
        for pattern in self.PROTEST_ANGER:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='protest_behavior',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['anger-based protest'],
                    )
                )

        # Clinging protest
        for pattern in self.PROTEST_CLINGING:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='protest_behavior',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['clinging-based protest'],
                    )
                )

        # Withdrawal protest
        for pattern in self.PROTEST_WITHDRAWAL:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='avoidant',
                        attachment_dimension='protest_behavior',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['withdrawal-based protest'],
                    )
                )

        return indicators

    def _detect_attachment_injuries(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect attachment injuries (relational betrayal trauma)."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.ATTACHMENT_INJURY_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='disorganized',
                        attachment_dimension='attachment_injury',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.75,
                        supporting_evidence=['attachment injury', 'relational trauma'],
                        attachment_wound_indicator=True,
                    )
                )

        return indicators

    def _detect_fearful_avoidant(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect fearful-avoidant (disorganized subtype) patterns."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.FEARFUL_AVOIDANT_PATTERNS:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='disorganized',
                        attachment_dimension='fear_avoidance_conflict',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.75,
                        supporting_evidence=['fearful-avoidant conflict'],
                    )
                )

        return indicators

    def _detect_self_working_model(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect working model of self (self-esteem dimension)."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.POSITIVE_SELF_MODEL:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='secure',
                        attachment_dimension='working_model_self',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['positive self-view'],
                    )
                )

        for pattern in self.NEGATIVE_SELF_MODEL:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='working_model_self',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['negative self-view'],
                    )
                )

        return indicators

    def _detect_other_working_model(self, text: str, message_index: int) -> List[AttachmentIndicator]:
        """Detect working model of other (trustworthiness dimension)."""
        indicators: List[AttachmentIndicator] = []

        for pattern in self.POSITIVE_OTHER_MODEL:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='secure',
                        attachment_dimension='working_model_other',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['positive other-view'],
                    )
                )

        for pattern in self.NEGATIVE_OTHER_MODEL:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                indicators.append(
                    AttachmentIndicator(
                        indicator_type='anxious',
                        attachment_dimension='working_model_other',
                        text_segment=self._extract_context(text, match.start()),
                        message_index=message_index,
                        confidence=0.7,
                        supporting_evidence=['negative other-view'],
                    )
                )

        return indicators

    def _extract_context(self, text: str, position: int, context_length: int = 60) -> str:
        """Extract context around a match position."""
        start = max(0, position - context_length)
        end = min(len(text), position + context_length)
        return text[start:end].strip()

    def _build_attachment_profile(
        self, speaker_name: str, indicators: List[AttachmentIndicator]
    ) -> AttachmentProfile:
        """Build overall attachment profile for a speaker with ECR-R framework."""
        profile = AttachmentProfile(speaker_name=speaker_name)

        if not indicators:
            return profile

        # Count indicators by type
        type_counts = defaultdict(int)
        dimension_counts = defaultdict(int)
        injury_count = 0
        earned_secure_count = 0
        protest_behaviors = []

        for indicator in indicators:
            type_counts[indicator.indicator_type] += 1
            dimension_counts[indicator.attachment_dimension] += 1

            if indicator.attachment_wound_indicator:
                injury_count += 1

            if indicator.indicator_type == 'secure' and 'earned' in str(indicator.supporting_evidence).lower():
                earned_secure_count += 1

            if 'protest' in indicator.attachment_dimension:
                protest_behaviors.append(indicator)

        profile.secure_indicators = type_counts.get('secure', 0)
        profile.anxious_indicators = type_counts.get('anxious', 0)
        profile.avoidant_indicators = type_counts.get('avoidant', 0)
        profile.disorganized_indicators = type_counts.get('disorganized', 0)
        profile.fearful_avoidant_markers = sum(
            1 for ind in indicators if 'fearful' in str(ind.supporting_evidence).lower()
        )
        profile.earned_secure_indicators = earned_secure_count
        profile.relationship_injury_markers = injury_count

        total_indicators = len(indicators)

        # ECR-R Dimensions
        # Anxiety: fear of rejection/abandonment (anxious attachment)
        profile.ecr_r_anxiety = (
            dimension_counts.get('fear_of_abandonment', 0) +
            dimension_counts.get('dependency', 0)
        ) / max(total_indicators, 1)

        # Avoidance: discomfort with closeness (avoidant attachment)
        profile.ecr_r_avoidance = (
            dimension_counts.get('autonomy', 0) +
            dimension_counts.get('intimacy_avoidance', 0)
        ) / max(total_indicators, 1)

        # ECR-R Quadrant Classification (P1-003 fix)
        # Convert 0-1 scores to 1-7 scale for clinical alignment
        # ECR-R uses 1-7 Likert scale with midpoint 4.0 as cutoff
        ecr_r_cutoff = 4.0  # Standard ECR-R midpoint cutoff

        # Scale anxiety and avoidance from 0-1 to 1-7 range
        # Baseline of 2.5 (slightly below midpoint) + indicator-based adjustment
        anxiety_raw = dimension_counts.get('fear_of_abandonment', 0) + dimension_counts.get('dependency', 0)
        avoidance_raw = dimension_counts.get('autonomy', 0) + dimension_counts.get('intimacy_avoidance', 0)

        # Each indicator adds ~0.5 to the score from baseline 2.5
        profile.ecr_r_anxiety_scaled = min(7.0, max(1.0, 2.5 + (anxiety_raw * 0.5)))
        profile.ecr_r_avoidance_scaled = min(7.0, max(1.0, 2.5 + (avoidance_raw * 0.5)))

        # Determine quadrant based on cutoffs
        high_anxiety = profile.ecr_r_anxiety_scaled >= ecr_r_cutoff
        high_avoidance = profile.ecr_r_avoidance_scaled >= ecr_r_cutoff

        if not high_anxiety and not high_avoidance:
            profile.ecr_r_quadrant = ECRRQuadrant.SECURE
        elif high_anxiety and not high_avoidance:
            profile.ecr_r_quadrant = ECRRQuadrant.ANXIOUS_PREOCCUPIED
        elif not high_anxiety and high_avoidance:
            profile.ecr_r_quadrant = ECRRQuadrant.DISMISSIVE_AVOIDANT
        else:  # high_anxiety and high_avoidance
            profile.ecr_r_quadrant = ECRRQuadrant.FEARFUL_AVOIDANT

        # Calculate internal working models (Bartholomew, 1990)
        # High anxiety = negative model of self; High avoidance = negative model of other
        profile.ecr_r_model_of_self = -1.0 if high_anxiety else 1.0
        profile.ecr_r_model_of_other = -1.0 if high_avoidance else 1.0

        # Quadrant confidence based on distance from boundaries
        anxiety_distance = abs(profile.ecr_r_anxiety_scaled - ecr_r_cutoff)
        avoidance_distance = abs(profile.ecr_r_avoidance_scaled - ecr_r_cutoff)
        # More distance from cutoff = higher confidence; scale from 0.5 to 0.95
        avg_distance = (anxiety_distance + avoidance_distance) / 2
        profile.ecr_r_quadrant_confidence = min(0.95, 0.5 + (avg_distance * 0.15))

        # Calculate style scores (0-1)
        if total_indicators > 0:
            profile.style_scores['secure'] = profile.secure_indicators / total_indicators
            profile.style_scores['anxious'] = profile.anxious_indicators / total_indicators
            profile.style_scores['avoidant'] = profile.avoidant_indicators / total_indicators
            profile.style_scores['disorganized'] = profile.disorganized_indicators / total_indicators

        # Determine primary style
        if profile.style_scores:
            primary_style = max(profile.style_scores, key=profile.style_scores.get)
            primary_score = profile.style_scores[primary_style]

            # Check for earned security
            if earned_secure_count > 0 and profile.style_scores.get('secure', 0) > 0.3:
                profile.primary_style = 'earned_secure'
            elif primary_score >= 0.4:
                profile.primary_style = primary_style
            else:
                # Check if multiple styles are present
                significant_styles = [
                    s for s, score in profile.style_scores.items() if score > 0.15
                ]
                profile.primary_style = 'mixed' if len(significant_styles) > 1 else 'secure'

        # Calculate specific dimensions
        profile.anxiety_about_relationships = profile.anxious_indicators / max(total_indicators, 1)
        profile.avoidance_of_intimacy = profile.avoidant_indicators / max(total_indicators, 1)
        profile.fear_of_abandonment = self._calculate_abandonment_fear_score(indicators)
        profile.dependency_level = self._calculate_dependency_score(indicators)
        profile.trust_in_others = profile.style_scores.get('secure', 0.5)
        profile.self_reliance = profile.avoidant_indicators / max(total_indicators, 1)

        # Working models
        positive_self = dimension_counts.get('working_model_self', 0) // 2
        profile.working_model_of_self = min(1.0, positive_self / max(total_indicators, 1))

        positive_other = dimension_counts.get('working_model_other', 0) // 2
        profile.working_model_of_other = min(1.0, positive_other / max(total_indicators, 1))

        # Protest behavior scoring
        profile.protest_behavior_score = len(protest_behaviors) / max(total_indicators, 1)
        if protest_behaviors:
            # Determine primary protest type
            if any('anger' in str(p.supporting_evidence).lower() for p in protest_behaviors):
                profile.protest_behavior_type = 'anger'
            elif any('clinging' in str(p.supporting_evidence).lower() for p in protest_behaviors):
                profile.protest_behavior_type = 'clinging'
            elif any('withdrawal' in str(p.supporting_evidence).lower() for p in protest_behaviors):
                profile.protest_behavior_type = 'withdrawal'

        # Relationship satisfaction
        profile.relationship_satisfaction_proxy = self._calculate_satisfaction(indicators)

        # Identify relational pattern cycles
        if profile.anxious_indicators > 0 and profile.avoidant_indicators > 0:
            profile.relational_pattern_cycles.append('pursue-withdraw cycle')
        if profile.disorganized_indicators > 0:
            profile.relational_pattern_cycles.append('approach-avoidance conflict')
        if injury_count > 0:
            profile.relational_pattern_cycles.append('injury-recovery cycle')

        # Attachment stability assessment
        if profile.fearful_avoidant_markers > profile.earned_secure_indicators:
            profile.attachment_stability = 'fluctuating'
        elif injury_count > 0 and earned_secure_count == 0:
            profile.attachment_stability = 'deteriorating'
        elif earned_secure_count > 0:
            profile.attachment_stability = 'improving'
        else:
            profile.attachment_stability = 'stable'

        return profile

    def _calculate_abandonment_fear_score(self, indicators: List[AttachmentIndicator]) -> float:
        """Calculate fear of abandonment score."""
        abandonment_indicators = sum(
            1 for ind in indicators
            if ind.attachment_dimension == 'fear_of_abandonment'
        )
        return abandonment_indicators / max(len(indicators), 1)

    def _calculate_dependency_score(self, indicators: List[AttachmentIndicator]) -> float:
        """Calculate dependency level score."""
        dependency_indicators = sum(
            1 for ind in indicators
            if ind.attachment_dimension == 'dependency'
        )
        return dependency_indicators / max(len(indicators), 1)

    def _calculate_satisfaction(self, indicators: List[AttachmentIndicator]) -> float:
        """Calculate relationship satisfaction proxy score."""
        # Placeholder - would be based on positive vs negative language analysis
        anxious_count = sum(1 for ind in indicators if ind.indicator_type == 'anxious')
        avoidant_count = sum(1 for ind in indicators if ind.indicator_type == 'avoidant')
        disorganized_count = sum(1 for ind in indicators if ind.indicator_type == 'disorganized')

        total = len(indicators)
        if total == 0:
            return 0.5

        # Lower insecure attachment = higher satisfaction
        insecure_ratio = (anxious_count + avoidant_count + disorganized_count) / total
        return max(0.0, 1.0 - insecure_ratio)

    def _generate_summary(
        self, attachment_profiles: Dict[str, AttachmentProfile]
    ) -> Dict[str, Any]:
        """Generate summary statistics."""
        if not attachment_profiles:
            return {
                'total_speakers_analyzed': 0,
                'primary_styles_distribution': {},
            }

        style_counts = defaultdict(int)
        for profile in attachment_profiles.values():
            style_counts[profile.primary_style] += 1

        avg_anxiety = statistics.mean(
            [p.anxiety_about_relationships for p in attachment_profiles.values()]
        ) if attachment_profiles else 0.0

        avg_avoidance = statistics.mean(
            [p.avoidance_of_intimacy for p in attachment_profiles.values()]
        ) if attachment_profiles else 0.0

        # ECR-R Quadrant distribution (P1-003 fix)
        quadrant_counts = defaultdict(int)
        for profile in attachment_profiles.values():
            quadrant_counts[profile.ecr_r_quadrant] += 1

        # Average ECR-R scaled scores
        avg_ecr_r_anxiety_scaled = statistics.mean(
            [p.ecr_r_anxiety_scaled for p in attachment_profiles.values()]
        ) if attachment_profiles else 2.5

        avg_ecr_r_avoidance_scaled = statistics.mean(
            [p.ecr_r_avoidance_scaled for p in attachment_profiles.values()]
        ) if attachment_profiles else 2.5

        avg_quadrant_confidence = statistics.mean(
            [p.ecr_r_quadrant_confidence for p in attachment_profiles.values()]
        ) if attachment_profiles else 0.5

        return {
            'total_speakers_analyzed': len(attachment_profiles),
            'primary_styles_distribution': dict(style_counts),
            'avg_relationship_anxiety': avg_anxiety,
            'avg_intimacy_avoidance': avg_avoidance,
            'secure_attachment_rate': (
                style_counts.get('secure', 0) / len(attachment_profiles)
                if attachment_profiles else 0.0
            ),
            # ECR-R Quadrant Classification (P1-003)
            'ecr_r_quadrant_distribution': dict(quadrant_counts),
            'avg_ecr_r_anxiety_scaled': avg_ecr_r_anxiety_scaled,
            'avg_ecr_r_avoidance_scaled': avg_ecr_r_avoidance_scaled,
            'avg_ecr_r_quadrant_confidence': avg_quadrant_confidence,
            'ecr_r_secure_rate': (
                quadrant_counts.get(ECRRQuadrant.SECURE, 0) / len(attachment_profiles)
                if attachment_profiles else 0.0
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
            result: Output from analyze_attachment_styles()
            messages: Original messages (optional)
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput instance
        """
        from nlp.schemas.adapters import AttachmentStyleAdapter
        return AttachmentStyleAdapter.to_unified(result, messages, processing_time_ms)
