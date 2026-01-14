"""
Optimized Core NLP Analyzer
Minimal dependencies, portable, fast analysis pipeline
"""

import re
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass, asdict
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    """Standard result container"""
    text_hash: str
    sentiment: Dict[str, float]
    risk_level: str
    risk_score: float
    indicators: List[str]
    confidence: float
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class CoreAnalyzer:
    """
    Lightweight NLP analyzer with minimal dependencies
    Uses only Python stdlib for maximum portability
    """

    # Risk indicators - comprehensive but compact
    RISK_PATTERNS = {
        'self_harm': [
            r'\b(hurt myself|kill myself|end it all|suicide|self harm)\b',
            r'\b(better off dead|no point in living)\b'
        ],
        'violence': [
            r'\b(hurt you|kill you|make you pay|revenge)\b',
            r'\b(weapon|gun|knife|beat you)\b'
        ],
        'manipulation': [
            r'\b(you made me|your fault|you have no choice)\b',
            r'\b(nobody else|everyone thinks|always|never)\b'
        ],
        'grooming': [
            r'\b(our secret|don't tell|especial|beautiful)\b',
            r'\b(meet in person|come see me|trust me)\b'
        ],
        'depression': [
            r'\b(worthless|hate myself|useless|no hope)\b',
            r'\b(tired of everything|can't go on)\b'
        ]
    }

    # Sentiment word lists (compact but effective)
    POSITIVE_WORDS = {
        'love', 'happy', 'great', 'good', 'wonderful', 'excellent', 'amazing',
        'fantastic', 'awesome', 'perfect', 'brilliant', 'pleased', 'glad',
        'excited', 'proud', 'grateful', 'blessed', 'optimistic', 'hope'
    }

    NEGATIVE_WORDS = {
        'hate', 'sad', 'terrible', 'awful', 'horrible', 'bad', 'worst',
        'angry', 'mad', 'furious', 'depressed', 'anxious', 'worried',
        'frustrated', 'disappointed', 'hurt', 'pain', 'suffer', 'lonely'
    }

    # Manipulation tactics
    MANIPULATION_PATTERNS = {
        'gaslighting': [
            r'\b(you're crazy|that never happened|you're imagining)\b',
            r'\b(I never said that|you're lying to yourself)\b'
        ],
        'love_bombing': [
            r'\b(you're my everything|soulmate|perfect)\b',
            r'\b(I love you so much|can't live without you)\b'
        ],
        'isolation': [
            r'\b(they don't understand|only I do)\b',
           leave them|stop talking to)\b'
        ]
 r'\b( __init__(self, config    }

    def: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.cache = {}

    def analyze_text(self, text: str, analysis_type: str = 'full') -> AnalysisResult:
        """
        Analyze text for sentiment, risk, and patterns

        Args:
            text: Text to analyze
            analysis_type: 'quick', 'full', 'risk_only'

        Returns:
            AnalysisResult object
        """
        if not text or not text.strip():
            return self._empty_result()

        text_hash = self._hash_text(text)
        if text_hash in self.cache:
            return self.cache[text_hash]

        # Basic preprocessing
        clean_text = self._preprocess(text)

        # Run analyses
        sentiment = self._analyze_sentiment(clean_text)
        risk_score, risk_level, indicators = self._assess_risk(clean_text)

        result = AnalysisResult(
            text_hash=text_hash,
            sentiment=sentiment,
            risk_level=risk_level,
            risk_score=risk_score,
            indicators=indicators,
            confidence=self._calculate_confidence(text),
            metadata={
                'analysis_type': analysis_type,
                'text_length': len(text),
                'timestamp': datetime.now().isoformat()
            }
        )

        # Cache result
        if len(self.cache) < 1000:  # Simple cache limit
            self.cache[text_hash] = result

        return result

    def analyze_conversation(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze conversation flow for patterns

        Args:
            messages: List of {'speaker': str, 'text': str, 'timestamp': str}

        Returns:
            Analysis results for conversation
        """
        if not messages:
            return {'error': 'No messages provided'}

        # Analyze each message
        message_results = []
        for msg in messages:
            result = self.analyze_text(msg.get('text', ''))
            message_results.append({
                'speaker': msg.get('speaker', 'unknown'),
                'timestamp': msg.get('timestamp', ''),
                'analysis': result.to_dict()
            })

        # Conversation-level analysis
        all_text = ' '.join(msg.get('text', '') for msg in messages)
        overall = self.analyze_text(all_text)

        # Detect escalation patterns
        escalation = self._detect_escalation(message_results)

        return {
            'overall': overall.to_dict(),
            'messages': message_results,
            'escalation': escalation,
            'message_count': len(messages)
        }

    def _preprocess(self, text: str) -> str:
        """Basic text preprocessing"""
        # Convert to lowercase
        text = text.lower()
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def _analyze_sentiment(self, text: str) -> Dict[str, float]:
        """Analyze sentiment using word-based approach"""
        words = re.findall(r'\b\w+\b', text)

        if not words:
            return {'positive': 0.0, 'negative': 0.0, 'neutral': 1.0}

        positive_count = sum(1 for w in words if w in self.POSITIVE_WORDS)
        negative_count = sum(1 for w in words if w in self.NEGATIVE_WORDS)

        total = len(words)
        pos_score = positive_count / total
        neg_score = negative_count / total
        neu_score = 1.0 - pos_score - neg_score

        return {
            'positive': round(pos_score, 3),
            'negative': round(neg_score, 3),
            'neutral': round(max(0.0, neu_score), 3)
        }

    def _assess_risk(self, text: str) -> tuple[float, str, List[str]]:
        """Assess risk level in text"""
        risk_indicators = []
        total_score = 0.0

        for category, patterns in self.RISK_PATTERNS.items():
            matches = 0
            for pattern in patterns:
                if re.search(pattern, text):
                    matches += 1

            if matches > 0:
                risk_indicators.append(category)
                # Weight different categories
                weight = {
                    'self_harm': 1.0,
                    'violence': 0.9,
                    'manipulation': 0.7,
                    'grooming': 0.8,
                    'depression': 0.6
                }.get(category, 0.5)

                total_score += (matches * weight)

        # Normalize score
        total_score = min(1.0, total_score / 10.0)

        # Determine risk level
        if total_score >= 0.7:
            risk_level = 'critical'
        elif total_score >= 0.4:
            risk_level = 'high'
        elif total_score >= 0.2:
            risk_level = 'moderate'
        else:
            risk_level = 'low'

        return total_score, risk_level, risk_indicators

    def _detect_manipulation(self, text: str) -> List[str]:
        """Detect manipulation tactics"""
        tactics = []

        for tactic, patterns in self.MANIPULATION_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, text):
                    tactics.append(tactic)
                    break

        return tactics

    def _detect_escalation(self, message_results: List[Dict]) -> Dict[str, Any]:
        """Detect escalation in conversation"""
        if len(message_results) < 2:
            return {'escalating': False}

        # Look for increasing risk scores
        risk_scores = [
            msg['analysis']['risk_score']
            for msg in message_results
        ]

        # Simple escalation detection
        first_half = risk_scores[:len(risk_scores)//2]
        second_half = risk_scores[len(risk_scores)//2:]

        if not first_half or not second_half:
            return {'escalating': False}

        avg_first = sum(first_half) / len(first_half)
        avg_second = sum(second_half) / len(second_half)

        escalating = avg_second > avg_first * 1.5

        return {
            'escalating': escalating,
            'initial_risk': round(avg_first, 3),
            'final_risk': round(avg_second, 3),
            'change': round(avg_second - avg_first, 3)
        }

    def _calculate_confidence(self, text: str) -> float:
        """Calculate analysis confidence based on text length and quality"""
        if len(text) < 10:
            return 0.3
        elif len(text) < 50:
            return 0.6
        elif len(text) < 200:
            return 0.8
        else:
            return 0.9

    def _hash_text(self, text: str) -> str:
        """Generate simple hash for caching"""
        return str(hash(text))

    def _empty_result(self) -> AnalysisResult:
        """Return empty result for invalid input"""
        return AnalysisResult(
            text_hash='',
            sentiment={'positive': 0.0, 'negative': 0.0, 'neutral': 1.0},
            risk_level='unknown',
            risk_score=0.0,
            indicators=[],
            confidence=0.0,
            metadata={'error': 'Empty text'}
        )
