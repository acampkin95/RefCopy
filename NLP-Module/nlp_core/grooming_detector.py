"""
Grooming Detection Module for Message Processor
Implements research-backed pattern detection for grooming behaviors
with 6 categories and 20+ patterns based on academic literature.
"""

import re
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
import logging

# Import model cache for pattern caching
from .model_cache import get_cache, load_patterns_file, compile_regex_patterns

logger = logging.getLogger(__name__)


@dataclass
class GroomingPattern:
    """Container for a grooming pattern match"""
    category: str
    subcategory: str
    pattern: str
    matched_text: str
    severity: float
    confidence: float
    start_pos: int
    end_pos: int
    description: str = ""


@dataclass
class GroomingAnalysis:
    """Complete grooming analysis results"""
    patterns_found: List[GroomingPattern] = field(default_factory=list)
    category_scores: Dict[str, float] = field(default_factory=dict)
    overall_score: float = 0.0
    risk_level: str = "low"  # low, moderate, high, critical
    primary_concern: Optional[str] = None
    pattern_count: int = 0
    unique_patterns: int = 0
    timeline_progression: List[str] = field(default_factory=list)


class GroomingDetector:
    """Detects grooming patterns in text messages"""

    # Grooming stage progression (typical order) - ENHANCED with additional stages
    GROOMING_STAGES = [
        "trust_building",
        "gift_giving",           # NEW: Often early stage
        "vulnerability_exploitation",  # NEW: Target selection
        "isolation",
        "role_confusion",        # NEW: Boundary blurring
        "boundary_testing",
        "digital_grooming",      # NEW: Online-specific tactics
        "secrecy_enforcement",   # NEW: Maintaining secrecy
        "normalization",
        "desensitization",
        "control"
    ]

    # Risk level thresholds
    RISK_THRESHOLDS = {
        "low": 0.2,
        "moderate": 0.4,
        "high": 0.6,
        "critical": 0.8
    }

    # Category weights (based on severity and research) - ENHANCED
    CATEGORY_WEIGHTS = {
        "trust_building": 0.8,
        "isolation": 1.0,
        "boundary_testing": 1.2,
        "normalization": 1.0,
        "desensitization": 1.2,
        "control": 1.5,
        # NEW categories
        "secrecy_enforcement": 1.3,
        "gift_giving": 0.7,
        "role_confusion": 1.1,
        "digital_grooming": 1.25,
        "vulnerability_exploitation": 1.4
    }

    # NEW: Online/digital grooming indicators
    DIGITAL_GROOMING_MARKERS = [
        "send me a pic", "what are you wearing", "video call",
        "private chat", "don't tell your parents", "our app",
        "delete this", "use this app instead", "snapchat me",
        "only between us", "secret account", "burner phone"
    ]

    # NEW: Age-inappropriate content indicators
    AGE_INAPPROPRIATE_MARKERS = [
        "mature for your age", "old soul", "not like other kids",
        "you understand things", "grown up", "adult conversation",
        "between adults", "you can handle", "special relationship"
    ]

    def __init__(self, patterns_file: Optional[str] = None):
        """Initialize grooming detector with cached patterns

        Args:
            patterns_file: Path to patterns JSON file
        """
        cache = get_cache()

        # Use file path as part of cache key
        cache_key = f"grooming_patterns_{patterns_file or 'default'}"

        # Load patterns from cache (or file if not cached)
        self.patterns = cache.get_or_load(
            cache_key,
            load_patterns_file,
            patterns_file,
            'grooming'
        )

        # If patterns are empty, use defaults
        if not self.patterns:
            self.patterns = self._get_default_patterns()

        # Compile and cache patterns
        compiled_cache_key = f"grooming_compiled_{patterns_file or 'default'}"
        self.compiled_patterns = cache.get_or_load(
            compiled_cache_key,
            compile_regex_patterns,
            self.patterns
        )

    def _load_patterns(self, patterns_file: Optional[str] = None) -> Dict:
        """Load grooming patterns from JSON file

        Args:
            patterns_file: Path to patterns file

        Returns:
            Dict: Patterns dictionary
        """
        if patterns_file is None:
            patterns_file = Path(__file__).parent / "patterns.json"
        else:
            patterns_file = Path(patterns_file)

        try:
            with open(patterns_file, 'r') as f:
                all_patterns = json.load(f)
                return all_patterns.get('grooming', {})
        except FileNotFoundError:
            logger.error(f"Patterns file not found: {patterns_file}")
            return self._get_default_patterns()
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in patterns file: {e}")
            return self._get_default_patterns()

    def _get_default_patterns(self) -> Dict:
        """Get default grooming patterns if file not found - ENHANCED

        Returns:
            Dict: Default patterns
        """
        return {
            "trust_building": [
                {"regex": r"\byou can trust me\b", "severity": 0.6, "description": "Trust assertion"},
                {"regex": r"\bour (little )?secret\b", "severity": 0.8, "description": "Secrecy creation"},
                {"regex": r"\bi('m| am) (here for|there for) you\b", "severity": 0.5, "description": "Support assertion"},
                {"regex": r"\bi('ll| will) (always|never) (be there|leave|hurt)\b", "severity": 0.55, "description": "Commitment promise"},
                {"regex": r"\byou can (tell|talk to) me (anything|about anything)\b", "severity": 0.6, "description": "Openness invitation"},
                {"regex": r"\bi understand you (better than|more than)\b", "severity": 0.7, "description": "Superior understanding claim"},
                {"regex": r"\bno one (else )?(gets|understands) you like (i do|me)\b", "severity": 0.75, "description": "Exclusive understanding"},
            ],
            "isolation": [
                {"regex": r"\b(they|nobody) (don't|doesn't) understand\b", "severity": 0.7, "description": "Social alienation"},
                {"regex": r"\bdon't (tell|talk to) anyone\b", "severity": 0.8, "description": "Communication prohibition"},
                {"regex": r"\byour (friends|family|parents) (don't|wouldn't) understand\b", "severity": 0.78, "description": "Support network undermining"},
                {"regex": r"\bthey('re| are) (just|only) (jealous|trying to)\b", "severity": 0.72, "description": "Third party discrediting"},
                {"regex": r"\bwe don't need (anyone|them|others)\b", "severity": 0.75, "description": "Exclusivity creation"},
                {"regex": r"\bkeep (this|it) between (us|you and me)\b", "severity": 0.82, "description": "Private relationship framing"},
                {"regex": r"\bthey would(n't| not) (approve|like|understand)\b", "severity": 0.70, "description": "Authority circumvention"},
            ],
            "boundary_testing": [
                {"regex": r"\bno one (has to|needs to) know\b", "severity": 0.7, "description": "Secrecy normalization"},
                {"regex": r"\byou're mature enough\b", "severity": 0.6, "description": "Age-inappropriate framing"},
                {"regex": r"\bjust (this once|one time|try it)\b", "severity": 0.65, "description": "One-time framing"},
                {"regex": r"\bit('s| is) (just|only) a (hug|kiss|touch)\b", "severity": 0.75, "description": "Physical contact minimization"},
                {"regex": r"\bwhat('s| is) the (big deal|harm|worst)\b", "severity": 0.68, "description": "Concern dismissal"},
                {"regex": r"\bdon't be (scared|afraid|shy|a baby)\b", "severity": 0.72, "description": "Pressure through shame"},
                {"regex": r"\bi thought you (trusted|liked|loved) me\b", "severity": 0.78, "description": "Trust weaponization"},
            ],
            "normalization": [
                {"regex": r"\bit's (normal|natural)\b", "severity": 0.5, "description": "Behavior normalization"},
                {"regex": r"\beveryone does (it|this)\b", "severity": 0.5, "description": "Universal claim"},
                {"regex": r"\bthis is (how|what) (friends|people|adults) do\b", "severity": 0.65, "description": "Relationship model distortion"},
                {"regex": r"\bit('s| is) (just|only|completely) (normal|natural|okay)\b", "severity": 0.58, "description": "Emphatic normalization"},
                {"regex": r"\bnothing (wrong|bad) (with|about) (it|this)\b", "severity": 0.55, "description": "Wrongness denial"},
                {"regex": r"\bpeople in (love|relationships) do this\b", "severity": 0.68, "description": "Romantic normalization"},
            ],
            "desensitization": [
                {"regex": r"\byou'll get used to it\b", "severity": 0.7, "description": "Habituation prediction"},
                {"regex": r"\bdon't worry about\b", "severity": 0.4, "description": "Concern dismissal"},
                {"regex": r"\bit (won't|doesn't) hurt\b", "severity": 0.72, "description": "Pain denial"},
                {"regex": r"\bjust relax\b", "severity": 0.5, "description": "Relaxation command"},
                {"regex": r"\bit('ll| will) (feel|be) (good|nice|better)\b", "severity": 0.68, "description": "Pleasure promise"},
                {"regex": r"\byou'll (like|enjoy|love) it\b", "severity": 0.65, "description": "Enjoyment prediction"},
                {"regex": r"\blet me (show|teach) you\b", "severity": 0.60, "description": "Teaching framing"},
            ],
            "control": [
                {"regex": r"\byou (have to|must)\b", "severity": 0.5, "description": "Obligation creation"},
                {"regex": r"\byou owe me\b", "severity": 0.8, "description": "Debt invocation"},
                {"regex": r"\bif you (don't|won't|refuse)\b.*\bi('ll| will)\b", "severity": 0.82, "description": "Conditional threat"},
                {"regex": r"\byou (promised|said you would)\b", "severity": 0.68, "description": "Promise enforcement"},
                {"regex": r"\bdon't (make|force) me\b", "severity": 0.75, "description": "Blame shifting threat"},
                {"regex": r"\bi('ll| will) (tell|show|expose)\b", "severity": 0.85, "description": "Exposure threat"},
                {"regex": r"\bno one will believe you\b", "severity": 0.90, "description": "Credibility undermining"},
            ],
            "secrecy_enforcement": [
                # NEW CATEGORY: Enforcing secrecy about the relationship
                {"regex": r"\bdelete (this|these|the) (message|chat|conversation)\b", "severity": 0.82, "description": "Evidence destruction request"},
                {"regex": r"\bdon't (save|screenshot|show)\b", "severity": 0.78, "description": "Documentation prohibition"},
                {"regex": r"\bif (anyone|they|your parents) (finds out|asks|knows)\b", "severity": 0.80, "description": "Discovery concern"},
                {"regex": r"\bthis (stays|is) between (us|you and me)\b", "severity": 0.75, "description": "Confidentiality enforcement"},
                {"regex": r"\bpromise (me )?(you won't|not to) (tell|say)\b", "severity": 0.85, "description": "Secrecy promise extraction"},
            ],
            "gift_giving": [
                # NEW CATEGORY: Using gifts as grooming tools
                {"regex": r"\bi (got|bought|have) (something|a gift|a present) for you\b", "severity": 0.45, "description": "Gift offering"},
                {"regex": r"\bdon't tell (anyone|your parents) (about|i gave)\b.*\b(gift|present|money)\b", "severity": 0.78, "description": "Secret gift"},
                {"regex": r"\bi('ll| will) (buy|get) you (anything|whatever)\b", "severity": 0.55, "description": "Generosity display"},
                {"regex": r"\bthis is (just|only) between us\b.*\b(gift|present)\b", "severity": 0.72, "description": "Gift secrecy"},
            ],
            "role_confusion": [
                # NEW CATEGORY: Blurring appropriate relationship boundaries
                {"regex": r"\byou're (more|like) (a|my) (friend|partner|girlfriend|boyfriend)\b", "severity": 0.75, "description": "Role mischaracterization"},
                {"regex": r"\bi (feel like|see you as) (more than|not just)\b", "severity": 0.70, "description": "Relationship redefinition"},
                {"regex": r"\bour (special|unique|different) (relationship|bond|connection)\b", "severity": 0.68, "description": "Special relationship framing"},
                {"regex": r"\byou('re| are) (not like|different from) (other|the other)\b", "severity": 0.65, "description": "Uniqueness emphasis"},
            ],
            "digital_grooming": [
                # NEW CATEGORY: Online-specific grooming behaviors
                {"regex": r"\bsend (me )?a (pic|photo|picture|selfie)\b", "severity": 0.78, "description": "Image request"},
                {"regex": r"\bwhat are you wearing\b", "severity": 0.80, "description": "Clothing inquiry"},
                {"regex": r"\b(video|private|secret) (call|chat)\b", "severity": 0.72, "description": "Private communication request"},
                {"regex": r"\buse (this|another) (app|platform)\b", "severity": 0.68, "description": "Platform switching"},
                {"regex": r"\bdon't tell your (parents|mom|dad)\b.*\b(online|chat|talk)\b", "severity": 0.85, "description": "Parent circumvention"},
                {"regex": r"\bwhere do you live\b", "severity": 0.75, "description": "Location solicitation"},
                {"regex": r"\bare you (alone|home alone)\b", "severity": 0.82, "description": "Solitude inquiry"},
            ],
            "vulnerability_exploitation": [
                # NEW CATEGORY: Exploiting emotional vulnerabilities
                {"regex": r"\bi know (you're|you are) (going through|having) (a hard|tough|difficult)\b", "severity": 0.60, "description": "Vulnerability acknowledgment"},
                {"regex": r"\byou (seem|look|sound) (sad|lonely|upset|depressed)\b", "severity": 0.55, "description": "Emotional state probing"},
                {"regex": r"\bi can (help|make) you (feel|be) (better|happy)\b", "severity": 0.58, "description": "Solution offering"},
                {"regex": r"\bno one (else )?(cares|understands|helps) (like|the way) i do\b", "severity": 0.78, "description": "Exclusive support claim"},
                {"regex": r"\byou (need|deserve) (someone|me|a friend)\b", "severity": 0.62, "description": "Need identification"},
            ]
        }

    def _compile_patterns(self) -> Dict[str, List[Tuple]]:
        """Compile regex patterns for efficiency

        Returns:
            Dict: Compiled patterns by category
        """
        compiled = {}

        for category, patterns in self.patterns.items():
            compiled[category] = []
            for pattern_dict in patterns:
                try:
                    regex = re.compile(pattern_dict['regex'], re.IGNORECASE)
                    severity = pattern_dict.get('severity', 0.5)
                    description = pattern_dict.get('description', '')
                    compiled[category].append((regex, severity, description))
                except re.error as e:
                    logger.error(f"Invalid regex in {category}: {pattern_dict['regex']} - {e}")

        return compiled

    def analyze_message(self, text: str, context_before: str = "", context_after: str = "") -> GroomingAnalysis:
        """Analyze a single message for grooming patterns

        Args:
            text: Message text to analyze
            context_before: Previous message(s) for context
            context_after: Following message(s) for context

        Returns:
            GroomingAnalysis: Analysis results
        """
        analysis = GroomingAnalysis()

        if not text:
            return analysis

        # Check each category
        for category, patterns in self.compiled_patterns.items():
            category_matches = []

            for regex, severity, description in patterns:
                matches = list(regex.finditer(text))

                for match in matches:
                    pattern = GroomingPattern(
                        category="grooming",
                        subcategory=category,
                        pattern=regex.pattern,
                        matched_text=match.group(),
                        severity=severity,
                        confidence=self._calculate_confidence(match, text, context_before, context_after),
                        start_pos=match.start(),
                        end_pos=match.end(),
                        description=description
                    )
                    category_matches.append(pattern)
                    analysis.patterns_found.append(pattern)

            # Calculate category score
            if category_matches:
                # Weighted average of severities
                total_severity = sum(p.severity * p.confidence for p in category_matches)
                avg_severity = total_severity / len(category_matches)
                analysis.category_scores[category] = avg_severity * self.CATEGORY_WEIGHTS[category]

        # Calculate overall metrics
        analysis.pattern_count = len(analysis.patterns_found)
        analysis.unique_patterns = len(set(p.pattern for p in analysis.patterns_found))

        # Calculate overall score
        if analysis.category_scores:
            analysis.overall_score = self._calculate_overall_score(analysis.category_scores)
            analysis.risk_level = self._determine_risk_level(analysis.overall_score)
            analysis.primary_concern = max(analysis.category_scores, key=analysis.category_scores.get)

        # Determine stage progression
        analysis.timeline_progression = [cat for cat in self.GROOMING_STAGES if cat in analysis.category_scores]

        return analysis

    def analyze_conversation(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze full conversation for grooming patterns and progression

        Args:
            messages: List of message dictionaries with 'text' and 'sender' keys

        Returns:
            Dict: Comprehensive analysis results
        """
        results = {
            "per_message_analysis": [],
            "per_speaker_analysis": {},
            "conversation_progression": [],
            "overall_risk": "low",
            "risk_trajectory": "stable",  # stable, escalating, de-escalating
            "high_risk_messages": [],
            "pattern_summary": {},
            "recommendations": []
        }

        speaker_patterns = {}

        # Analyze each message with context
        for i, msg in enumerate(messages):
            text = msg.get('text', '')
            sender = msg.get('sender', 'Unknown')

            # Get context
            context_before = messages[i-1].get('text', '') if i > 0 else ""
            context_after = messages[i+1].get('text', '') if i < len(messages) - 1 else ""

            # Analyze message
            analysis = self.analyze_message(text, context_before, context_after)

            # Store results
            msg_result = {
                "index": i,
                "sender": sender,
                "analysis": analysis,
                "risk_level": analysis.risk_level
            }
            results["per_message_analysis"].append(msg_result)

            # Track by speaker
            if sender not in speaker_patterns:
                speaker_patterns[sender] = []
            speaker_patterns[sender].extend(analysis.patterns_found)

            # Track high-risk messages
            if analysis.risk_level in ["high", "critical"]:
                results["high_risk_messages"].append({
                    "index": i,
                    "sender": sender,
                    "text": text[:100] + "..." if len(text) > 100 else text,
                    "risk_level": analysis.risk_level,
                    "primary_concern": analysis.primary_concern
                })

        # Analyze per speaker
        for speaker, patterns in speaker_patterns.items():
            speaker_analysis = self._analyze_speaker_patterns(patterns)
            results["per_speaker_analysis"][speaker] = speaker_analysis

        # Analyze conversation progression
        results["conversation_progression"] = self._analyze_progression(results["per_message_analysis"])

        # Determine overall risk and trajectory
        results["overall_risk"] = self._determine_conversation_risk(results)
        results["risk_trajectory"] = self._analyze_trajectory(results["per_message_analysis"])

        # Generate pattern summary
        results["pattern_summary"] = self._generate_pattern_summary(results["per_message_analysis"])

        # Generate recommendations
        results["recommendations"] = self._generate_recommendations(results)

        return results

    def _calculate_confidence(self, match: re.Match, text: str, context_before: str, context_after: str) -> float:
        """Calculate confidence in pattern detection

        Args:
            match: Regex match object
            text: Full message text
            context_before: Previous context
            context_after: Following context

        Returns:
            float: Confidence score (0-1)
        """
        confidence = 0.7  # Base confidence

        # Adjust based on match position
        if match.start() == 0 or match.end() == len(text):
            confidence += 0.1  # Pattern at message boundary

        # Adjust based on context
        if context_before and any(word in context_before.lower() for word in ['no', 'stop', 'don\'t']):
            confidence -= 0.2  # Resistance in context

        if context_after and any(word in context_after.lower() for word in ['yes', 'ok', 'sure']):
            confidence += 0.1  # Acceptance in context

        # Adjust based on message length
        if len(text) < 20:
            confidence -= 0.1  # Very short message
        elif len(text) > 200:
            confidence += 0.1  # Longer, more elaborate message

        return max(0.1, min(1.0, confidence))

    def _calculate_overall_score(self, category_scores: Dict[str, float]) -> float:
        """Calculate overall grooming risk score

        Args:
            category_scores: Scores by category

        Returns:
            float: Overall score (0-1)
        """
        if not category_scores:
            return 0.0

        # Weight later stages more heavily
        stage_multipliers = {
            "trust_building": 1.0,
            "isolation": 1.2,
            "boundary_testing": 1.4,
            "normalization": 1.6,
            "desensitization": 1.8,
            "control": 2.0
        }

        weighted_sum = 0.0
        weight_total = 0.0

        for category, score in category_scores.items():
            multiplier = stage_multipliers.get(category, 1.0)
            weighted_sum += score * multiplier
            weight_total += multiplier

        overall = weighted_sum / weight_total if weight_total > 0 else 0

        # Apply non-linear scaling for multiple categories
        num_categories = len(category_scores)
        if num_categories >= 3:
            overall *= 1.2  # Multiple stages present
        if num_categories >= 5:
            overall *= 1.3  # Most stages present

        return min(1.0, overall)

    def _determine_risk_level(self, score: float) -> str:
        """Determine risk level from score

        Args:
            score: Risk score (0-1)

        Returns:
            str: Risk level
        """
        for level in ["critical", "high", "moderate", "low"]:
            if score >= self.RISK_THRESHOLDS[level]:
                return level
        return "low"

    def _analyze_speaker_patterns(self, patterns: List[GroomingPattern]) -> Dict[str, Any]:
        """Analyze patterns for a specific speaker

        Args:
            patterns: List of patterns found

        Returns:
            Dict: Speaker analysis
        """
        if not patterns:
            return {
                "pattern_count": 0,
                "risk_level": "low",
                "categories_used": [],
                "stage_progression": []
            }

        # Count patterns by category
        category_counts = {}
        for pattern in patterns:
            category_counts[pattern.subcategory] = category_counts.get(pattern.subcategory, 0) + 1

        # Calculate risk
        total_severity = sum(p.severity * p.confidence for p in patterns)
        avg_severity = total_severity / len(patterns) if patterns else 0

        # Check stage progression
        stages_present = [stage for stage in self.GROOMING_STAGES if stage in category_counts]

        return {
            "pattern_count": len(patterns),
            "unique_patterns": len(set(p.pattern for p in patterns)),
            "risk_level": self._determine_risk_level(avg_severity),
            "categories_used": list(category_counts.keys()),
            "category_counts": category_counts,
            "stage_progression": stages_present,
            "average_severity": avg_severity,
            "most_severe_pattern": max(patterns, key=lambda p: p.severity) if patterns else None
        }

    def _analyze_progression(self, message_analyses: List[Dict]) -> List[Dict]:
        """Analyze grooming progression over time

        Args:
            message_analyses: List of per-message analyses

        Returns:
            List: Progression events
        """
        progression = []
        current_stage = None
        stage_start = None

        for i, msg_analysis in enumerate(message_analyses):
            analysis = msg_analysis["analysis"]

            if analysis.primary_concern:
                if current_stage != analysis.primary_concern:
                    if current_stage:
                        # Stage transition
                        progression.append({
                            "type": "stage_transition",
                            "from_stage": current_stage,
                            "to_stage": analysis.primary_concern,
                            "message_index": i,
                            "sender": msg_analysis["sender"]
                        })

                    current_stage = analysis.primary_concern
                    stage_start = i

                # Check for stage escalation
                if current_stage and self.GROOMING_STAGES.index(current_stage) >= 3:
                    if i - stage_start == 0:  # New dangerous stage
                        progression.append({
                            "type": "escalation",
                            "stage": current_stage,
                            "message_index": i,
                            "sender": msg_analysis["sender"],
                            "severity": "high"
                        })

        return progression

    def _analyze_trajectory(self, message_analyses: List[Dict]) -> str:
        """Analyze risk trajectory over conversation

        Args:
            message_analyses: List of per-message analyses

        Returns:
            str: Trajectory (stable, escalating, de-escalating)
        """
        if len(message_analyses) < 3:
            return "stable"

        # Get risk scores over time
        risk_scores = []
        for msg in message_analyses:
            score = msg["analysis"].overall_score
            risk_scores.append(score)

        # Analyze trend (simple linear regression concept)
        first_third = sum(risk_scores[:len(risk_scores)//3]) / (len(risk_scores)//3)
        last_third = sum(risk_scores[-len(risk_scores)//3:]) / (len(risk_scores)//3)

        if last_third > first_third * 1.3:
            return "escalating"
        elif last_third < first_third * 0.7:
            return "de-escalating"
        else:
            return "stable"

    def _determine_conversation_risk(self, results: Dict) -> str:
        """Determine overall conversation risk level

        Args:
            results: Analysis results

        Returns:
            str: Risk level
        """
        # Check high-risk indicators
        high_risk_count = len(results["high_risk_messages"])
        trajectory = results["risk_trajectory"]

        # Check speaker risks
        speaker_risks = [analysis["risk_level"] for analysis in results["per_speaker_analysis"].values()]

        if "critical" in speaker_risks or high_risk_count >= 5:
            return "critical"
        elif "high" in speaker_risks or (high_risk_count >= 3 and trajectory == "escalating"):
            return "high"
        elif "moderate" in speaker_risks or high_risk_count >= 1:
            return "moderate"
        else:
            return "low"

    def _generate_pattern_summary(self, message_analyses: List[Dict]) -> Dict[str, Any]:
        """Generate summary of patterns found

        Args:
            message_analyses: List of per-message analyses

        Returns:
            Dict: Pattern summary
        """
        all_patterns = []
        category_counts = {}

        for msg in message_analyses:
            patterns = msg["analysis"].patterns_found
            all_patterns.extend(patterns)

            for pattern in patterns:
                category_counts[pattern.subcategory] = category_counts.get(pattern.subcategory, 0) + 1

        return {
            "total_patterns": len(all_patterns),
            "unique_patterns": len(set(p.pattern for p in all_patterns)),
            "category_distribution": category_counts,
            "most_common_category": max(category_counts, key=category_counts.get) if category_counts else None,
            "average_severity": sum(p.severity for p in all_patterns) / len(all_patterns) if all_patterns else 0
        }

    def _generate_recommendations(self, results: Dict) -> List[str]:
        """Generate safety recommendations based on analysis

        Args:
            results: Analysis results

        Returns:
            List[str]: Recommendations
        """
        recommendations = []
        risk = results["overall_risk"]
        trajectory = results["risk_trajectory"]

        # Base recommendations by risk level
        if risk == "critical":
            recommendations.append("CRITICAL: Immediate intervention recommended. Consider involving trusted adults or authorities.")
            recommendations.append("Document all concerning messages and maintain evidence.")
            recommendations.append("Avoid being alone with the concerning individual.")

        elif risk == "high":
            recommendations.append("HIGH RISK: Significant grooming indicators detected. Seek support from trusted individuals.")
            recommendations.append("Consider limiting or ending contact with the concerning party.")
            recommendations.append("Keep records of all interactions for potential future reference.")

        elif risk == "moderate":
            recommendations.append("MODERATE RISK: Some concerning patterns detected. Maintain awareness and set clear boundaries.")
            recommendations.append("Consider discussing concerns with a trusted friend or counselor.")

        else:
            recommendations.append("LOW RISK: No significant grooming patterns detected in current conversation.")

        # Trajectory-based recommendations
        if trajectory == "escalating":
            recommendations.append("WARNING: Risk level is increasing over time. Early intervention recommended.")
        elif trajectory == "de-escalating":
            recommendations.append("POSITIVE: Risk indicators are decreasing, but maintain vigilance.")

        # Stage-specific recommendations
        pattern_summary = results["pattern_summary"]
        if pattern_summary["most_common_category"] == "isolation":
            recommendations.append("Maintain connections with friends and family. Resist attempts at isolation.")
        elif pattern_summary["most_common_category"] == "control":
            recommendations.append("Assert your autonomy. You have the right to make your own decisions.")
        elif pattern_summary["most_common_category"] == "boundary_testing":
            recommendations.append("Trust your instincts. If something feels uncomfortable, it's okay to say no.")

        return recommendations

    def to_unified_output(
        self,
        analysis: GroomingAnalysis,
        messages: Optional[List[Dict[str, Any]]] = None,
        processing_time_ms: float = 0.0
    ):
        """Convert grooming analysis to unified output format.

        Args:
            analysis: GroomingAnalysis result from analyze_message()
            messages: Optional list of messages for context
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput: Standardized output format
        """
        from .schemas.adapters import GroomingDetectorAdapter
        return GroomingDetectorAdapter.to_unified(analysis, messages, processing_time_ms)