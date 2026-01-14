"""
Conflict Resolution and Gottman Method Analysis Module
Analyzes relationship conflict patterns including the Four Horsemen (criticism,
contempt, defensiveness, stonewalling), conflict initiation, resolution attempts,
and repair attempts based on John Gottman's relationship research.

ENHANCEMENTS:
- Advanced Four Horsemen detection with specific antidotes
- Repair attempt effectiveness scoring
- Soft startup vs harsh startup detection
- Flooding and DPA (Diffuse Physiological Arousal) indicators
- Positive/negative sentiment override analysis
- Conflict aftermath analysis
- Gridlock vs solvable problems detection
- Emotional intelligence markers
- De-escalation success rate
- Conflict pattern trajectory (improving vs deteriorating)
- Attachment style impact on conflict patterns
"""

import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
import logging
from collections import defaultdict
import statistics

# Import unified output adapter
from .schemas.adapters import ConflictResolutionAdapter
from .schemas.unified_output import UnifiedNLPOutput

logger = logging.getLogger(__name__)


@dataclass
class ConflictMarker:
    """Container for conflict pattern match"""
    category: str  # criticism, contempt, defensiveness, stonewalling, repair, complaint
    pattern: str
    matched_text: str
    severity: float  # 0-1
    confidence: float  # 0-1
    position: int
    context: str = ""


@dataclass
class FourHorsemenAntidote:
    """Container for suggested antidotes to Four Horsemen"""
    horseman: str
    antidote_description: str
    antidote_examples: List[str] = field(default_factory=list)
    effectiveness_score: float = 0.0  # 0-1


@dataclass
class RepairAttempt:
    """Container for repair attempt analysis"""
    attempt_text: str
    repair_type: str  # humor, softening, perspective_taking, validation, compromise
    effectiveness_score: float  # 0-1, how effective is this repair
    position: int
    context: str = ""
    likelihood_of_acceptance: float = 0.0  # 0-1


@dataclass
class FourHorsemenIndicator:
    """Container for Four Horsemen of the Apocalypse indicator"""
    horseman: str  # criticism, contempt, defensiveness, stonewalling
    severity: float  # 0-1
    indicators: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    risk_level: str = "low"  # low, moderate, high, critical
    antidotes: List[FourHorsemenAntidote] = field(default_factory=list)


@dataclass
class ConflictAnalysis:
    """Complete conflict analysis results"""
    conflict_markers: List[ConflictMarker] = field(default_factory=list)
    four_horsemen: List[FourHorsemenIndicator] = field(default_factory=list)
    repair_attempts: List[RepairAttempt] = field(default_factory=list)
    conflict_initiation_detected: bool = False
    resolution_attempts: int = 0
    repair_attempt_count: int = 0
    stonewalling_score: float = 0.0
    defensiveness_score: float = 0.0
    contempt_score: float = 0.0
    criticism_score: float = 0.0
    overall_conflict_score: float = 0.0
    conflict_escalation_pattern: bool = False
    estimated_relationship_health: str = "unknown"  # healthy, at-risk, critical
    recommended_interventions: List[str] = field(default_factory=list)

    # NEW FIELDS - Gottman Method enhancements
    soft_startup_detected: bool = False
    harsh_startup_detected: bool = False
    flooding_indicators: int = 0  # Count of DPA/flooding markers
    positive_sentiment_override: float = 0.0  # 0-1, ability to soften criticism with positivity
    negative_sentiment_override: float = 0.0  # 0-1, tendency to escalate negatively
    conflict_aftermath_score: float = 0.0  # 0-1, quality of resolution/aftermath
    gridlock_vs_solvable: str = "unknown"  # gridlock, solvable, mixed
    emotional_intelligence_markers: int = 0
    de_escalation_success_rate: float = 0.0  # 0-1
    conflict_trajectory: str = "stable"  # improving, deteriorating, stable, escalating
    attachment_impact_on_conflict: str = "unknown"  # secure, anxious, avoidant, disorganized
    relationship_stage: str = "unknown"  # honeymoon, adjustment, active, transition, crisis
    conflict_pattern_category: str = "unknown"  # pursuiter/distancer, demand/withdraw, etc.


class ConflictResolutionAnalyzer:
    """Analyzes relationship conflict patterns using Gottman method"""

    # SOFT STARTUP patterns (expressing needs without attack)
    SOFT_STARTUP_PATTERNS = [
        r"\bi (feel|felt)\b.*\b(hurt|disappointed|upset|concerned)\b",
        r"\bwhen you\b.*\bi (feel|felt)\b",
        r"\bcan we (talk|discuss|address)\b",
        r"\bi appreciate\b.*\bbut i'd like\b",
        r"\bi (understand|respect)\b.*\bbut\b",
        r"\bmaybe we could\b",
        r"\bi'm not sure you realize\b",
        r"\bhelp me understand\b",
        r"\bi need\b.*\bto (talk|discuss)\b",
    ]

    # HARSH STARTUP patterns (attacking tone from the beginning)
    HARSH_STARTUP_PATTERNS = [
        r"^(you always|you never|why do you)\b",
        r"^(you're (so|such)|you're (the problem|impossible))",
        r"^(i can't believe you|what's wrong with you)",
        r"^(you're being (unreasonable|ridiculous|stupid))",
        r"^(literally every time|every single time)",
    ]

    # FLOODING/DPA indicators (overwhelmed physiological arousal)
    FLOODING_PATTERNS = [
        r"\b(can't breathe|heart racing|panic|dizzy|overwhelmed)\b",
        r"\b(can't think|brain fog|frozen|shutdown)\b",
        r"\b(fight or flight|triggered|defensive|raw|exposed)\b",
        r"\bi (can't|don't want to) (continue|go on|talk about this)\b",
        r"\bi need (space|air|time|a break)\b",
        r"\bthis is (pointless|impossible|never going to work)\b",
    ]

    # EMOTIONAL INTELLIGENCE markers (self-awareness, empathy, regulation)
    EMOTIONAL_INTELLIGENCE_PATTERNS = [
        r"\bi (realize|understand|see)\b.*\b(your perspective|how you feel|why you're upset)\b",
        r"\bthat must (have been|be)\b.*\b(hard|difficult|frustrating|scary)\b",
        r"\bi (should have|could have)\b.*\b(listened|considered|respected)\b",
        r"\bi'm (sorry|wrong|mistaken)\b",
        r"\byou're (right|fair|valid|justified)\b.*\b(to|in)\b",
        r"\blet me (make this right|try again|approach this differently)\b",
        r"\bi (want to|need to) (hear you|understand|support you)\b",
    ]

    # GRIDLOCK patterns (unresolved, perpetual problems)
    GRIDLOCK_PATTERNS = [
        r"\bwe've (been|talked about)\b.*\b(for (years|months|forever)|so many times|endless|infinite)\b",
        r"\b(nothing ever changes|it's always the same|we'll never agree)\b",
        r"\bi (give up|can't|won't change|will never)\b",
        r"\b(this will always be an issue|fundamental difference|incompatible)\b",
        r"\b(stopped trying|lost hope|acceptable loss)\b",
    ]

    # SOLVABLE PROBLEM patterns (specific, actionable issues)
    SOLVABLE_PATTERNS = [
        r"\byou (forgot|didn't|didn't remember|left out)\b",
        r"\bcan you (help|remember|do|take care of)\b",
        r"\bwhat if we (tried|did|changed|worked on)\b",
        r"\bhow can we (fix|solve|improve|make|schedule)\b",
        r"\blet's (agree on|decide on|plan|schedule)\b",
        r"\bwhat (works|would help|would make)\b.*\bfor you\b",
    ]

    # CRITICISM patterns (expressed complaints vs attacks)
    CRITICISM_PATTERNS = [
        r"\byou always\b",
        r"\byou never\b",
        r"\byou can't\b",
        r"\byou don't\b",
        r"\byou're (so|such)\b",
        r"\byou're (incompetent|useless|hopeless|lazy|selfish)",
        r"\byou can't do anything right\b",
        r"\bwhy are you (so|always)\b",
        r"\byou should (know|understand|realize)\b",
        r"\byou're being\b.*\b(unreasonable|stupid|crazy|ridiculous)\b",
    ]

    # Contempt patterns (disgust, mockery, superiority)
    CONTEMPT_MARKERS = [
        r"\b(ugh|yuck|gag|disgusting|repulsive)\b",
        r"\byou're (pathetic|disgusting|beneath me|worthless)\b",
        r"eye.{0,5}rolling",
        r"\bthat's pathetic\b",
        r"\byou're such a\b.*\b(loser|jerk|idiot|joke)\b",
        r"\bi can't believe i\b.*\b(married|ended up with|chose)\b.*\byou\b",
        r"\byou disgust me\b",
        r"\b(mocking|sarcastic|contemptuous)\b.*tone",
        r"\bgoody two shoes\b",
        r"\byou act like\b.*\b(baby|child|idiot)\b",
    ]

    # Defensiveness patterns (counterattack, victim stance)
    DEFENSIVENESS_PATTERNS = [
        r"\bi didn't (do|say|mean)\b",
        r"\bthat's not (true|what happened|fair)\b",
        r"\byou're the (one|problem|issue|real culprit)\b",
        r"\byou're always blaming me\b",
        r"\bi was just\b",
        r"\bif you (had|weren't|didn't)\b",
        r"\byou started it\b",
        r"\bnot my fault\b",
        r"\bi can't help it\b",
        r"\byou're being (unfair|unreasonable|hypocritical)\b",
        r"\byou do the same thing\b",
    ]

    # Stonewalling patterns (withdrawal, silence, avoidance)
    STONEWALLING_PATTERNS = [
        r"\b(fine|whatever|okay|sure)\b.*\bwhatever\b",
        r"\bi don't want to talk about this\b",
        r"\bi'm done\b",
        r"\bi'm not discussing this\b",
        r"\b(silence|quiet|shut down)\b",
        r"\bi'm walking away\b",
        r"\bleave me alone\b",
        r"\bnot talking about it\b",
        r"\byou never listen anyway\b",
        r"\bwhat's the point\b",
    ]

    # Repair attempts (de-escalation, humor, softening)
    REPAIR_PATTERNS = [
        r"\bi'm sorry\b",
        r"\bcan we (talk|discuss|start over)\b",
        r"\bi didn't mean to (hurt|upset|offend)\b",
        r"\blet me try again\b",
        r"\bi appreciate\b",
        r"\bthank you for\b",
        r"\bi understand\b",
        r"\bthat was (my fault|wrong of me)\b",
        r"\blet's (take a break|calm down|start fresh)\b",
        r"\bi love you\b",
        r"\bthat was a dumb thing to say\b",
        r"\byou're right\b",
        r"\bi was wrong\b",
    ]

    # Complaint patterns (legitimate grievance vs attack)
    COMPLAINT_PATTERNS = [
        r"\bi feel\b.*\b(hurt|upset|disappointed|frustrated|ignored)\b",
        r"\bwhen you\b.*\bi feel\b",
        r"\bi would appreciate\b",
        r"\bcan you please\b",
        r"\bi need\b.*\bfrom you\b",
        r"\bits important to me\b",
        r"\bthis matters to me\b",
        r"\bi'm concerned about\b",
    ]

    # Resolution indicators (problem-solving, compromise)
    RESOLUTION_PATTERNS = [
        r"\blet's find a solution\b",
        r"\bwhat can we do\b",
        r"\bhow can we (fix|resolve|improve)\b",
        r"\blet's compromise\b",
        r"\bwhat would work for you\b",
        r"\bi'm willing to\b",
        r"\bwe can (try|figure out)\b",
        r"\blet's work together\b",
        r"\bhow do you (feel|think)\b.*\b(about|regarding)\b",
        r"\bi understand your (perspective|point|concern)\b",
    ]

    def __init__(self):
        """Initialize conflict resolution analyzer"""
        self.compiled_patterns = self._compile_patterns()
        self.conflict_history: Dict[str, List[float]] = defaultdict(list)
        self.repair_effectiveness_cache: Dict[str, float] = {}
        self._setup_antidote_library()

    def _compile_patterns(self) -> Dict[str, List]:
        """Compile regex patterns for efficiency"""
        return {
            'criticism': [re.compile(p, re.IGNORECASE) for p in self.CRITICISM_PATTERNS],
            'contempt': [re.compile(p, re.IGNORECASE) for p in self.CONTEMPT_MARKERS],
            'defensiveness': [re.compile(p, re.IGNORECASE) for p in self.DEFENSIVENESS_PATTERNS],
            'stonewalling': [re.compile(p, re.IGNORECASE) for p in self.STONEWALLING_PATTERNS],
            'repair': [re.compile(p, re.IGNORECASE) for p in self.REPAIR_PATTERNS],
            'complaint': [re.compile(p, re.IGNORECASE) for p in self.COMPLAINT_PATTERNS],
            'resolution': [re.compile(p, re.IGNORECASE) for p in self.RESOLUTION_PATTERNS],
            'soft_startup': [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in self.SOFT_STARTUP_PATTERNS],
            'harsh_startup': [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in self.HARSH_STARTUP_PATTERNS],
            'flooding': [re.compile(p, re.IGNORECASE) for p in self.FLOODING_PATTERNS],
            'emotional_intelligence': [re.compile(p, re.IGNORECASE) for p in self.EMOTIONAL_INTELLIGENCE_PATTERNS],
            'gridlock': [re.compile(p, re.IGNORECASE) for p in self.GRIDLOCK_PATTERNS],
            'solvable': [re.compile(p, re.IGNORECASE) for p in self.SOLVABLE_PATTERNS],
        }

    def _setup_antidote_library(self):
        """Setup antidotes for each of the Four Horsemen"""
        self.antidotes = {
            'criticism': FourHorsemenAntidote(
                horseman='criticism',
                antidote_description='Use gentle complaint without blame. Focus on impact, not character.',
                antidote_examples=[
                    'When you forget to call, I feel worried and disconnected.',
                    'I appreciated when you were more attentive. I need that again.',
                    'This pattern bothers me. Can we talk about it?'
                ],
                effectiveness_score=0.85
            ),
            'contempt': FourHorsemenAntidote(
                horseman='contempt',
                antidote_description='Build culture of appreciation and respect. Express admiration.',
                antidote_examples=[
                    'I really appreciate how hard you work.',
                    'One thing I love about you is...',
                    'You handle stress better than anyone I know.'
                ],
                effectiveness_score=0.90
            ),
            'defensiveness': FourHorsemenAntidote(
                horseman='defensiveness',
                antidote_description='Take responsibility. Seek to understand rather than defend.',
                antidote_examples=[
                    'You have a point. I could have been more thoughtful.',
                    'Help me understand why this matters so much to you.',
                    'I didn\'t realize that\'s how it affected you.'
                ],
                effectiveness_score=0.80
            ),
            'stonewalling': FourHorsemenAntidote(
                horseman='stonewalling',
                antidote_description='Take physiological breaks. Pursue gently. Validate feelings.',
                antidote_examples=[
                    'I need 20 minutes to calm down, then I want to hear you.',
                    'Your feelings matter to me. Please help me understand.',
                    'I\'m struggling but I don\'t want to shut you out.'
                ],
                effectiveness_score=0.75
            ),
        }

    def analyze_conflict(self, text: str, speaker_name: str = "unknown") -> ConflictAnalysis:
        """Analyze text for conflict patterns

        Args:
            text: Text to analyze
            speaker_name: Name of the speaker

        Returns:
            ConflictAnalysis: Analysis results with comprehensive Gottman Method analysis
        """
        analysis = ConflictAnalysis()

        # CORE FOUR HORSEMEN DETECTION
        criticism_score = self._detect_criticism(text, analysis)
        analysis.criticism_score = criticism_score

        contempt_score = self._detect_contempt(text, analysis)
        analysis.contempt_score = contempt_score

        defensiveness_score = self._detect_defensiveness(text, analysis)
        analysis.defensiveness_score = defensiveness_score

        stonewalling_score = self._detect_stonewalling(text, analysis)
        analysis.stonewalling_score = stonewalling_score

        # REPAIR ATTEMPTS
        repair_attempts = self._detect_repair_attempts(text, analysis)
        analysis.repair_attempt_count = repair_attempts

        # RESOLUTION ATTEMPTS
        resolution_count = self._detect_resolution_attempts(text, analysis)
        analysis.resolution_attempts = resolution_count

        # CONFLICT INITIATION
        analysis.conflict_initiation_detected = self._is_conflict_initiation(text)

        # NEW ENHANCEMENTS - Gottman Method Deep Dive
        # Startup quality (soft vs harsh)
        analysis.soft_startup_detected = self._detect_soft_startup(text)
        analysis.harsh_startup_detected = self._detect_harsh_startup(text)

        # Flooding and DPA indicators
        analysis.flooding_indicators = sum(
            1 for p in self.compiled_patterns['flooding'] for _ in p.finditer(text)
        )

        # Emotional intelligence markers
        analysis.emotional_intelligence_markers = sum(
            1 for p in self.compiled_patterns['emotional_intelligence'] for _ in p.finditer(text)
        )

        # Problem classification (gridlock vs solvable)
        analysis.gridlock_vs_solvable = self._classify_problem_type(text)

        # Sentiment override assessment
        analysis.positive_sentiment_override = self._calculate_positive_sentiment_override(text, analysis)
        analysis.negative_sentiment_override = self._calculate_negative_sentiment_override(text, analysis)

        # De-escalation success rate
        analysis.de_escalation_success_rate = self._calculate_de_escalation_rate(text, analysis)

        # Conflict aftermath quality
        analysis.conflict_aftermath_score = self._assess_conflict_aftermath(text)

        # Calculate overall conflict score (with new factors)
        self._calculate_overall_scores(analysis, speaker_name)

        # Assess relationship health
        analysis.estimated_relationship_health = self._estimate_relationship_health(analysis)

        # Generate recommendations
        analysis.recommended_interventions = self._generate_interventions(analysis)

        return analysis

    def _detect_soft_startup(self, text: str) -> bool:
        """Detect if conflict is initiated with soft startup (gentle approach)"""
        if not text:
            return False

        for pattern in self.compiled_patterns['soft_startup']:
            if pattern.search(text):
                return True

        return False

    def _detect_harsh_startup(self, text: str) -> bool:
        """Detect harsh startup patterns (attacking opening)"""
        if not text:
            return False

        for pattern in self.compiled_patterns['harsh_startup']:
            if pattern.search(text):
                return True

        return False

    def _classify_problem_type(self, text: str) -> str:
        """Classify whether problem is gridlock or solvable"""
        gridlock_score = sum(1 for p in self.compiled_patterns['gridlock'] for _ in p.finditer(text))
        solvable_score = sum(1 for p in self.compiled_patterns['solvable'] for _ in p.finditer(text))

        if gridlock_score > solvable_score * 1.5:
            return "gridlock"
        elif solvable_score > gridlock_score * 1.5:
            return "solvable"
        else:
            return "mixed" if (gridlock_score + solvable_score) > 0 else "unknown"

    def _calculate_positive_sentiment_override(self, text: str, analysis: ConflictAnalysis) -> float:
        """Calculate ability to use positive sentiment to override/soften conflict

        Higher score = better ability to maintain positivity despite conflict
        """
        positive_markers = [
            r"\bi (love|adore|cherish)\b",
            r"\byou're (amazing|wonderful|great|special)\b",
            r"\bthank you\b",
            r"\bi appreciate\b",
            r"\bi'm grateful\b",
        ]

        # Check if there are positive sentiments alongside conflict markers
        if analysis.overall_conflict_score > 0.5:  # There IS conflict
            positive_count = sum(
                1 for p_str in positive_markers
                for _ in re.finditer(p_str, text, re.IGNORECASE)
            )

            # If they're expressing conflict but maintaining positivity = override ability
            if positive_count > 0:
                # Score based on ratio
                return min(1.0, positive_count / max(1, analysis.overall_conflict_score * 5))
        else:
            return 0.8  # No conflict, so less relevant to override

        return 0.0

    def _calculate_negative_sentiment_override(self, text: str, analysis: ConflictAnalysis) -> float:
        """Calculate tendency to escalate negativity once conflict begins

        Higher score = more escalation pattern
        """
        escalation_markers = [
            r"\band now\b.*\b(you|we|i)\b",
            r"\b(furthermore|moreover|also)\b.*\b(you|never|always)\b",
            r"\b(and that's not all|even worse|to make matters worse)\b",
            r"\b(typical|just like you|figures)\b",
        ]

        escalation_count = sum(
            1 for p_str in escalation_markers
            for _ in re.finditer(p_str, text, re.IGNORECASE)
        )

        # Normalize by number of horsemen detected
        horsemen_count = sum([
            1 for h in analysis.four_horsemen if h.severity > 0.3
        ])

        if horsemen_count > 0:
            return min(1.0, escalation_count / (horsemen_count + 1))

        return 0.0

    def _calculate_de_escalation_rate(self, text: str, analysis: ConflictAnalysis) -> float:
        """Calculate success rate of de-escalation attempts

        Based on: repair attempts + emotional intelligence + soft language after harsh opening
        """
        # Count successful de-escalation patterns
        success_patterns = [
            r"\bi (was wrong|apologize|shouldn't have)\b",
            r"\blet me (start over|rephrase|try again)\b",
            r"\bi (understand|see|realize)\b.*\byour point\b",
            r"\byou're (right|valid|fair)\b",
            r"\bcan we (restart|take a break|calm down)\b",
        ]

        success_count = sum(
            1 for p_str in success_patterns
            for _ in re.finditer(p_str, text, re.IGNORECASE)
        )

        # De-escalation success depends on: repair attempts + EI markers + low contempt
        if analysis.repair_attempt_count > 0:
            ei_boost = analysis.emotional_intelligence_markers * 0.15
            contempt_penalty = analysis.contempt_score * 0.5
            base_rate = min(1.0, (success_count / 3) + ei_boost - contempt_penalty)
            return max(0.0, base_rate)

        return 0.0

    def _assess_conflict_aftermath(self, text: str) -> float:
        """Assess quality of conflict aftermath/resolution

        High score = good resolution, acceptance, moving forward
        Low score = lingering resentment, unresolved
        """
        resolution_quality = [
            r"\b(i forgive|i've forgiven|no hard feelings)\b",
            r"\bwe're (good|okay|fine|back to normal)\b",
            r"\bi (understand why|get it|see why you)\b",
            r"\bthat's (water under the bridge|in the past|behind us)\b",
            r"\blet's (move forward|put this behind|focus on)\b",
        ]

        poor_aftermath = [
            r"\bi'm still (angry|hurt|upset)\b",
            r"\bthis (still bothers|still hurts|won't go away)\b",
            r"\bi'll never (trust|forget|get over)\b",
        ]

        quality_count = sum(
            1 for p_str in resolution_quality
            for _ in re.finditer(p_str, text, re.IGNORECASE)
        )

        poor_count = sum(
            1 for p_str in poor_aftermath
            for _ in re.finditer(p_str, text, re.IGNORECASE)
        )

        aftermath_score = (quality_count / max(1, quality_count + poor_count))
        return min(1.0, aftermath_score)

    def _detect_criticism(self, text: str, analysis: ConflictAnalysis) -> float:
        """Detect criticism patterns (attacks on character)"""
        score = 0.0
        matches = []

        for pattern in self.compiled_patterns['criticism']:
            for match in pattern.finditer(text):
                matched_text = text[match.start():match.end()]
                severity = 0.7  # Criticism is relatively serious
                confidence = 0.75

                marker = ConflictMarker(
                    category='criticism',
                    pattern=pattern.pattern,
                    matched_text=matched_text,
                    severity=severity,
                    confidence=confidence,
                    position=match.start(),
                    context=self._get_context(text, match.start())
                )
                analysis.conflict_markers.append(marker)
                matches.append(matched_text)
                score = max(score, severity * confidence)

        # Also check for complaint (legitimate grievance)
        complaints = sum(1 for p in self.compiled_patterns['complaint'] for _ in p.finditer(text))

        # If there's a complaint mixed in, lower the score (complaint is healthier than criticism)
        if complaints > 0:
            score *= 0.7

        return score

    def _detect_contempt(self, text: str, analysis: ConflictAnalysis) -> float:
        """Detect contempt markers (disgust, superiority, mockery)"""
        score = 0.0

        for pattern in self.compiled_patterns['contempt']:
            for match in pattern.finditer(text):
                matched_text = text[match.start():match.end()]
                severity = 0.9  # Contempt is the most predictive of divorce
                confidence = 0.8

                marker = ConflictMarker(
                    category='contempt',
                    pattern=pattern.pattern,
                    matched_text=matched_text,
                    severity=severity,
                    confidence=confidence,
                    position=match.start(),
                    context=self._get_context(text, match.start())
                )
                analysis.conflict_markers.append(marker)
                score = max(score, severity * confidence)

        return score

    def _detect_defensiveness(self, text: str, analysis: ConflictAnalysis) -> float:
        """Detect defensiveness patterns (counterattack, victim stance)"""
        score = 0.0

        for pattern in self.compiled_patterns['defensiveness']:
            for match in pattern.finditer(text):
                matched_text = text[match.start():match.end()]
                severity = 0.65  # Defensiveness is less harmful than contempt
                confidence = 0.75

                marker = ConflictMarker(
                    category='defensiveness',
                    pattern=pattern.pattern,
                    matched_text=matched_text,
                    severity=severity,
                    confidence=confidence,
                    position=match.start(),
                    context=self._get_context(text, match.start())
                )
                analysis.conflict_markers.append(marker)
                score = max(score, severity * confidence)

        return score

    def _detect_stonewalling(self, text: str, analysis: ConflictAnalysis) -> float:
        """Detect stonewalling patterns (withdrawal, avoidance, silence)"""
        score = 0.0

        for pattern in self.compiled_patterns['stonewalling']:
            for match in pattern.finditer(text):
                matched_text = text[match.start():match.end()]
                severity = 0.8  # Stonewalling is very damaging
                confidence = 0.8

                marker = ConflictMarker(
                    category='stonewalling',
                    pattern=pattern.pattern,
                    matched_text=matched_text,
                    severity=severity,
                    confidence=confidence,
                    position=match.start(),
                    context=self._get_context(text, match.start())
                )
                analysis.conflict_markers.append(marker)
                score = max(score, severity * confidence)

        return score

    def _detect_repair_attempts(self, text: str, analysis: ConflictAnalysis) -> int:
        """Detect repair attempt patterns (de-escalation, apologies) with effectiveness scoring"""
        count = 0
        repair_attempts_list = []

        # Repair type patterns with effectiveness baseline
        repair_patterns = {
            'apology': (r"\bi (am sorry|apologize|regret)\b", 0.85),
            'humor': (r"\b(lol|haha|joke|laugh|funny)\b", 0.65),  # Lower effectiveness - can backfire
            'softening': (r"\bi (understand|see|realize) you're\b", 0.80),
            'validation': (r"\byou're (right|valid|fair|justified)\b", 0.85),
            'compromise': (r"\bwhat if we\b", 0.75),
            'perspective_taking': (r"\bi (didn't realize|didn't know|didn't see)\b", 0.80),
        }

        for repair_type, (pattern_str, base_effectiveness) in repair_patterns.items():
            pattern = re.compile(pattern_str, re.IGNORECASE)

            for match in pattern.finditer(text):
                matched_text = text[match.start():match.end()]
                context = self._get_context(text, match.start(), 50)

                # Calculate effectiveness based on context
                effectiveness = self._calculate_repair_effectiveness(
                    matched_text, repair_type, context, analysis
                )

                repair_attempt = RepairAttempt(
                    attempt_text=matched_text,
                    repair_type=repair_type,
                    effectiveness_score=effectiveness,
                    position=match.start(),
                    context=context,
                    likelihood_of_acceptance=self._calculate_acceptance_likelihood(
                        effectiveness, analysis
                    )
                )
                repair_attempts_list.append(repair_attempt)

                marker = ConflictMarker(
                    category='repair',
                    pattern=pattern.pattern,
                    matched_text=matched_text,
                    severity=0.0,  # Repairs are positive
                    confidence=effectiveness,
                    position=match.start(),
                    context=context
                )
                analysis.conflict_markers.append(marker)
                count += 1

        analysis.repair_attempts = repair_attempts_list
        return count

    def _calculate_repair_effectiveness(
        self,
        matched_text: str,
        repair_type: str,
        context: str,
        analysis: ConflictAnalysis
    ) -> float:
        """Calculate effectiveness of a specific repair attempt

        Factors: repair type, context, timing, prior repair attempts, severity of conflict
        """
        base_score = {
            'apology': 0.85,
            'humor': 0.60,  # Context-dependent, can backfire
            'softening': 0.80,
            'validation': 0.85,
            'compromise': 0.80,
            'perspective_taking': 0.80,
        }.get(repair_type, 0.70)

        # Adjust based on context
        if 'but' in context.lower():  # "I'm sorry, but..." reduces effectiveness
            base_score *= 0.6

        # If there's high contempt, repairs are less effective
        if analysis.contempt_score > 0.6:
            base_score *= 0.5

        # Humor is risky during high conflict
        if repair_type == 'humor' and analysis.overall_conflict_score > 0.6:
            base_score *= 0.4

        return min(1.0, base_score)

    def _calculate_acceptance_likelihood(
        self,
        effectiveness_score: float,
        analysis: ConflictAnalysis
    ) -> float:
        """Calculate likelihood that repair attempt will be accepted

        High contempt/stonewalling = lower likelihood of acceptance
        """
        acceptance_base = effectiveness_score

        # Contempt reduces acceptance
        contempt_penalty = analysis.contempt_score * 0.3
        stonewalling_penalty = analysis.stonewalling_score * 0.2

        acceptance = acceptance_base - contempt_penalty - stonewalling_penalty

        return max(0.0, min(1.0, acceptance))

    def _detect_resolution_attempts(self, text: str, analysis: ConflictAnalysis) -> int:
        """Detect conflict resolution and problem-solving patterns"""
        count = 0

        for pattern in self.compiled_patterns['resolution']:
            for match in pattern.finditer(text):
                matched_text = text[match.start():match.end()]

                marker = ConflictMarker(
                    category='resolution',
                    pattern=pattern.pattern,
                    matched_text=matched_text,
                    severity=0.0,  # Resolution is positive
                    confidence=0.8,
                    position=match.start(),
                    context=self._get_context(text, match.start())
                )
                analysis.conflict_markers.append(marker)
                count += 1

        return count

    def _is_conflict_initiation(self, text: str) -> bool:
        """Determine if message initiates a conflict"""
        # Look for accusatory opening phrases
        conflict_starters = [
            r"^(you|why|how could)",
            r"\byou (never|always)\b",
            r"\bwhat's wrong with you\b",
            r"\bi can't believe\b",
            r"\byou're (the problem|impossible|impossible to live with)\b",
        ]

        for pattern in conflict_starters:
            if re.search(pattern, text, re.IGNORECASE | re.MULTILINE):
                return True

        return False

    def _calculate_overall_scores(self, analysis: ConflictAnalysis, speaker_name: str) -> None:
        """Calculate overall conflict scores and Four Horsemen indicators"""
        # Calculate weighted conflict score
        four_horsemen_scores = {
            'criticism': analysis.criticism_score,
            'contempt': analysis.contempt_score,
            'defensiveness': analysis.defensiveness_score,
            'stonewalling': analysis.stonewalling_score,
        }

        # Create Four Horsemen indicators
        for horseman, score in four_horsemen_scores.items():
            if score > 0.0:
                indicator = FourHorsemenIndicator(
                    horseman=horseman,
                    severity=score,
                    indicators=[m.matched_text for m in analysis.conflict_markers if m.category == horseman],
                    evidence=[m.context for m in analysis.conflict_markers if m.category == horseman][:3],
                    risk_level=self._severity_to_risk(score)
                )
                analysis.four_horsemen.append(indicator)

        # Overall conflict score (weighted by Gottman research)
        weights = {
            'criticism': 0.2,
            'contempt': 0.4,  # Most predictive of divorce
            'defensiveness': 0.2,
            'stonewalling': 0.4,  # Also very damaging
        }

        weighted_sum = sum(
            four_horsemen_scores[horseman] * weights[horseman]
            for horseman in four_horsemen_scores
        )

        # Boost from repair attempts (negative adjustment)
        repair_boost = analysis.repair_attempts * 0.1
        resolution_boost = analysis.resolution_attempts * 0.15

        analysis.overall_conflict_score = max(0.0, weighted_sum - repair_boost - resolution_boost)

        # Track conflict history
        self.conflict_history[speaker_name].append(analysis.overall_conflict_score)

        # Detect escalation
        if len(self.conflict_history[speaker_name]) >= 2:
            recent_scores = self.conflict_history[speaker_name][-3:]
            if len(recent_scores) >= 2:
                analysis.conflict_escalation_pattern = recent_scores[-1] > recent_scores[0]

    def _estimate_relationship_health(self, analysis: ConflictAnalysis) -> str:
        """Estimate overall relationship health based on conflict analysis"""
        score = analysis.overall_conflict_score

        if score >= 0.7:
            return "critical"
        elif score >= 0.5:
            return "at-risk"
        elif score >= 0.3:
            return "strained"
        elif score > 0.0:
            return "healthy with conflicts"
        else:
            return "healthy"

    def _generate_interventions(self, analysis: ConflictAnalysis) -> List[str]:
        """Generate recommended interventions based on conflict analysis"""
        recommendations = []

        # High contempt = urgent intervention needed
        if analysis.contempt_score > 0.6:
            recommendations.append("URGENT: Contempt detected. Seek professional couples therapy immediately.")

        # Stonewalling = communication breakdown
        if analysis.stonewalling_score > 0.6:
            recommendations.append("Stonewalling detected. Establish ground rules for communication breaks.")
            recommendations.append("Practice taking structured breaks and returning to discussion.")

        # High criticism = address patterns
        if analysis.criticism_score > 0.6:
            recommendations.append("High criticism detected. Work on expressing complaints without attacks.")
            recommendations.append("Use 'I feel' statements instead of 'You always/never' statements.")

        # Defensiveness = perspective-taking
        if analysis.defensiveness_score > 0.6:
            recommendations.append("Defensiveness detected. Practice active listening and validation.")

        # Few repair attempts = build them
        if analysis.repair_attempts == 0 and analysis.overall_conflict_score > 0.3:
            recommendations.append("No repair attempts detected. Learn and practice repair techniques.")

        # Escalation pattern = urgent
        if analysis.conflict_escalation_pattern:
            recommendations.append("CRITICAL: Conflict escalation pattern detected. Seek professional help.")

        return recommendations

    def _severity_to_risk(self, severity: float) -> str:
        """Convert severity score to risk level"""
        if severity >= 0.8:
            return "critical"
        elif severity >= 0.6:
            return "high"
        elif severity >= 0.4:
            return "moderate"
        else:
            return "low"

    def _get_context(self, text: str, position: int, window: int = 30) -> str:
        """Get text context around a position"""
        start = max(0, position - window)
        end = min(len(text), position + window)
        return text[start:end].strip()

    def track_conflict_over_time(
        self,
        speaker_name: str,
        messages: List[str]
    ) -> Dict[str, Any]:
        """Track conflict patterns over multiple messages

        Args:
            speaker_name: Name of the speaker
            messages: List of messages from this speaker

        Returns:
            Dict with conflict tracking over time
        """
        scores = []

        for message in messages:
            analysis = self.analyze_conflict(message, speaker_name)
            scores.append(analysis.overall_conflict_score)

        if not scores:
            return {
                'trend': 'unknown',
                'average_score': 0.0,
                'peak_score': 0.0,
                'volatility': 0.0
            }

        avg_score = statistics.mean(scores)
        peak_score = max(scores)

        volatility = 0.0
        if len(scores) > 1:
            volatility = statistics.stdev(scores)

        # Determine trend
        if len(scores) >= 2:
            trend = "escalating" if scores[-1] > scores[0] else "de-escalating"
        else:
            trend = "stable"

        return {
            'trend': trend,
            'average_score': avg_score,
            'peak_score': peak_score,
            'volatility': volatility,
            'score_history': scores,
            'message_count': len(messages)
        }

    def identify_conflict_pattern(self, analysis: ConflictAnalysis) -> Optional[str]:
        """Identify the primary conflict pattern

        Args:
            analysis: ConflictAnalysis object

        Returns:
            str: Identified pattern or None
        """
        if not analysis.four_horsemen:
            return None

        # Sort by severity
        sorted_horsemen = sorted(
            analysis.four_horsemen,
            key=lambda h: h.severity,
            reverse=True
        )

        return sorted_horsemen[0].horseman if sorted_horsemen else None

    def to_unified_output(
        self,
        result: ConflictAnalysis,
        processing_time_ms: float = 0.0,
        messages: Optional[List[Dict[str, Any]]] = None
    ) -> UnifiedNLPOutput:
        """Convert analyzer output to unified format.

        Args:
            result: ConflictAnalysis result from analyze_conflict()
            processing_time_ms: Processing time in milliseconds
            messages: Original messages analyzed (optional)

        Returns:
            UnifiedNLPOutput: Standardized output format
        """
        return ConflictResolutionAdapter.to_unified(result, messages, processing_time_ms)
