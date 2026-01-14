"""
Reciprocity and Balanced Relationship Analysis Module
Analyzes balance in question asking, emotional support exchange, self-disclosure,
interest reciprocation, and effort matching in relationships.

ENHANCEMENTS:
- Emotional labor distribution analysis
- Invisible labor imbalances detection
- Appreciation/gratitude reciprocity tracking
- Effort matching by domain (emotional, practical, financial)
- Weaponized incompetence pattern detection
- Support-seeking vs support-giving ratio
- Vulnerability reciprocity tracking
- One-sided emotional investment detection
- Relational equity scoring
- Exploitation risk assessment
- Cross-domain imbalance analysis
"""

import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
import logging
from collections import defaultdict
import statistics

# Import unified output adapter
from .schemas.adapters import ReciprocityAdapter
from .schemas.unified_output import UnifiedNLPOutput

logger = logging.getLogger(__name__)


@dataclass
class ReciprocityMetric:
    """Container for reciprocity analysis"""
    metric_type: str  # questions, support, disclosure, interest, effort
    participant_a_score: float
    participant_b_score: float
    imbalance_ratio: float  # >1 = A dominates, <1 = B dominates, 1.0 = balanced
    balance_level: str  # balanced, slightly_imbalanced, imbalanced, severely_imbalanced
    examples_a: List[str] = field(default_factory=list)
    examples_b: List[str] = field(default_factory=list)


@dataclass
class EmotionalLaborAnalysis:
    """Analysis of emotional labor distribution"""
    participant_a_emotional_labor: float  # How much is A doing?
    participant_b_emotional_labor: float  # How much is B doing?
    imbalance_severity: str  # balanced, slight, moderate, severe
    emotional_labor_ratio: float  # A's share / total
    invisible_labor_indicators: int  # Count of invisible/unappreciated labor
    exhaustion_indicators: int  # Count of burnout/exhaustion markers


@dataclass
class ReciprocityAnalysis:
    """Complete reciprocity analysis results"""
    conversation_turn_taking: float = 0.0  # 0-1, how balanced the conversation is
    question_reciprocity: float = 0.0  # 0-1, balanced question asking
    support_exchange_balance: float = 0.0  # 0-1, emotional support balance
    self_disclosure_balance: float = 0.0  # 0-1, sharing of personal info
    interest_reciprocation: float = 0.0  # 0-1, mutual interest
    effort_matching: float = 0.0  # 0-1, effort balance
    conversation_initiation_ratio: float = 0.0  # A's initiations / total
    response_quality_match: float = 0.0  # 0-1, response depth matching
    metrics: List[ReciprocityMetric] = field(default_factory=list)
    overall_reciprocity_score: float = 0.0  # 0-1, overall balance
    reciprocity_health: str = "unknown"  # healthy, imbalanced, severely_imbalanced
    dominant_participant: Optional[str] = None
    imbalance_type: str = ""  # "over-giving", "under-giving", "balanced"
    relationship_risk: float = 0.0  # 0-1, risk from imbalance

    # NEW FIELDS - Relationship science enhancements
    emotional_labor_analysis: Optional[EmotionalLaborAnalysis] = None
    appreciation_reciprocity: float = 0.0  # 0-1, mutual acknowledgment of contributions
    vulnerability_reciprocity: float = 0.0  # 0-1, mutual sharing of weaknesses
    support_seeking_vs_giving_ratio: Tuple[float, float] = (0.0, 0.0)  # (A_ratio, B_ratio)
    one_sided_investment: bool = False  # Is emotional investment unbalanced?
    relational_equity_score: float = 0.0  # Overall fairness/equity in relationship
    weaponized_incompetence_risk: float = 0.0  # 0-1, likelihood of deliberate incompetence
    exploitation_risk: float = 0.0  # 0-1, risk that one person is being exploited
    domain_imbalance_analysis: Dict[str, float] = field(default_factory=dict)  # emotional, practical, financial
    burnout_risk_score: float = 0.0  # 0-1, likelihood of relationship burnout
    power_dynamic_assessment: str = "unknown"  # equal, tilted_toward_a, tilted_toward_b
    compassion_fatigue_indicators: int = 0  # Count of caregiver burnout markers


class ReciprocityAnalyzer:
    """Analyzes reciprocity and balance in relationships with relationship science integration"""

    # APPRECIATION/GRATITUDE patterns
    APPRECIATION_PATTERNS = [
        r"\bthank you (for|so much)\b",
        r"\bi appreciate\b",
        r"\bi'm grateful\b",
        r"\bi'm so lucky\b",
        r"\byou're (wonderful|amazing|the best)\b",
        r"\bwhat would i do without you\b",
        r"\byou make (my life|me|everything)\b.*\b(better|meaningful)\b",
    ]

    # INVISIBLE LABOR markers (work that goes unnoticed/unappreciated)
    INVISIBLE_LABOR_PATTERNS = [
        r"\bi (planned|organized|arranged|scheduled|remembered)\b",
        r"\bi (made|cooked|cleaned|washed|did the laundry)\b",
        r"\bi (took care of|looked after|handled)\b",
        r"\bi (keep track of|remember|remind)\b",
        r"\bnobody (notices|appreciates|thanks|sees)\b",
        r"\bi do everything and\b.*\b(no credit|not appreciated|not noticed)\b",
        r"\ball the (thinking|planning|organizing)\b.*\bfall(s| on) me\b",
    ]

    # WEAPONIZED INCOMPETENCE markers (strategic inability to avoid tasks)
    WEAPONIZED_INCOMPETENCE_PATTERNS = [
        r"\byou're better at\b",
        r"\bi can't do it (as|like)\b.*\byou\b",
        r"\bwhy bother, you'll just\b",
        r"\bi don't know how to\b.*\b(and you do)\b",
        r"\byou always (do it better|handle it|take over)\b",
        r"\bif i do it, you'll just (redo|fix|complain)\b",
    ]

    # VULNERABILITY PATTERNS (willingness to share weaknesses/fears)
    VULNERABILITY_PATTERNS = [
        r"\bi'm (scared|afraid|worried|anxious)\b",
        r"\bi (struggle|fail|can't|don't know)\b",
        r"\bi (need|depend on|rely on)\b",
        r"\bi'm (insecure|inadequate|not enough)\b",
        r"\bmy (weakness|fear|shame|secret|insecurity)\b",
        r"\bi (admit|confess|tell you)\b.*\b(shame|fear|weakness)\b",
    ]

    # EMOTIONAL EXHAUSTION/BURNOUT patterns
    BURNOUT_PATTERNS = [
        r"\bi'm (exhausted|drained|burned out|depleted|tired)\b",
        r"\bi (can't take|can't handle|can't do) (this|it|anymore)\b",
        r"\bi have nothing (left|more) to give\b",
        r"\bthis is (killing|destroying|breaking)\b.*\bme\b",
        r"\bi (give and give|pour myself|sacrifice)\b.*\b(and get nothing|for what)\b",
        r"\bi need a break from\b",
        r"\bcompassion fatigue\b",
    ]

    # EXPLOITATION/MANIPULATION markers
    EXPLOITATION_PATTERNS = [
        r"\byou only (call|reach out|want)\b.*\b(when|if)\b.*\b(need|want|trouble)\b",
        r"\bwhen do you ever ask about\b",
        r"\byou only think of (yourself|your needs|what you want)\b",
        r"\bi (always|only) (give|listen|help)\b.*\byou\b",
        r"\bi'm just a (tool|means|resource)\b",
    ]

    # Question patterns
    QUESTION_PATTERNS = [
        r"\b(what|where|when|why|how|who|which)\b.*\?",
        r"\bdo you\b.*\?",
        r"\bdid you\b.*\?",
        r"\bare you\b.*\?",
        r"\bwere you\b.*\?",
        r"\bhave you\b.*\?",
        r"\bcan you\b.*\?",
        r"\bwould you\b.*\?",
        r"\bcould you\b.*\?",
        r"\bwhat do you think\b",
        r"\bhow do you feel\b",
    ]

    # Emotional support patterns
    SUPPORT_GIVEN_PATTERNS = [
        r"\bi'm here for you\b",
        r"\bi understand\b",
        r"\bthat (must|sounds)\b.*\b(hard|difficult|painful|scary)\b",
        r"\bi'm sorry (you|that)\b",
        r"\byou can (do|handle|get through)\b.*\bthis\b",
        r"\bi believe in you\b",
        r"\byou're (strong|capable|resilient)\b",
        r"\blet me help\b",
        r"\byou're not alone\b",
        r"\bthis isn't your fault\b",
        r"\bi care about you\b",
        r"\byou deserve\b",
    ]

    SUPPORT_SEEKING_PATTERNS = [
        r"\bi (need|could use|want)\b.*\b(help|support|advice)\b",
        r"\bi'm (struggling|overwhelmed|stressed)\b",
        r"\bcan you (help|advise|listen)\b",
        r"\bi don't know what to do\b",
        r"\bwhat would you do\b",
        r"\bhow would you handle\b",
        r"\bcan i talk to you\b",
        r"\bi'm (scared|worried|anxious)\b",
        r"\bam i (overreacting|being reasonable)\b",
    ]

    # Self-disclosure patterns (personal information sharing)
    DISCLOSURE_PATTERNS = [
        r"\bi (feel|felt|am)\b",
        r"\bi (did|was|have been)\b",
        r"\bwhen i\b",
        r"\bmy (family|parents|childhood)\b",
        r"\bi (struggled|suffered|went through)\b",
        r"\bmy (dream|goal|fear|secret)\b",
        r"\bi (believe|think|value)\b",
        r"\bthis matters to me\b",
        r"\bmy insecurity\b",
        r"\bmy weakness\b",
        r"\bi (admitted|confessed|revealed)\b",
    ]

    # Interest reciprocation patterns
    INTEREST_PATTERNS = [
        r"\bthat (sounds|seems)\b.*\b(interesting|amazing|cool|fun)\b",
        r"\btell me (more|about|everything)\b",
        r"\bi want to know\b",
        r"\bwhat (happened|happens)\b.*\bnext\b",
        r"\bthat's (impressive|awesome|incredible)\b",
        r"\bi'd (love|like) to (hear|know|learn)\b",
        r"\byou're so (interesting|fascinating|talented)\b",
        r"\bhow did that make you feel\b",
        r"\bwhat was that like\b",
        r"\bfollow up on\b",
    ]

    # Effort patterns
    EFFORT_PATTERNS = [
        r"\bi (spent|took|made)\b.*\btime\b",
        r"\bi (went|traveled|drove)\b",
        r"\bi (prepared|planned|organized)\b",
        r"\bi (sacrificed|gave up)\b",
        r"\bi (worked hard|put in effort)\b",
        r"\bi (thought|researched|looked into)\b.*\bfor you\b",
        r"\bi (asked|suggested|recommended)\b",
        r"\bi (learned|studied)\b.*\b(for you|because of you)\b",
        r"\bi (invested|dedicated|committed)\b",
    ]

    # Conversational turn patterns
    OPENING_PATTERNS = [
        r"^(hey|hi|hello|so|anyway|by the way|speaking of)",
        r"^(i (want|need|have to) tell you)",
        r"^(guess what)",
    ]

    def __init__(self):
        """Initialize reciprocity analyzer"""
        self.compiled_patterns = self._compile_patterns()
        self.conversation_history: Dict[str, List[str]] = defaultdict(list)
        self.equity_tracking: Dict[str, Dict[str, float]] = defaultdict(dict)

    def _compile_patterns(self) -> Dict[str, List]:
        """Compile regex patterns for efficiency"""
        return {
            'questions': [re.compile(p, re.IGNORECASE) for p in self.QUESTION_PATTERNS],
            'support_given': [re.compile(p, re.IGNORECASE) for p in self.SUPPORT_GIVEN_PATTERNS],
            'support_seeking': [re.compile(p, re.IGNORECASE) for p in self.SUPPORT_SEEKING_PATTERNS],
            'disclosure': [re.compile(p, re.IGNORECASE) for p in self.DISCLOSURE_PATTERNS],
            'interest': [re.compile(p, re.IGNORECASE) for p in self.INTEREST_PATTERNS],
            'effort': [re.compile(p, re.IGNORECASE) for p in self.EFFORT_PATTERNS],
            'opening': [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in self.OPENING_PATTERNS],
            'appreciation': [re.compile(p, re.IGNORECASE) for p in self.APPRECIATION_PATTERNS],
            'invisible_labor': [re.compile(p, re.IGNORECASE) for p in self.INVISIBLE_LABOR_PATTERNS],
            'weaponized_incompetence': [re.compile(p, re.IGNORECASE) for p in self.WEAPONIZED_INCOMPETENCE_PATTERNS],
            'vulnerability': [re.compile(p, re.IGNORECASE) for p in self.VULNERABILITY_PATTERNS],
            'burnout': [re.compile(p, re.IGNORECASE) for p in self.BURNOUT_PATTERNS],
            'exploitation': [re.compile(p, re.IGNORECASE) for p in self.EXPLOITATION_PATTERNS],
        }

    def analyze_reciprocity(
        self,
        messages_participant_a: List[str],
        messages_participant_b: List[str],
        participant_a_name: str = "Participant A",
        participant_b_name: str = "Participant B"
    ) -> ReciprocityAnalysis:
        """Analyze reciprocity between two participants

        Args:
            messages_participant_a: Messages from participant A
            messages_participant_b: Messages from participant B
            participant_a_name: Name of participant A
            participant_b_name: Name of participant B

        Returns:
            ReciprocityAnalysis: Complete analysis
        """
        analysis = ReciprocityAnalysis()

        # Combine messages for overall conversation analysis
        all_messages_a = "\n".join(messages_participant_a)
        all_messages_b = "\n".join(messages_participant_b)

        # Question reciprocity
        questions_a = self._count_pattern_matches(all_messages_a, 'questions')
        questions_b = self._count_pattern_matches(all_messages_b, 'questions')
        q_metric = self._calculate_reciprocity_metric(
            questions_a, questions_b,
            participant_a_name, participant_b_name,
            'questions'
        )
        analysis.metrics.append(q_metric)
        analysis.question_reciprocity = q_metric.balance_level == 'balanced' and 1.0 or 0.5

        # Support exchange balance
        support_given_a = self._count_pattern_matches(all_messages_a, 'support_given')
        support_seeking_a = self._count_pattern_matches(all_messages_a, 'support_seeking')
        support_given_b = self._count_pattern_matches(all_messages_b, 'support_given')
        support_seeking_b = self._count_pattern_matches(all_messages_b, 'support_seeking')

        support_metric = self._calculate_support_balance(
            support_given_a, support_seeking_a,
            support_given_b, support_seeking_b,
            participant_a_name, participant_b_name
        )
        analysis.metrics.append(support_metric)
        analysis.support_exchange_balance = 1.0 - abs(support_given_a - support_given_b) / \
                                            max(1, (support_given_a + support_given_b))

        # Self-disclosure balance
        disclosure_a = self._count_pattern_matches(all_messages_a, 'disclosure')
        disclosure_b = self._count_pattern_matches(all_messages_b, 'disclosure')
        disclosure_metric = self._calculate_reciprocity_metric(
            disclosure_a, disclosure_b,
            participant_a_name, participant_b_name,
            'disclosure'
        )
        analysis.metrics.append(disclosure_metric)
        analysis.self_disclosure_balance = disclosure_metric.imbalance_ratio

        # Interest reciprocation
        interest_a = self._count_pattern_matches(all_messages_a, 'interest')
        interest_b = self._count_pattern_matches(all_messages_b, 'interest')
        interest_metric = self._calculate_reciprocity_metric(
            interest_a, interest_b,
            participant_a_name, participant_b_name,
            'interest'
        )
        analysis.metrics.append(interest_metric)
        analysis.interest_reciprocation = 1.0 if interest_metric.balance_level == 'balanced' else 0.5

        # Effort matching
        effort_a = self._count_pattern_matches(all_messages_a, 'effort')
        effort_b = self._count_pattern_matches(all_messages_b, 'effort')
        effort_metric = self._calculate_reciprocity_metric(
            effort_a, effort_b,
            participant_a_name, participant_b_name,
            'effort'
        )
        analysis.metrics.append(effort_metric)
        analysis.effort_matching = 1.0 if effort_metric.balance_level == 'balanced' else 0.5

        # Conversation initiation ratio
        opening_a = sum(1 for msg in messages_participant_a if self._matches_any_pattern(msg, 'opening'))
        opening_b = sum(1 for msg in messages_participant_b if self._matches_any_pattern(msg, 'opening'))
        total_initiatives = opening_a + opening_b

        if total_initiatives > 0:
            analysis.conversation_initiation_ratio = opening_a / total_initiatives
        else:
            analysis.conversation_initiation_ratio = 0.5  # Equal if no clear initiations

        # Response quality assessment
        analysis.response_quality_match = self._assess_response_quality(
            messages_participant_a,
            messages_participant_b
        )

        # Calculate overall reciprocity score
        scores = [
            analysis.question_reciprocity,
            analysis.support_exchange_balance,
            analysis.self_disclosure_balance,
            analysis.interest_reciprocation,
            analysis.effort_matching,
            analysis.response_quality_match,
        ]

        analysis.overall_reciprocity_score = statistics.mean([s for s in scores if s > 0])

        # Determine reciprocity health
        analysis.reciprocity_health = self._assess_reciprocity_health(analysis)

        # Identify dominant participant
        if analysis.conversation_initiation_ratio > 0.6:
            analysis.dominant_participant = participant_a_name
        elif analysis.conversation_initiation_ratio < 0.4:
            analysis.dominant_participant = participant_b_name

        # Determine imbalance type
        analysis.imbalance_type = self._determine_imbalance_type(analysis)

        # Calculate relationship risk
        if analysis.reciprocity_health == "severely_imbalanced":
            analysis.relationship_risk = 0.8
        elif analysis.reciprocity_health == "imbalanced":
            analysis.relationship_risk = 0.5
        elif analysis.reciprocity_health == "slightly_imbalanced":
            analysis.relationship_risk = 0.2
        else:
            analysis.relationship_risk = 0.0

        # NEW ENHANCEMENTS - Relationship science deep dive

        # Emotional labor analysis
        analysis.emotional_labor_analysis = self._analyze_emotional_labor(
            all_messages_a, all_messages_b,
            participant_a_name, participant_b_name
        )

        # Appreciation reciprocity
        appreciation_a = self._count_pattern_matches(all_messages_a, 'appreciation')
        appreciation_b = self._count_pattern_matches(all_messages_b, 'appreciation')
        analysis.appreciation_reciprocity = self._calculate_reciprocity_balance(appreciation_a, appreciation_b)

        # Vulnerability reciprocity
        vulnerability_a = self._count_pattern_matches(all_messages_a, 'vulnerability')
        vulnerability_b = self._count_pattern_matches(all_messages_b, 'vulnerability')
        analysis.vulnerability_reciprocity = self._calculate_reciprocity_balance(vulnerability_a, vulnerability_b)

        # Support-seeking vs giving ratio
        total_support_a = support_given_a + support_seeking_a
        total_support_b = support_given_b + support_seeking_b
        analysis.support_seeking_vs_giving_ratio = (
            support_seeking_a / max(1, total_support_a),
            support_seeking_b / max(1, total_support_b)
        )

        # One-sided investment detection
        analysis.one_sided_investment = self._detect_one_sided_investment(
            support_given_a, support_seeking_a,
            support_given_b, support_seeking_b,
            vulnerability_a, vulnerability_b
        )

        # Relational equity scoring
        analysis.relational_equity_score = self._calculate_relational_equity(analysis)

        # Weaponized incompetence risk assessment
        incompetence_a = self._count_pattern_matches(all_messages_a, 'weaponized_incompetence')
        incompetence_b = self._count_pattern_matches(all_messages_b, 'weaponized_incompetence')
        analysis.weaponized_incompetence_risk = self._assess_weaponized_incompetence(
            incompetence_a, incompetence_b,
            analysis.conversation_initiation_ratio
        )

        # Exploitation risk assessment
        exploitation_a = self._count_pattern_matches(all_messages_a, 'exploitation')
        exploitation_b = self._count_pattern_matches(all_messages_b, 'exploitation')
        analysis.exploitation_risk = self._assess_exploitation_risk(
            exploitation_a, exploitation_b,
            analysis.overall_reciprocity_score,
            analysis.relationship_risk
        )

        # Domain-specific imbalance analysis
        analysis.domain_imbalance_analysis = self._analyze_domain_imbalances(
            all_messages_a, all_messages_b
        )

        # Burnout risk assessment
        burnout_a = self._count_pattern_matches(all_messages_a, 'burnout')
        burnout_b = self._count_pattern_matches(all_messages_b, 'burnout')
        analysis.burnout_risk_score = self._assess_burnout_risk(
            burnout_a, burnout_b,
            analysis.emotional_labor_analysis
        )

        # Compassion fatigue indicators
        analysis.compassion_fatigue_indicators = burnout_a + burnout_b

        # Power dynamic assessment
        analysis.power_dynamic_assessment = self._assess_power_dynamics(
            analysis.overall_reciprocity_score,
            analysis.conversation_initiation_ratio,
            analysis.one_sided_investment
        )

        return analysis

    def _analyze_emotional_labor(
        self,
        text_a: str,
        text_b: str,
        participant_a: str,
        participant_b: str
    ) -> EmotionalLaborAnalysis:
        """Analyze emotional labor distribution between participants"""
        labor_a = self._count_pattern_matches(text_a, 'invisible_labor')
        labor_b = self._count_pattern_matches(text_b, 'invisible_labor')
        burnout_a = self._count_pattern_matches(text_a, 'burnout')
        burnout_b = self._count_pattern_matches(text_b, 'burnout')

        total_labor = labor_a + labor_b
        ratio = labor_a / max(1, total_labor)

        if total_labor == 0:
            imbalance = "balanced"
        elif abs(ratio - 0.5) < 0.15:
            imbalance = "balanced"
        elif abs(ratio - 0.5) < 0.3:
            imbalance = "slight"
        elif abs(ratio - 0.5) < 0.4:
            imbalance = "moderate"
        else:
            imbalance = "severe"

        return EmotionalLaborAnalysis(
            participant_a_emotional_labor=float(labor_a),
            participant_b_emotional_labor=float(labor_b),
            imbalance_severity=imbalance,
            emotional_labor_ratio=ratio,
            invisible_labor_indicators=labor_a + labor_b,
            exhaustion_indicators=burnout_a + burnout_b
        )

    def _calculate_reciprocity_balance(self, count_a: int, count_b: int) -> float:
        """Calculate balance between two counts (0-1, where 1.0 is perfect balance)"""
        if count_a + count_b == 0:
            return 0.5

        ratio = min(count_a, count_b) / max(count_a, count_b) if max(count_a, count_b) > 0 else 0
        return min(1.0, ratio)

    def _detect_one_sided_investment(
        self,
        given_a: int,
        seeking_a: int,
        given_b: int,
        seeking_b: int,
        vulnerability_a: int,
        vulnerability_b: int
    ) -> bool:
        """Detect if one person is investing more emotionally than the other"""
        # Total emotional investment (support given + vulnerability)
        investment_a = given_a + vulnerability_a
        investment_b = given_b + vulnerability_b

        # Check if one person is significantly over-invested
        if investment_a > 0 and investment_b > 0:
            ratio = max(investment_a, investment_b) / min(investment_a, investment_b)
            return ratio > 2.0  # 2x difference = significant one-sidedness

        return False

    def _calculate_relational_equity(self, analysis: ReciprocityAnalysis) -> float:
        """Calculate overall relational equity (fairness) score

        Combines: question balance, support balance, disclosure balance, appreciation
        """
        equity_factors = []

        # Add main reciprocity metrics
        for metric in analysis.metrics:
            if metric.balance_level == "balanced":
                equity_factors.append(1.0)
            elif metric.balance_level == "slightly_imbalanced":
                equity_factors.append(0.7)
            elif metric.balance_level == "imbalanced":
                equity_factors.append(0.4)
            else:
                equity_factors.append(0.1)

        # Add appreciation factor
        equity_factors.append(analysis.appreciation_reciprocity)

        # Add vulnerability factor
        equity_factors.append(analysis.vulnerability_reciprocity)

        # Subtract for one-sided investment
        if analysis.one_sided_investment:
            equity_factors.append(0.2)

        if equity_factors:
            return statistics.mean(equity_factors)
        return 0.5

    def _assess_weaponized_incompetence(
        self,
        incompetence_a: int,
        incompetence_b: int,
        initiation_ratio: float
    ) -> float:
        """Assess likelihood of weaponized incompetence (strategic inability)

        Higher score = higher risk of deliberate incompetence being used as control
        """
        # If one person mentions "you're better" or "I can't do it like you" patterns
        max_incompetence = max(incompetence_a, incompetence_b)

        if max_incompetence == 0:
            return 0.0

        # If mentioned frequently AND person doesn't initiate conversation much
        # = suggests avoidance/delegation pattern
        if initiation_ratio < 0.3 or initiation_ratio > 0.7:
            # Very one-sided initiation + incompetence claims = higher risk
            return min(1.0, (max_incompetence / 3) * 0.8)

        return min(1.0, max_incompetence / 5)

    def _assess_exploitation_risk(
        self,
        exploitation_a: int,
        exploitation_b: int,
        overall_reciprocity: float,
        relationship_risk: float
    ) -> float:
        """Assess risk of exploitation in relationship

        Combines explicit exploitation language + low reciprocity + high risk
        """
        exploitation_mentions = max(exploitation_a, exploitation_b)

        if exploitation_mentions == 0:
            # No explicit mentions, but check other factors
            return relationship_risk * 0.5

        # Explicit exploitation language found
        # Risk increases if also low reciprocity
        base_risk = min(1.0, exploitation_mentions / 2)
        reciprocity_penalty = (1.0 - overall_reciprocity) * 0.3

        return min(1.0, base_risk + reciprocity_penalty)

    def _analyze_domain_imbalances(self, text_a: str, text_b: str) -> Dict[str, float]:
        """Analyze imbalances in specific domains: emotional, practical, financial"""
        # Emotional domain: support, vulnerability
        emotional_a = self._count_pattern_matches(text_a, 'support_given') + \
                      self._count_pattern_matches(text_a, 'vulnerability')
        emotional_b = self._count_pattern_matches(text_b, 'support_given') + \
                      self._count_pattern_matches(text_b, 'vulnerability')

        # Practical domain: effort, invisible labor
        practical_a = self._count_pattern_matches(text_a, 'effort') + \
                      self._count_pattern_matches(text_a, 'invisible_labor')
        practical_b = self._count_pattern_matches(text_b, 'effort') + \
                      self._count_pattern_matches(text_b, 'invisible_labor')

        # Financial domain: mention of money/resources/sacrifice
        financial_patterns = [r'\b(money|pay|afford|cost|spent|budget|financial)\b']
        financial_a = sum(1 for p in financial_patterns for _ in re.finditer(p, text_a, re.IGNORECASE))
        financial_b = sum(1 for p in financial_patterns for _ in re.finditer(p, text_b, re.IGNORECASE))

        return {
            'emotional': self._calculate_reciprocity_balance(emotional_a, emotional_b),
            'practical': self._calculate_reciprocity_balance(practical_a, practical_b),
            'financial': self._calculate_reciprocity_balance(financial_a, financial_b),
        }

    def _assess_burnout_risk(
        self,
        burnout_a: int,
        burnout_b: int,
        labor_analysis: Optional[EmotionalLaborAnalysis]
    ) -> float:
        """Assess relationship burnout risk

        Combines: explicit burnout indicators + emotional labor imbalance
        """
        explicit_risk = (max(burnout_a, burnout_b) / 3)  # Normalize by typical count

        if labor_analysis:
            labor_penalty = abs(labor_analysis.emotional_labor_ratio - 0.5) * 0.5
        else:
            labor_penalty = 0.0

        return min(1.0, explicit_risk + labor_penalty)

    def _assess_power_dynamics(
        self,
        reciprocity_score: float,
        initiation_ratio: float,
        one_sided_investment: bool
    ) -> str:
        """Assess overall power dynamics in relationship"""
        if reciprocity_score > 0.7 and not one_sided_investment:
            return "equal"
        elif initiation_ratio > 0.6 and reciprocity_score < 0.5:
            return "tilted_toward_a"
        elif initiation_ratio < 0.4 and reciprocity_score < 0.5:
            return "tilted_toward_b"
        else:
            return "imbalanced"

    def _count_pattern_matches(self, text: str, pattern_type: str) -> int:
        """Count matches for a pattern type"""
        if pattern_type not in self.compiled_patterns:
            return 0

        count = 0
        for pattern in self.compiled_patterns[pattern_type]:
            for _ in pattern.finditer(text):
                count += 1

        return count

    def _matches_any_pattern(self, text: str, pattern_type: str) -> bool:
        """Check if text matches any pattern of given type"""
        if pattern_type not in self.compiled_patterns:
            return False

        for pattern in self.compiled_patterns[pattern_type]:
            if pattern.search(text):
                return True

        return False

    def _calculate_reciprocity_metric(
        self,
        score_a: float,
        score_b: float,
        participant_a: str,
        participant_b: str,
        metric_type: str
    ) -> ReciprocityMetric:
        """Calculate reciprocity metric between two participants"""
        total = score_a + score_b

        if total == 0:
            imbalance_ratio = 1.0
        else:
            imbalance_ratio = max(score_a, score_b) / total if total > 0 else 1.0

        # Determine balance level
        if abs(imbalance_ratio - 0.5) < 0.15:
            balance_level = "balanced"
        elif abs(imbalance_ratio - 0.5) < 0.3:
            balance_level = "slightly_imbalanced"
        elif abs(imbalance_ratio - 0.5) < 0.4:
            balance_level = "imbalanced"
        else:
            balance_level = "severely_imbalanced"

        metric = ReciprocityMetric(
            metric_type=metric_type,
            participant_a_score=score_a,
            participant_b_score=score_b,
            imbalance_ratio=imbalance_ratio,
            balance_level=balance_level
        )

        return metric

    def _calculate_support_balance(
        self,
        given_a: int,
        seeking_a: int,
        given_b: int,
        seeking_b: int,
        participant_a: str,
        participant_b: str
    ) -> ReciprocityMetric:
        """Calculate support exchange balance"""
        # Support balance considers both giving and seeking
        # Someone seeking without giving, or giving without receiving, is imbalanced

        total_given = given_a + given_b
        total_seeking = seeking_a + seeking_b

        if total_given + total_seeking == 0:
            return ReciprocityMetric(
                metric_type="support",
                participant_a_score=0,
                participant_b_score=0,
                imbalance_ratio=1.0,
                balance_level="balanced"
            )

        # Calculate what each person contributes to support dynamic
        a_support_ratio = (given_a + seeking_a) / (total_given + total_seeking) if (total_given + total_seeking) > 0 else 0
        b_support_ratio = (given_b + seeking_b) / (total_given + total_seeking) if (total_given + total_seeking) > 0 else 0

        # Calculate imbalance in give/seek within each participant
        a_give_seek_balance = abs(given_a - seeking_a)
        b_give_seek_balance = abs(given_b - seeking_b)

        imbalance_ratio = max(a_give_seek_balance, b_give_seek_balance) / \
                         (a_give_seek_balance + b_give_seek_balance + 1)

        if imbalance_ratio < 0.2:
            balance_level = "balanced"
        elif imbalance_ratio < 0.35:
            balance_level = "slightly_imbalanced"
        elif imbalance_ratio < 0.5:
            balance_level = "imbalanced"
        else:
            balance_level = "severely_imbalanced"

        return ReciprocityMetric(
            metric_type="support",
            participant_a_score=given_a + seeking_a,
            participant_b_score=given_b + seeking_b,
            imbalance_ratio=imbalance_ratio,
            balance_level=balance_level
        )

    def _assess_response_quality(self, messages_a: List[str], messages_b: List[str]) -> float:
        """Assess if response quality is matched between participants"""
        avg_length_a = statistics.mean([len(msg) for msg in messages_a]) if messages_a else 0
        avg_length_b = statistics.mean([len(msg) for msg in messages_b]) if messages_b else 0

        if avg_length_a + avg_length_b == 0:
            return 0.5

        length_ratio = min(avg_length_a, avg_length_b) / max(avg_length_a, avg_length_b) if max(avg_length_a, avg_length_b) > 0 else 0

        # High ratio = well-matched response depth
        return length_ratio

    def _assess_reciprocity_health(self, analysis: ReciprocityAnalysis) -> str:
        """Assess overall reciprocity health"""
        if analysis.overall_reciprocity_score >= 0.75:
            return "healthy"
        elif analysis.overall_reciprocity_score >= 0.55:
            return "slightly_imbalanced"
        elif analysis.overall_reciprocity_score >= 0.35:
            return "imbalanced"
        else:
            return "severely_imbalanced"

    def _determine_imbalance_type(self, analysis: ReciprocityAnalysis) -> str:
        """Determine the type of imbalance"""
        if analysis.reciprocity_health == "healthy":
            return "balanced"

        # Check if any participant is consistently giving more
        giving_a = sum(1 for m in analysis.metrics if m.participant_a_score > m.participant_b_score)
        giving_b = sum(1 for m in analysis.metrics if m.participant_b_score > m.participant_a_score)

        if giving_a > giving_b:
            return "over-giving_participant_a"
        elif giving_b > giving_a:
            return "over-giving_participant_b"
        else:
            return "mixed_imbalance"

    def analyze_single_message_reciprocity(
        self,
        text: str,
        message_type: str = "unknown"
    ) -> Dict[str, float]:
        """Analyze reciprocity indicators in a single message

        Args:
            text: Text to analyze
            message_type: Type of message context

        Returns:
            Dict with reciprocity indicators
        """
        return {
            'questions_asked': self._count_pattern_matches(text, 'questions'),
            'support_given': self._count_pattern_matches(text, 'support_given'),
            'support_seeking': self._count_pattern_matches(text, 'support_seeking'),
            'self_disclosure': self._count_pattern_matches(text, 'disclosure'),
            'interest_shown': self._count_pattern_matches(text, 'interest'),
            'effort_mentioned': self._count_pattern_matches(text, 'effort'),
            'conversation_initiating': int(self._matches_any_pattern(text, 'opening')),
        }

    def track_reciprocity_over_time(
        self,
        messages_a: List[str],
        messages_b: List[str]
    ) -> Dict[str, Any]:
        """Track reciprocity patterns over multiple exchanges

        Args:
            messages_a: Messages from participant A
            messages_b: Messages from participant B

        Returns:
            Dict with reciprocity trend information
        """
        # Calculate reciprocity for each exchange pair
        scores = []

        min_len = min(len(messages_a), len(messages_b))
        for i in range(min_len):
            analysis = self.analyze_reciprocity(
                [messages_a[i]],
                [messages_b[i]]
            )
            scores.append(analysis.overall_reciprocity_score)

        if not scores:
            return {
                'trend': 'unknown',
                'average_score': 0.0,
                'volatility': 0.0,
                'improving': False
            }

        avg_score = statistics.mean(scores)
        volatility = statistics.stdev(scores) if len(scores) > 1 else 0.0

        # Determine if improving
        improving = False
        if len(scores) >= 2:
            first_half = statistics.mean(scores[:len(scores)//2])
            second_half = statistics.mean(scores[len(scores)//2:])
            improving = second_half > first_half

        return {
            'trend': 'improving' if improving else 'declining',
            'average_score': avg_score,
            'volatility': volatility,
            'improving': improving,
            'score_history': scores
        }

    def to_unified_output(
        self,
        result: ReciprocityAnalysis,
        processing_time_ms: float = 0.0,
        messages: Optional[List[Dict[str, Any]]] = None
    ) -> UnifiedNLPOutput:
        """Convert analyzer output to unified format.

        Args:
            result: ReciprocityAnalysis result from analyze_reciprocity()
            processing_time_ms: Processing time in milliseconds
            messages: Original messages analyzed (optional)

        Returns:
            UnifiedNLPOutput: Standardized output format
        """
        return ReciprocityAdapter.to_unified(result, messages, processing_time_ms)
