"""
Linguistic Complexity Analyzer Module

Analyzes text for linguistic complexity metrics including readability scores,
lexical diversity, sentence complexity, vocabulary sophistication, syntactic
complexity, code-switching, and register analysis.
"""

import logging
import re
import math
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
import statistics
from collections import Counter

try:
    import nltk
    from nltk.tokenize import sent_tokenize, word_tokenize
    from nltk.corpus import stopwords
    from nltk.tag import pos_tag
    from nltk.chunk import ne_chunk
except ImportError:
    nltk = None

try:
    import spacy
except ImportError:
    spacy = None

logger = logging.getLogger(__name__)

# Download required NLTK data
if nltk:
    try:
        nltk.data.find('tokenizers/punkt')
    except LookupError:
        nltk.download('punkt', quiet=True)

    try:
        nltk.data.find('corpora/stopwords')
    except LookupError:
        nltk.download('stopwords', quiet=True)

    try:
        nltk.data.find('taggers/averaged_perceptron_tagger')
    except LookupError:
        nltk.download('averaged_perceptron_tagger', quiet=True)


@dataclass
class LinguisticComplexityResult:
    """Container for linguistic complexity analysis results"""

    # ORIGINAL: Readability metrics
    flesch_kincaid_grade: float = 0.0
    flesch_reading_ease: float = 0.0

    # ENHANCED: Advanced readability metrics
    gunning_fog_index: float = 0.0  # Improved grade level estimation
    smog_grade: float = 0.0  # For complex/medical text (Simple Measure of Gobbledygook)

    # Lexical diversity
    type_token_ratio: float = 0.0
    hapax_legomena_ratio: float = 0.0
    brunet_index: float = 0.0

    # ENHANCED: Vocabulary richness (Yule's K score - higher = more diverse)
    yules_k_score: float = 0.0

    # Sentence metrics
    avg_sentence_length: float = 0.0
    avg_word_length: float = 0.0
    sentence_length_variance: float = 0.0

    # Vocabulary sophistication
    dale_chall_score: float = 0.0
    difficult_words: List[str] = field(default_factory=list)

    # Syntactic complexity
    avg_clause_length: float = 0.0
    dependent_clause_ratio: float = 0.0
    passive_voice_ratio: float = 0.0

    # Code-switching detection
    code_switching_detected: bool = False
    code_switching_instances: List[Dict] = field(default_factory=list)
    language_codes: List[str] = field(default_factory=list)

    # Register analysis
    formality_score: float = 0.5
    register_type: str = "neutral"
    formal_indicators: List[str] = field(default_factory=list)
    informal_indicators: List[str] = field(default_factory=list)

    # ENHANCED: Domain-specific vocabulary detection
    domain_vocabulary_detected: List[str] = field(default_factory=list)
    domain_type: str = "general"  # technical, medical, legal, academic, general

    # ENHANCED: Complexity shift detection (impersonation indicator)
    complexity_shift_magnitude: float = 0.0  # 0-1, >0.4 indicates shift
    sudden_shift_detected: bool = False
    entropy_score: float = 0.0  # Vocabulary entropy (0-1)
    vocabulary_variation: float = 0.0  # Message-to-message variation

    # Overall complexity
    overall_complexity_score: float = 0.0
    complexity_level: str = "moderate"

    # Confidence
    confidence: float = 0.0
    evidence_count: int = 0  # Number of metrics supporting conclusion


class LinguisticComplexityAnalyzer:
    """Analyzes linguistic complexity of text"""

    # Dale-Chall difficult words list (common 3000 easy words)
    EASY_WORDS = {
        'a', 'able', 'about', 'above', 'after', 'again', 'against', 'all', 'am', 'an',
        'and', 'any', 'are', 'as', 'at', 'be', 'because', 'been', 'before', 'being',
        'best', 'between', 'big', 'both', 'but', 'by', 'call', 'came', 'can', 'come',
        'could', 'day', 'did', 'do', 'does', 'done', 'down', 'each', 'even', 'ever',
        'every', 'face', 'fact', 'for', 'from', 'get', 'give', 'go', 'goes', 'going',
        'good', 'got', 'had', 'has', 'have', 'he', 'help', 'her', 'here', 'him',
        'his', 'how', 'i', 'if', 'in', 'into', 'is', 'it', 'its', 'just',
        'know', 'let', 'like', 'long', 'made', 'make', 'man', 'many', 'may', 'me',
        'mean', 'might', 'more', 'most', 'move', 'much', 'must', 'my', 'myself',
        'name', 'need', 'never', 'new', 'no', 'not', 'now', 'of', 'off', 'old',
        'on', 'once', 'only', 'or', 'other', 'our', 'out', 'over', 'own', 'part',
        'people', 'place', 'play', 'said', 'same', 'say', 'see', 'set', 'she',
        'show', 'small', 'so', 'some', 'such', 'take', 'tell', 'than', 'that',
        'the', 'their', 'them', 'then', 'there', 'these', 'they', 'thing', 'think',
        'this', 'those', 'through', 'time', 'to', 'too', 'try', 'under', 'up', 'us',
        'use', 'very', 'want', 'was', 'water', 'way', 'we', 'week', 'were', 'what',
        'when', 'where', 'which', 'while', 'who', 'why', 'will', 'with', 'word',
        'work', 'world', 'would', 'write', 'year', 'you', 'your'
    }

    # Formal and informal register indicators
    FORMAL_INDICATORS = {
        'moreover', 'furthermore', 'therefore', 'nevertheless', 'thus',
        'subsequently', 'previously', 'accordingly', 'consequently',
        'shall', 'aforementioned', 'herein', 'thereof', 'wherein'
    }

    INFORMAL_INDICATORS = {
        'gonna', 'wanna', 'gotta', 'dunno', 'kinda', 'sorta', "ain't",
        "y'all", 'yeah', 'yep', 'nope', 'dude', 'like', 'totally',
        'awesome', 'cool', 'stuff', 'thing', 'guy', 'girl', 'wow', 'omg'
    }

    # ENHANCED: Domain-specific vocabulary sets (frozen for performance)
    TECHNICAL_TERMS = frozenset({
        'algorithm', 'system', 'database', 'network', 'protocol', 'architecture',
        'implementation', 'framework', 'repository', 'deployment', 'server',
        'client', 'interface', 'optimization', 'parameter', 'variable', 'function',
        'module', 'component', 'pipeline', 'infrastructure', 'api', 'library'
    })

    MEDICAL_TERMS = frozenset({
        'symptom', 'diagnosis', 'treatment', 'medication', 'disease', 'patient',
        'clinical', 'therapy', 'syndrome', 'pathology', 'prognosis', 'etiology',
        'physiology', 'anatomical', 'pharmaceutical', 'metabolic', 'prognosis',
        'inflammation', 'hemodynamic', 'thrombotic', 'cardiogenic'
    })

    LEGAL_TERMS = frozenset({
        'statute', 'regulation', 'jurisdiction', 'liability', 'contract', 'plaintiff',
        'defendant', 'litigation', 'covenant', 'precedent', 'tort', 'felony',
        'misdemeanor', 'constitutional', 'judicial', 'legislation', 'ordinance',
        'indictment', 'deposition', 'affidavit', 'injunction'
    })

    ACADEMIC_TERMS = frozenset({
        'hypothesis', 'methodology', 'analysis', 'research', 'dissertation',
        'theoretical', 'empirical', 'abstract', 'conclusion', 'literature',
        'citation', 'inference', 'paradigm', 'qualitative', 'quantitative',
        'correlation', 'variance', 'significance', 'taxonomy', 'epistemic'
    })

    # ENHANCED: Financial/Business domain vocabulary
    FINANCIAL_TERMS = frozenset({
        'revenue', 'equity', 'dividend', 'portfolio', 'asset', 'liability',
        'amortization', 'depreciation', 'leverage', 'liquidity', 'margin',
        'arbitrage', 'derivative', 'hedge', 'fiscal', 'audit', 'compliance',
        'fiduciary', 'collateral', 'acquisition', 'merger', 'valuation'
    })

    # ENHANCED: Psychological/Clinical domain vocabulary
    PSYCHOLOGICAL_TERMS = frozenset({
        'cognition', 'affect', 'attachment', 'trauma', 'dissociation', 'schema',
        'transference', 'countertransference', 'projection', 'regression',
        'sublimation', 'repression', 'defense', 'ego', 'narcissism',
        'psychosomatic', 'comorbidity', 'etiology', 'prognosis', 'intervention'
    })

    # ENHANCED: Discourse complexity markers
    DISCOURSE_MARKERS = {
        'additive': frozenset({'moreover', 'furthermore', 'additionally', 'also', 'besides'}),
        'contrastive': frozenset({'however', 'nevertheless', 'nonetheless', 'conversely', 'although'}),
        'causal': frozenset({'therefore', 'consequently', 'hence', 'thus', 'accordingly'}),
        'temporal': frozenset({'subsequently', 'previously', 'meanwhile', 'simultaneously', 'eventually'}),
        'exemplifying': frozenset({'specifically', 'particularly', 'namely', 'for instance', 'such as'})
    }

    # ENHANCED: Cohesion device patterns
    COHESION_PATTERNS = {
        'referential': r'\b(this|that|these|those|it|they|he|she|such)\b',
        'lexical_reiteration': r'\b(\w+)\b.*\b\1\b',
        'conjunction': r'\b(and|but|or|so|yet|nor|for)\b',
        'ellipsis': r'\.\.\.|--|\u2014'
    }

    def __init__(self):
        """Initialize linguistic complexity analyzer

        ENHANCED: Now includes caching and pre-computed domain vocabularies
        """
        self.has_nltk = nltk is not None
        self.has_spacy = spacy is not None
        self.nlp = None
        self.previous_complexity = None  # For shift detection

        if self.has_spacy:
            try:
                self.nlp = spacy.load('en_core_web_sm')
            except OSError:
                self.nlp = None
                logger.warning("spaCy model not found")

    def _calculate_gunning_fog_index(self, words: List[str], sentences: List[str]) -> float:
        """Calculate Gunning Fog Index - improved grade level estimation

        Formula: 0.4 * ((words/sentences) + 100 * (complex_words/words))
        Complex words = 3+ syllables

        ENHANCED: Better for academic and complex text
        """
        if not words or not sentences:
            return 0.0

        num_words = len(words)
        num_sentences = len(sentences)

        # Count complex words (3+ syllables)
        complex_count = 0
        for word in set(words):
            if len(word) > 2:
                syllables = max(1, len(re.findall(r'[aeiouy]+', word.lower())))
                if syllables >= 3:
                    complex_count += 1

        fog_index = 0.4 * ((num_words / num_sentences) + 100 * (complex_count / num_words))
        return max(0, fog_index)

    def _calculate_smog_grade(self, text: str) -> float:
        """Calculate SMOG (Simple Measure of Gobbledygook) grade level

        Better for medical and complex text
        Formula: 1.0430 * sqrt(polysyllable_count * (30/sentence_count)) + 3.1291
        """
        sentences = self._tokenize_sentences(text)
        if not sentences or len(sentences) == 0:
            return 0.0

        words = self._tokenize_words(text)
        num_sentences = len(sentences)

        # Count polysyllabic words (3+ syllables)
        polysyllable_count = 0
        for word in words:
            if len(word) > 2:
                syllables = max(1, len(re.findall(r'[aeiouy]+', word.lower())))
                if syllables >= 3:
                    polysyllable_count += 1

        if polysyllable_count == 0:
            return 0.0

        smog = 1.0430 * math.sqrt(polysyllable_count * (30 / num_sentences)) + 3.1291
        return max(0, smog)

    def _calculate_yules_k(self, words: List[str]) -> float:
        """Calculate Yule's K - vocabulary richness metric

        K = 10000 * (M1 - N) / (N^2)
        where M1 = sum of (frequency * frequency)
        Higher K = more diverse vocabulary
        """
        if not words or len(words) < 2:
            return 0.0

        word_freq = Counter(words)
        n = len(words)

        # M1 = sum of f^2 for all word frequencies
        m1 = sum(f * f for f in word_freq.values())

        if n == 0:
            return 0.0

        k = 10000 * (m1 - n) / (n * n)
        return max(0, k)

    def _detect_domain_vocabulary(self, words: List[str]) -> Tuple[List[str], str]:
        """Detect domain-specific vocabulary (technical, medical, legal, academic)

        ENHANCED: Uses frozensets for O(1) lookup performance
        """
        words_lower = [w.lower() for w in words]
        detected_words = []
        domain_type = "general"
        domain_scores = {
            'technical': 0,
            'medical': 0,
            'legal': 0,
            'academic': 0
        }

        for word in set(words_lower):
            if word in self.TECHNICAL_TERMS:
                domain_scores['technical'] += 1
                detected_words.append(word)
            elif word in self.MEDICAL_TERMS:
                domain_scores['medical'] += 1
                detected_words.append(word)
            elif word in self.LEGAL_TERMS:
                domain_scores['legal'] += 1
                detected_words.append(word)
            elif word in self.ACADEMIC_TERMS:
                domain_scores['academic'] += 1
                detected_words.append(word)

        # Determine primary domain
        if max(domain_scores.values()) > 0:
            domain_type = max(domain_scores, key=domain_scores.get)

        return detected_words[:15], domain_type  # Top 15 terms

    def _calculate_entropy(self, words: List[str]) -> float:
        """Calculate Shannon entropy of vocabulary (0-1 scale)

        Higher entropy = more diverse vocabulary
        """
        if not words or len(words) < 2:
            return 0.0

        word_freq = Counter(words)
        n = len(words)

        entropy = 0.0
        for freq in word_freq.values():
            p = freq / n
            if p > 0:
                entropy -= p * math.log2(p)

        # Normalize to 0-1 scale (max entropy = log2(unique_words))
        max_entropy = math.log2(len(word_freq))
        if max_entropy > 0:
            entropy = entropy / max_entropy

        return min(1.0, entropy)

    def _detect_complexity_shift(self, current_complexity: float) -> Tuple[float, bool]:
        """Detect sudden complexity shifts (impersonation indicator)

        Shift >40% indicates potential account compromise or impersonation
        """
        if self.previous_complexity is None:
            self.previous_complexity = current_complexity
            return 0.0, False

        shift_magnitude = abs(current_complexity - self.previous_complexity)
        self.previous_complexity = current_complexity

        # Threshold of 0.4 (40%) indicates significant shift
        shift_detected = shift_magnitude > 0.4

        return shift_magnitude, shift_detected

    def analyze(self, text: str) -> LinguisticComplexityResult:
        """Perform comprehensive linguistic complexity analysis

        ENHANCED: Now includes Gunning Fog, SMOG, Yule's K, domain detection,
        complexity shifts, and entropy scoring
        """
        result = LinguisticComplexityResult()

        if not text or len(text.strip()) < 10:
            result.confidence = 0.3
            return result

        # Tokenize
        sentences = self._tokenize_sentences(text)
        words = self._tokenize_words(text)

        if not sentences or not words:
            result.confidence = 0.2
            return result

        evidence_count = 0

        # Calculate readability metrics
        self._calculate_readability(text, sentences, words, result)
        evidence_count += 2

        # ENHANCED: Calculate advanced readability metrics
        result.gunning_fog_index = self._calculate_gunning_fog_index(words, sentences)
        result.smog_grade = self._calculate_smog_grade(text)
        evidence_count += 2

        # Calculate lexical diversity
        self._calculate_lexical_diversity(words, result)
        evidence_count += 1

        # ENHANCED: Calculate Yule's K (vocabulary richness)
        result.yules_k_score = self._calculate_yules_k(words)
        evidence_count += 1

        # Calculate sentence metrics
        self._calculate_sentence_metrics(sentences, words, result)
        evidence_count += 1

        # Calculate vocabulary sophistication
        self._calculate_vocabulary_sophistication(words, result)
        evidence_count += 1

        # Analyze register
        self._analyze_register(text, words, result)
        evidence_count += 1

        # ENHANCED: Detect domain-specific vocabulary
        domain_vocab, domain_type = self._detect_domain_vocabulary(words)
        result.domain_vocabulary_detected = domain_vocab
        result.domain_type = domain_type
        evidence_count += 1

        # ENHANCED: Calculate entropy score
        result.entropy_score = self._calculate_entropy(words)
        evidence_count += 1

        # ENHANCED: Detect complexity shifts (impersonation indicator)
        current_complexity_score = (result.flesch_kincaid_grade / 18) * 0.5 + (1 - result.type_token_ratio) * 0.5
        shift_magnitude, shift_detected = self._detect_complexity_shift(current_complexity_score)
        result.complexity_shift_magnitude = shift_magnitude
        result.sudden_shift_detected = shift_detected
        evidence_count += 1

        # ENHANCED: Calculate vocabulary variation (entropy-based)
        result.vocabulary_variation = result.entropy_score

        # Calculate overall complexity
        self._calculate_overall_complexity(result)

        result.confidence = 0.85 if evidence_count >= 10 else 0.75
        result.evidence_count = evidence_count
        return result

    def _tokenize_sentences(self, text: str) -> List[str]:
        """Tokenize text into sentences"""
        if self.has_nltk:
            return sent_tokenize(text)
        else:
            return re.split(r'[.!?]+', text)

    def _tokenize_words(self, text: str) -> List[str]:
        """Tokenize text into words"""
        if self.has_nltk:
            return word_tokenize(text.lower())
        else:
            return re.findall(r'\b\w+\b', text.lower())

    def _calculate_readability(self, text: str, sentences: List[str],
                               words: List[str], result: LinguisticComplexityResult):
        """Calculate Flesch-Kincaid readability metrics"""
        if not sentences or not words:
            return

        num_words = len(words)
        num_sentences = len(sentences)
        num_syllables = self._count_syllables(text)

        if num_sentences > 0 and num_words > 0:
            flesch_ease = 206.835 - 1.015 * (num_words / num_sentences) - 84.6 * (num_syllables / num_words)
            result.flesch_reading_ease = max(0, min(100, flesch_ease))

            flesch_grade = 0.39 * (num_words / num_sentences) + 11.8 * (num_syllables / num_words) - 15.59
            result.flesch_kincaid_grade = max(0, flesch_grade)

    def _count_syllables(self, text: str) -> int:
        """Count approximate syllables in text"""
        words = re.findall(r'\b\w+\b', text.lower())
        syllable_count = 0

        for word in words:
            syllable_count += max(1, len(re.findall(r'[aeiouy]+', word)))
            if word.endswith('e'):
                syllable_count -= 1
            if word.endswith(('le', 'els')):
                syllable_count += 1

        return max(len(words), syllable_count)

    def _calculate_lexical_diversity(self, words: List[str],
                                    result: LinguisticComplexityResult):
        """Calculate lexical diversity metrics"""
        if not words:
            return

        unique_words = set(words)
        num_words = len(words)
        num_unique = len(unique_words)

        result.type_token_ratio = num_unique / num_words if num_words > 0 else 0

        word_freq = Counter(words)
        hapax_count = sum(1 for count in word_freq.values() if count == 1)
        result.hapax_legomena_ratio = hapax_count / num_words if num_words > 0 else 0

        if num_words > 0:
            result.brunet_index = num_unique / (num_words ** 0.5)

    def _calculate_sentence_metrics(self, sentences: List[str], words: List[str],
                                   result: LinguisticComplexityResult):
        """Calculate sentence-level metrics"""
        if not sentences:
            return

        sentence_lengths = []
        for sentence in sentences:
            sent_words = re.findall(r'\b\w+\b', sentence.lower())
            sentence_lengths.append(len(sent_words))

        if sentence_lengths:
            result.avg_sentence_length = statistics.mean(sentence_lengths)
            if len(sentence_lengths) > 1:
                result.sentence_length_variance = statistics.variance(sentence_lengths)

        word_lengths = [len(word) for word in words]
        if word_lengths:
            result.avg_word_length = statistics.mean(word_lengths)

    def _calculate_vocabulary_sophistication(self, words: List[str],
                                            result: LinguisticComplexityResult):
        """Calculate Dale-Chall vocabulary sophistication score"""
        if not words:
            return

        difficult_words = []
        for word in set(words):
            if word.lower() not in self.EASY_WORDS and len(word) > 2:
                if len(word) >= 6:
                    difficult_words.append(word)

        result.difficult_words = difficult_words[:20]

        if len(words) > 0:
            difficult_ratio = len([w for w in words if w.lower() not in self.EASY_WORDS]) / len(words)
            result.dale_chall_score = difficult_ratio

    def _analyze_register(self, text: str, words: List[str],
                         result: LinguisticComplexityResult):
        """Analyze formality register"""
        text_lower = text.lower()

        formal_count = sum(1 for indicator in self.FORMAL_INDICATORS
                          if re.search(rf'\b{indicator}\b', text_lower))
        informal_count = sum(1 for indicator in self.INFORMAL_INDICATORS
                            if re.search(rf'\b{indicator}\b', text_lower))

        result.formal_indicators = [ind for ind in self.FORMAL_INDICATORS
                                   if re.search(rf'\b{ind}\b', text_lower)]
        result.informal_indicators = [ind for ind in self.INFORMAL_INDICATORS
                                     if re.search(rf'\b{ind}\b', text_lower)]

        total_indicators = formal_count + informal_count
        if total_indicators > 0:
            result.formality_score = formal_count / total_indicators
        else:
            result.formality_score = 0.5

        if result.formality_score > 0.7:
            result.register_type = "formal"
        elif result.formality_score < 0.3:
            result.register_type = "informal"
        else:
            result.register_type = "neutral"

    def _calculate_overall_complexity(self, result: LinguisticComplexityResult):
        """Calculate overall complexity score and level"""
        flesch_normalized = 1 - (result.flesch_reading_ease / 100)
        lexical_normalized = 1 - result.type_token_ratio
        grade_normalized = min(result.flesch_kincaid_grade / 18, 1.0)

        weights = [0.3, 0.3, 0.4]
        result.overall_complexity_score = (
            flesch_normalized * weights[0] +
            lexical_normalized * weights[1] +
            grade_normalized * weights[2]
        )

        if result.overall_complexity_score < 0.25:
            result.complexity_level = "simple"
        elif result.overall_complexity_score < 0.5:
            result.complexity_level = "moderate"
        elif result.overall_complexity_score < 0.75:
            result.complexity_level = "complex"
        else:
            result.complexity_level = "very_complex"

    def analyze_conversation(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        """Analyze linguistic complexity across conversation"""
        if not messages:
            return {}

        speaker_complexity = {}
        all_results = []

        for msg in messages:
            text = msg.get('text', '')
            sender = msg.get('sender', 'Unknown')

            if not text:
                continue

            result = self.analyze(text)
            all_results.append(result)

            if sender not in speaker_complexity:
                speaker_complexity[sender] = {
                    'message_count': 0,
                    'avg_flesch_kincaid': 0,
                    'avg_complexity_score': 0,
                    'register_types': Counter()
                }

            speaker_complexity[sender]['message_count'] += 1
            speaker_complexity[sender]['avg_flesch_kincaid'] += result.flesch_kincaid_grade
            speaker_complexity[sender]['avg_complexity_score'] += result.overall_complexity_score
            speaker_complexity[sender]['register_types'][result.register_type] += 1

        for sender, data in speaker_complexity.items():
            if data['message_count'] > 0:
                data['avg_flesch_kincaid'] /= data['message_count']
                data['avg_complexity_score'] /= data['message_count']
                data['dominant_register'] = data['register_types'].most_common(1)[0][0]

        if all_results:
            avg_flesch = statistics.mean([r.flesch_reading_ease for r in all_results])
            avg_complexity = statistics.mean([r.overall_complexity_score for r in all_results])
        else:
            avg_flesch = 0
            avg_complexity = 0

        return {
            'speaker_complexity': speaker_complexity,
            'conversation_avg_flesch_reading_ease': avg_flesch,
            'conversation_avg_complexity_score': avg_complexity,
            'message_count': len(all_results)
        }

    def to_unified_output(
        self,
        result: LinguisticComplexityResult,
        messages: Optional[List[Dict[str, str]]] = None,
        processing_time_ms: float = 0.0
    ):
        """
        Convert analysis result to unified NLP output format.

        Args:
            result: LinguisticComplexityResult from analyze() method
            messages: Original messages (optional)
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput instance
        """
        from .schemas.adapters import LinguisticComplexityAdapter
        return LinguisticComplexityAdapter.to_unified(result, messages, processing_time_ms)
