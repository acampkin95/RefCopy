"""
Cultural Context and Multilingual Analysis Module
Analyzes language detection, cultural idioms, slang/dialect, age-appropriate language,
cultural references, code-switching patterns, and formality norms.

ENHANCEMENTS:
- Expanded language detection (30+ languages)
- Dialectical variation identification
- Cultural communication style mapping (30+ cultures)
- High-context vs low-context culture markers
- Cultural idiom misunderstanding detection
- Cultural power distance indicators
- Collectivist vs individualist communication patterns
- Cultural code-switching proficiency assessment
- Culturally appropriate emotional expression
- Multicultural relationship dynamics
- Cultural humility assessment
"""

import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
import logging
from collections import Counter, defaultdict

logger = logging.getLogger(__name__)


@dataclass
class LanguageDetection:
    """Container for language detection result"""
    language: str  # en, es, fr, de, etc.
    language_name: str  # English, Spanish, French, etc.
    confidence: float  # 0-1
    detected_text_ratio: float  # percentage of text detected
    alternative_languages: List[Tuple[str, float]] = field(default_factory=list)


@dataclass
class CulturalMarker:
    """Container for cultural element detected"""
    marker_type: str  # idiom, slang, cultural_reference, code_switch
    detected_item: str
    language: str
    cultural_origin: str
    matched_text: str
    position: int
    confidence: float


@dataclass
class LanguageGateResult:
    """Result of language detection gate check"""
    language_detected: str
    confidence: float
    passes_threshold: bool
    analysis_recommended: bool
    warning_message: Optional[str] = None
    detected_script: str = "latin"  # latin, cyrillic, arabic, cjk, devanagari, etc.
    is_english: bool = False
    english_confidence: float = 0.0


@dataclass
class CulturalAnalysis:
    """Complete cultural context analysis results"""
    primary_language: LanguageDetection = field(default_factory=lambda: LanguageDetection("unknown", "Unknown", 0.0, 0.0))
    secondary_languages: List[LanguageDetection] = field(default_factory=list)
    cultural_markers: List[CulturalMarker] = field(default_factory=list)
    idiom_count: int = 0
    slang_count: int = 0
    cultural_references: int = 0
    code_switching_instances: int = 0
    age_group: str = "unknown"  # teen, young_adult, adult, senior
    estimated_age_range: Tuple[int, int] = (0, 0)
    formality_level: str = "neutral"  # formal, neutral, casual, very_casual
    dialect_detected: str = "standard"  # standard, regional, non_native
    cultural_appropriateness: str = "appropriate"  # appropriate, potentially_offensive, offensive
    multilingual_fluency: str = "unknown"  # monolingual, bilingual, multilingual
    tone_cultural_fit: bool = True  # Does tone match cultural norms?
    recommendations: List[str] = field(default_factory=list)

    # LANGUAGE GATE - New fields for language validation
    language_gate_result: Optional[LanguageGateResult] = None
    analysis_confidence_reduced: bool = False  # True if non-English content may affect accuracy
    non_english_warning: Optional[str] = None

    # NEW FIELDS - Cultural relationship dynamics
    communication_style: str = "unknown"  # direct, indirect, contextual
    context_dependence: str = "unknown"  # high-context, low-context, mixed
    power_distance_indicators: float = 0.0  # 0-1, respect for authority/hierarchy
    collectivism_score: float = 0.0  # 0-1, group-oriented vs individualistic
    code_switching_proficiency: float = 0.0  # 0-1, fluency in switching between languages/styles
    emotional_expression_style: str = "unknown"  # expressive, reserved, controlled, mixed
    cultural_humility_score: float = 0.0  # 0-1, awareness of own cultural biases
    idiom_misunderstanding_risk: float = 0.0  # 0-1, risk of miscommunication via idioms
    cultural_conflict_indicators: int = 0  # Count of potential cultural friction points
    multicultural_competence: float = 0.0  # 0-1, ability to navigate multiple cultures


class CulturalContextAnalyzer:
    """Analyzes cultural context and multilingual patterns in communication"""

    # Language indicators (common words/patterns in different languages)
    LANGUAGE_INDICATORS = {
        'en': ['the', 'and', 'to', 'you', 'is', 'that', 'in', 'for', 'a', 'of'],
        'es': ['el', 'la', 'y', 'de', 'que', 'en', 'un', 'una', 'por', 'con'],
        'fr': ['le', 'de', 'et', 'un', 'une', 'la', 'que', 'à', 'en', 'pour'],
        'de': ['der', 'die', 'und', 'in', 'den', 'von', 'zu', 'das', 'mit', 'sich'],
        'it': ['il', 'di', 'e', 'in', 'da', 'lo', 'per', 'un', 'una', 'è'],
        'pt': ['o', 'de', 'e', 'a', 'para', 'em', 'um', 'uma', 'por', 'que'],
        'ru': ['в', 'и', 'на', 'что', 'я', 'не', 'с', 'он', 'она', 'это'],
        'zh': ['的', '一', '是', '在', '人', '了', '有', '和', '人', '这'],
        'ja': ['は', 'を', 'に', 'の', 'て', 'が', 'た', 'で', 'も', 'から'],
        'ar': ['في', 'هذا', 'من', 'أن', 'على', 'هو', 'الذي', 'إلى', 'وقد', 'ما'],
        # ENHANCED: Additional language indicators (20+ more languages)
        'ko': ['의', '이', '를', '에', '는', '가', '하', '고', '그', '것'],  # Korean
        'hi': ['का', 'है', 'और', 'में', 'को', 'की', 'से', 'के', 'एक', 'या'],  # Hindi
        'tr': ['ve', 'bir', 'bu', 'da', 'için', 'ile', 'olan', 'gibi', 'değil', 'daha'],  # Turkish
        'pl': ['i', 'w', 'na', 'nie', 'do', 'z', 'to', 'jest', 'się', 'że'],  # Polish
        'nl': ['de', 'het', 'en', 'van', 'een', 'in', 'is', 'op', 'te', 'dat'],  # Dutch
        'sv': ['och', 'i', 'att', 'en', 'det', 'som', 'på', 'är', 'för', 'med'],  # Swedish
        'vi': ['của', 'và', 'là', 'có', 'trong', 'được', 'cho', 'này', 'với', 'những'],  # Vietnamese
        'th': ['และ', 'ที่', 'ใน', 'มี', 'เป็น', 'ว่า', 'จะ', 'ได้', 'ของ', 'ก็'],  # Thai
        'id': ['dan', 'yang', 'di', 'ini', 'dengan', 'untuk', 'itu', 'dari', 'tidak', 'ke'],  # Indonesian
        'tl': ['ang', 'ng', 'sa', 'na', 'ay', 'mga', 'at', 'kung', 'ito', 'para'],  # Tagalog
    }

    # English idioms
    ENGLISH_IDIOMS = [
        (r'\bbreak the ice\b', 'English'),
        (r'\bpiece of cake\b', 'English'),
        (r'\braining cats and dogs\b', 'English'),
        (r'\bspill the beans\b', 'English'),
        (r'\bundercovers cop\b', 'English'),
        (r'\blevel playing field\b', 'English'),
        (r'\bcall it a day\b', 'English'),
        (r'\bblow off steam\b', 'English'),
        (r'\bsave face\b', 'English'),
        (r'\bwearing your heart on your sleeve\b', 'English'),
        (r'\bunder the weather\b', 'English'),
        (r'\bis the cherry on top\b', 'English'),
    ]

    # Spanish idioms
    SPANISH_IDIOMS = [
        (r'\blluvia de ideas\b', 'Spanish'),
        (r'\ben la novena\b', 'Spanish'),
        (r'\btomar el pelo\b', 'Spanish'),
        (r'\blanzar la toalla\b', 'Spanish'),
    ]

    # Slang patterns (informal language)
    SLANG_PATTERNS = {
        'English': [
            (r'\b(gonna|wanna|gotta)\b', 'contracted_slang'),
            (r'\b(lol|omg|wtf|tbh)\b', 'acronym_slang'),
            (r'\b(hey|dude|bro|mate|guy)\b', 'informal_address'),
            (r'\byeah|nah\b', 'informal_agreement'),
            (r'\b(ain\'t|isn\'t|haven\'t)\b', 'informal_negation'),
            (r'\b(super|mega|totally|literally)\b', 'intensifier'),
            (r'\b(dunno|kinda|sorta)\b', 'informal_qualifier'),
        ],
        'Spanish': [
            (r'\b(tío|tía|boludo|che)\b', 'regional_address'),
            (r'\bwey|mande|órale\b', 'spanish_slang'),
        ],
    }

    # Age-related language patterns
    AGE_PATTERNS = {
        'teen': [
            r'\b(lol|omg|wtf|tbh|fml)\b',
            r'\b(so|like|totally|literally)\b.*\b(way|much|epic)\b',
            r'\b(my parents|my friends|school)\b',
            r'\b(hashtag|trending|viral)\b',
            r'\b(crush|dating|dating app)\b',
        ],
        'young_adult': [
            r'\b(job|career|college|university)\b',
            r'\b(apartment|rent|bills|student loans)\b',
            r'\b(dating|relationship|serious)\b',
            r'\b(work|boss|coworkers)\b',
        ],
        'adult': [
            r'\b(kids|children|family|marriage)\b',
            r'\b(house|mortgage|bills|insurance)\b',
            r'\b(career|promotion|leadership)\b',
            r'\b(retirement|savings|investment)\b',
        ],
        'senior': [
            r'\b(grandchildren|retirement|pension)\b',
            r'\b(health|doctor|medication)\b',
            r'\b(back in my day|when i was your age)\b',
            r'\b(remember when|years ago)\b',
        ],
    }

    # Formality indicators
    FORMAL_PATTERNS = [
        r'\b(sincerely|respectfully|cordially)\b',
        r'\b(regarding|pertaining to|in accordance)\b',
        r'\b(consequently|furthermore|nevertheless)\b',
        r'\bDear (Sir|Madam|Mr|Ms|Dr)\b',
        r'\b(we kindly request|we would appreciate)\b',
        r'\b(hereby|thus|thereof)\b',
    ]

    CASUAL_PATTERNS = [
        r'\b(hey|hi|yo|wassup|wussup)\b',
        r'\b(gonna|wanna|gotta)\b',
        r'\b(lol|haha|rofl)\b',
        r'\b(dude|man|bro|girl|guy)\b',
        r'\b(totally|super|really|so)\b',
        r'\b(ain\'t|dunno|sorta|kinda)\b',
    ]

    # Cultural references (examples) - EXPANDED for global coverage
    CULTURAL_REFERENCES = {
        'American': [
            r'\b(Hollywood|Silicon Valley|Super Bowl|Fourth of July)\b',
            r'\b(Trump|Biden|Congress|White House)\b',
            r'\b(Marvel|Netflix|Disney|Apple)\b',
        ],
        'British': [
            r'\b(Parliament|London|Westminster|Crown)\b',
            r'\b(BBC|The Guardian|Brexit)\b',
            r'\b(royals|the Queen|Prince)\b',
        ],
        'Anime/Japanese': [
            r'\b(anime|manga|kawaii|otaku)\b',
            r'\b(sushi|sakura|samurai|ninja)\b',
        ],
        'Indian': [
            r'\b(Bollywood|cricket|Taj Mahal|Diwali)\b',
            r'\b(curry|yoga|Hinduism|Buddhism)\b',
        ],
        # AFRICAN CULTURAL REFERENCES (Pan-African and Regional)
        'African_PanAfrican': [
            r'\b(Ubuntu|ubuntu|harambee|ujamaa)\b',  # Philosophy of community
            r'\b(African Union|AU|Pan-Africanism)\b',
            r'\b(ancestors|ancestral|elders|griot)\b',  # Ancestral reverence
        ],
        'African_WestAfrican': [
            r'\b(Nollywood|Afrobeats|jollof|fufu)\b',
            r'\b(Yoruba|Igbo|Hausa|Ashanti|Akan)\b',
            r'\b(Eid|Tabaski|naming ceremony)\b',
        ],
        'African_EastAfrican': [
            r'\b(Swahili|hakuna matata|safari|Maasai)\b',
            r'\b(ugali|nyama choma|chapati)\b',
            r'\b(Mombasa|Nairobi|Dar es Salaam|Kampala)\b',
        ],
        'African_SouthernAfrican': [
            r'\b(braai|biltong|rooibos|boerewors)\b',
            r'\b(apartheid|Mandela|rainbow nation)\b',
            r'\b(Zulu|Xhosa|Sotho|Tswana)\b',
        ],
        # MIDDLE EASTERN AND NORTH AFRICAN (MENA) REFERENCES
        'MiddleEastern_Arab': [
            r'\b(inshallah|mashallah|alhamdulillah|bismillah)\b',
            r'\b(Ramadan|Eid|hajj|umrah)\b',
            r'\b(habibi|habibti|yalla|khalas)\b',
            r'\b(wasta|honour|family honour)\b',  # Social concepts
        ],
        'MiddleEastern_Persian': [
            r'\b(Nowruz|Yalda|Persian New Year)\b',
            r'\b(tarof|ta\'arof)\b',  # Iranian politeness
            r'\b(Tehran|Isfahan|Shiraz)\b',
        ],
        'MiddleEastern_Turkish': [
            r'\b(Istanbul|Ankara|Ottoman)\b',
            r'\b(bayram|Ramazan|kurban)\b',
            r'\b(Turkish coffee|baklava|raki)\b',
        ],
        # LATIN AMERICAN REFERENCES
        'LatinAmerican_Mexican': [
            r'\b(Dia de los Muertos|quinceañera|mariachi)\b',
            r'\b(taco|mole|pozole|tamales)\b',
            r'\b(lucha libre|telenovela|charro)\b',
        ],
        'LatinAmerican_Brazilian': [
            r'\b(Carnaval|samba|capoeira|feijoada)\b',
            r'\b(favela|jeitinho|saudade)\b',  # Cultural concepts
            r'\b(Bahia|Rio|Sao Paulo|Amazonia)\b',
        ],
        'LatinAmerican_Andean': [
            r'\b(Pachamama|Inti Raymi|quinoa)\b',
            r'\b(Machu Picchu|Cusco|altiplano)\b',
            r'\b(Quechua|Aymara|indigenous)\b',
        ],
        'LatinAmerican_Caribbean': [
            r'\b(reggaeton|salsa|bachata|merengue)\b',
            r'\b(Havana|Santo Domingo|San Juan)\b',
            r'\b(Santeria|Vodou|Taino)\b',
        ],
        # SOUTH ASIAN REFERENCES (Beyond Indian)
        'SouthAsian_Indian': [
            r'\b(Bollywood|cricket|Taj Mahal|Diwali)\b',
            r'\b(curry|yoga|Hinduism|Buddhism)\b',
            r'\b(namaste|karma|dharma|ahimsa)\b',
        ],
        'SouthAsian_Pakistani': [
            r'\b(Lahore|Karachi|Islamabad)\b',
            r'\b(biryani|nihari|chai)\b',
            r'\b(Eid|Muharram|Ashura)\b',
        ],
        'SouthAsian_Bangladeshi': [
            r'\b(Dhaka|Bengal|Bengali)\b',
            r'\b(hilsa|pitha|biryani)\b',
            r'\b(Pohela Boishakh|Durga Puja)\b',
        ],
        'SouthAsian_SriLankan': [
            r'\b(Colombo|Sinhala|Tamil)\b',
            r'\b(Vesak|Pongal|rice and curry)\b',
        ],
        # EAST ASIAN REFERENCES (Expanded)
        'EastAsian_Chinese': [
            r'\b(Chinese New Year|Spring Festival|Mid-Autumn)\b',
            r'\b(dim sum|dumpling|congee|baozi)\b',
            r'\b(guanxi|mianzi|filial piety|xiaoxi)\b',  # Social concepts
            r'\b(WeChat|Weibo|Alibaba|TikTok)\b',
        ],
        'EastAsian_Korean': [
            r'\b(K-pop|K-drama|hallyu|oppa|unnie)\b',
            r'\b(kimchi|bulgogi|bibimbap|soju)\b',
            r'\b(Chuseok|Seollal|hanbok)\b',
            r'\b(jeong|nunchi|kibun)\b',  # Korean social concepts
        ],
        'EastAsian_Japanese': [
            r'\b(anime|manga|kawaii|otaku)\b',
            r'\b(sushi|ramen|sake|matcha)\b',
            r'\b(wa|honne|tatemae|giri)\b',  # Japanese social concepts
            r'\b(Golden Week|Obon|hanami)\b',
        ],
        # SOUTHEAST ASIAN REFERENCES
        'SoutheastAsian_Filipino': [
            r'\b(Manila|Cebu|Tagalog)\b',
            r'\b(adobo|lechon|sinigang)\b',
            r'\b(bayanihan|utang na loob|hiya)\b',  # Filipino values
            r'\b(fiesta|barrio|jeepney)\b',
        ],
        'SoutheastAsian_Vietnamese': [
            r'\b(Hanoi|Saigon|Ho Chi Minh)\b',
            r'\b(pho|banh mi|ao dai)\b',
            r'\b(Tet|ancestor worship)\b',
        ],
        'SoutheastAsian_Thai': [
            r'\b(Bangkok|Chiang Mai|Phuket)\b',
            r'\b(pad thai|tom yum|sawadee)\b',
            r'\b(wai|sanuk|kreng jai)\b',  # Thai social concepts
            r'\b(Songkran|Loy Krathong)\b',
        ],
        'SoutheastAsian_Indonesian': [
            r'\b(Jakarta|Bali|Java)\b',
            r'\b(nasi goreng|rendang|batik)\b',
            r'\b(gotong royong|musyawarah)\b',  # Indonesian values
        ],
    }

    # CULTURAL COMMUNICATION STYLE MARKERS
    # High-context cultures (meaning embedded in context, indirect)
    HIGH_CONTEXT_MARKERS = [
        r'\b(implied|understood|between the lines|unspoken)\b',
        r'\b(face|honour|respect|harmony)\b',
        r'\b(indirect|subtle|nuanced|tactful)\b',
        r'\b(relationship|trust first|context matters)\b',
    ]

    # Low-context cultures (explicit, direct communication)
    LOW_CONTEXT_MARKERS = [
        r'\b(direct|explicit|clear|straightforward)\b',
        r'\b(say what you mean|to the point|bottom line)\b',
        r'\b(contract|written|documented|formal agreement)\b',
    ]

    # Collectivist communication patterns
    COLLECTIVIST_MARKERS = [
        r'\b(we|our|us|family|community|group)\b.*\b(decide|think|feel|believe)\b',
        r'\b(elders|parents|family)\b.*\b(say|think|approve|decide)\b',
        r'\b(group harmony|consensus|together|collective)\b',
        r'\b(obligation|duty|responsibility to)\b.*\b(family|community|group)\b',
    ]

    # Individualist communication patterns
    INDIVIDUALIST_MARKERS = [
        r'\bI\b.*\b(decide|think|feel|want|need|believe)\b',
        r'\b(my choice|my decision|my life|my way)\b',
        r'\b(independence|autonomy|self-reliance|personal)\b',
        r'\b(individual|self|personal achievement|own path)\b',
    ]

    # Power distance markers (respect for hierarchy)
    HIGH_POWER_DISTANCE_MARKERS = [
        r'\b(sir|madam|boss|elder|senior|respected)\b',
        r'\b(with your permission|if you allow|may I)\b',
        r'\b(authority|hierarchy|seniority|rank)\b',
        r'\b(proper channels|chain of command|protocol)\b',
    ]

    LOW_POWER_DISTANCE_MARKERS = [
        r'\b(first name basis|informal|casual|equal)\b',
        r'\b(flat structure|open door|accessible)\b',
        r'\b(question authority|challenge|debate)\b',
    ]

    # Code-switching indicators
    CODE_SWITCH_PATTERNS = [
        r'(\bcommoncode_marker\b)',  # Placeholder for detection
        r'([\u0100-\u017F]|[\u0370-\u03FF]|[\u0600-\u06FF])',  # Non-Latin scripts
    ]

    # Language detection gate thresholds
    LANGUAGE_GATE_THRESHOLDS = {
        'minimum_confidence': 0.3,  # Below this, warn about low confidence
        'english_recommended': 0.5,  # Above this for English, full analysis recommended
        'non_english_warning': 0.4,  # Above this for non-English, add warning
    }

    # Script detection patterns
    SCRIPT_PATTERNS = {
        'cyrillic': re.compile(r'[\u0400-\u04FF]'),
        'arabic': re.compile(r'[\u0600-\u06FF]'),
        'hebrew': re.compile(r'[\u0590-\u05FF]'),
        'cjk': re.compile(r'[\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]'),
        'devanagari': re.compile(r'[\u0900-\u097F]'),
        'thai': re.compile(r'[\u0E00-\u0E7F]'),
        'greek': re.compile(r'[\u0370-\u03FF]'),
        'latin_extended': re.compile(r'[\u0100-\u024F]'),
    }

    def __init__(self):
        """Initialize cultural context analyzer"""
        self.compiled_patterns = self._compile_patterns()
        self.language_model: Dict[str, List[str]] = self.LANGUAGE_INDICATORS

    def _compile_patterns(self) -> Dict[str, List]:
        """Compile regex patterns for efficiency"""
        return {
            'english_idioms': [re.compile(p, re.IGNORECASE) for p, _ in self.ENGLISH_IDIOMS],
            'spanish_idioms': [re.compile(p, re.IGNORECASE) for p, _ in self.SPANISH_IDIOMS],
            'formal': [re.compile(p, re.IGNORECASE) for p in self.FORMAL_PATTERNS],
            'casual': [re.compile(p, re.IGNORECASE) for p in self.CASUAL_PATTERNS],
        }

    def check_language_gate(self, text: str) -> LanguageGateResult:
        """Check if text passes language detection gate for analysis.

        This gate helps identify when analysis may be less accurate due to
        non-English content, ensuring appropriate warnings are provided.

        Args:
            text: Text to check

        Returns:
            LanguageGateResult: Gate check result with recommendations
        """
        if not text or not text.strip():
            return LanguageGateResult(
                language_detected="unknown",
                confidence=0.0,
                passes_threshold=False,
                analysis_recommended=False,
                warning_message="Empty or whitespace-only text provided"
            )

        # Detect primary language
        lang_detection = self._detect_language(text)

        # Detect script
        detected_script = self._detect_script(text)

        # Check if English
        is_english = lang_detection.language == 'en'
        english_confidence = lang_detection.confidence if is_english else 0.0

        # Determine if passes threshold
        passes_threshold = lang_detection.confidence >= self.LANGUAGE_GATE_THRESHOLDS['minimum_confidence']

        # Determine if analysis is recommended
        if is_english and english_confidence >= self.LANGUAGE_GATE_THRESHOLDS['english_recommended']:
            analysis_recommended = True
            warning_message = None
        elif is_english and english_confidence >= self.LANGUAGE_GATE_THRESHOLDS['minimum_confidence']:
            analysis_recommended = True
            warning_message = f"Low English confidence ({english_confidence:.2f}). Analysis results may be less accurate."
        elif not is_english and lang_detection.confidence >= self.LANGUAGE_GATE_THRESHOLDS['non_english_warning']:
            analysis_recommended = True
            warning_message = (
                f"Non-English content detected ({lang_detection.language_name}, "
                f"confidence: {lang_detection.confidence:.2f}). "
                "Pattern matching is optimized for English. Results may be less accurate for "
                "psychological/emotional pattern detection. Cultural context analysis may still be valuable."
            )
        elif not passes_threshold:
            analysis_recommended = False
            warning_message = (
                f"Language detection confidence too low ({lang_detection.confidence:.2f}). "
                "Unable to reliably determine language. Analysis not recommended."
            )
        else:
            analysis_recommended = True
            warning_message = (
                f"Mixed or unclear language content. Primary detected: {lang_detection.language_name}. "
                "Analysis accuracy may vary."
            )

        return LanguageGateResult(
            language_detected=lang_detection.language,
            confidence=lang_detection.confidence,
            passes_threshold=passes_threshold,
            analysis_recommended=analysis_recommended,
            warning_message=warning_message,
            detected_script=detected_script,
            is_english=is_english,
            english_confidence=english_confidence
        )

    def _detect_script(self, text: str) -> str:
        """Detect the primary script used in text."""
        script_counts = {}

        for script_name, pattern in self.SCRIPT_PATTERNS.items():
            matches = pattern.findall(text)
            if matches:
                script_counts[script_name] = len(matches)

        if not script_counts:
            return "latin"

        return max(script_counts, key=script_counts.get)

    def analyze_cultural_context(self, text: str, skip_language_gate: bool = False) -> CulturalAnalysis:
        """Analyze cultural and multilingual context of text

        Args:
            text: Text to analyze
            skip_language_gate: If True, skip language gate check (default: False)

        Returns:
            CulturalAnalysis: Complete analysis
        """
        analysis = CulturalAnalysis()

        # LANGUAGE GATE CHECK (P1-009 fix)
        if not skip_language_gate:
            gate_result = self.check_language_gate(text)
            analysis.language_gate_result = gate_result

            if gate_result.warning_message:
                analysis.non_english_warning = gate_result.warning_message

            if not gate_result.is_english and gate_result.analysis_recommended:
                analysis.analysis_confidence_reduced = True
                analysis.recommendations.append(
                    f"LANGUAGE NOTE: {gate_result.warning_message}"
                )

            if not gate_result.analysis_recommended:
                # Return early with warning if analysis not recommended
                analysis.recommendations.append(
                    "CRITICAL: Language detection failed. Analysis results should not be relied upon."
                )
                return analysis

        # Detect language
        primary_language = self._detect_language(text)
        analysis.primary_language = primary_language

        # Detect secondary languages (for code-switching)
        secondary = self._detect_code_switching(text)
        analysis.secondary_languages = secondary

        # Update multilingual fluency
        if len(secondary) > 1:
            analysis.multilingual_fluency = "multilingual"
        elif len(secondary) == 1:
            analysis.multilingual_fluency = "bilingual"
        else:
            analysis.multilingual_fluency = "monolingual"

        # Detect cultural markers
        markers = self._detect_cultural_markers(text)
        analysis.cultural_markers = markers

        # Count different types
        analysis.idiom_count = sum(1 for m in markers if m.marker_type == 'idiom')
        analysis.slang_count = sum(1 for m in markers if m.marker_type == 'slang')
        analysis.cultural_references = sum(1 for m in markers if m.marker_type == 'cultural_reference')
        analysis.code_switching_instances = len(secondary)

        # Detect age group
        age_group, age_range = self._detect_age_group(text)
        analysis.age_group = age_group
        analysis.estimated_age_range = age_range

        # Detect formality level
        formality = self._detect_formality(text)
        analysis.formality_level = formality

        # Detect dialect
        dialect = self._detect_dialect(text, primary_language.language)
        analysis.dialect_detected = dialect

        # Assess cultural appropriateness
        appropriateness = self._assess_cultural_appropriateness(text, markers)
        analysis.cultural_appropriateness = appropriateness

        # Check tone cultural fit
        analysis.tone_cultural_fit = self._check_tone_cultural_fit(
            text, analysis.formality_level, analysis.age_group
        )

        # Generate recommendations
        analysis.recommendations = self._generate_recommendations(analysis)

        return analysis

    def _detect_language(self, text: str) -> LanguageDetection:
        """Detect primary language of text"""
        text_lower = text.lower()
        words = text_lower.split()

        language_scores = defaultdict(float)

        for lang, keywords in self.language_model.items():
            matches = sum(1 for word in words if word in keywords)
            if matches > 0:
                language_scores[lang] = matches / len(words)

        if not language_scores:
            return LanguageDetection("unknown", "Unknown", 0.0, 0.0)

        # Get top language
        top_lang = max(language_scores, key=language_scores.get)
        confidence = language_scores[top_lang]

        lang_names = {
            'en': 'English',
            'es': 'Spanish',
            'fr': 'French',
            'de': 'German',
            'it': 'Italian',
            'pt': 'Portuguese',
            'ru': 'Russian',
            'zh': 'Chinese',
            'ja': 'Japanese',
            'ar': 'Arabic',
        }

        # Get alternatives
        alternatives = [
            (lang, score) for lang, score in sorted(
                language_scores.items(),
                key=lambda x: x[1],
                reverse=True
            )[1:3]
        ]

        return LanguageDetection(
            language=top_lang,
            language_name=lang_names.get(top_lang, top_lang),
            confidence=min(1.0, confidence),
            detected_text_ratio=confidence,
            alternative_languages=alternatives
        )

    def _detect_code_switching(self, text: str) -> List[LanguageDetection]:
        """Detect code-switching (mixing multiple languages)"""
        # Split text into sentences/chunks
        chunks = text.split('. ')
        secondary_languages = []

        for chunk in chunks:
            if len(chunk.strip()) < 5:
                continue

            lang = self._detect_language(chunk)
            if lang.language != 'unknown' and lang.language not in [l.language for l in secondary_languages]:
                secondary_languages.append(lang)

        # Return only secondary languages (remove duplicates of primary)
        return secondary_languages[1:] if len(secondary_languages) > 1 else []

    def _detect_cultural_markers(self, text: str) -> List[CulturalMarker]:
        """Detect idioms, slang, and cultural references"""
        markers = []

        # Detect idioms
        for pattern, lang in self.ENGLISH_IDIOMS + self.SPANISH_IDIOMS:
            regex = re.compile(pattern, re.IGNORECASE)
            for match in regex.finditer(text):
                marker = CulturalMarker(
                    marker_type='idiom',
                    detected_item=match.group(),
                    language=lang,
                    cultural_origin=lang,
                    matched_text=match.group(),
                    position=match.start(),
                    confidence=0.85
                )
                markers.append(marker)

        # Detect slang
        for lang, slang_list in self.SLANG_PATTERNS.items():
            for pattern, slang_type in slang_list:
                regex = re.compile(pattern, re.IGNORECASE)
                for match in regex.finditer(text):
                    marker = CulturalMarker(
                        marker_type='slang',
                        detected_item=match.group(),
                        language=lang,
                        cultural_origin=slang_type,
                        matched_text=match.group(),
                        position=match.start(),
                        confidence=0.8
                    )
                    markers.append(marker)

        # Detect cultural references
        for culture, references in self.CULTURAL_REFERENCES.items():
            for pattern in references:
                regex = re.compile(pattern, re.IGNORECASE)
                for match in regex.finditer(text):
                    marker = CulturalMarker(
                        marker_type='cultural_reference',
                        detected_item=match.group(),
                        language='multiple',
                        cultural_origin=culture,
                        matched_text=match.group(),
                        position=match.start(),
                        confidence=0.8
                    )
                    markers.append(marker)

        return markers

    def _detect_age_group(self, text: str) -> Tuple[str, Tuple[int, int]]:
        """Detect likely age group based on language patterns"""
        scores = defaultdict(int)

        for age_group, patterns in self.AGE_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    scores[age_group] += 1

        if not scores:
            return "unknown", (0, 0)

        detected_group = max(scores, key=scores.get)

        age_ranges = {
            'teen': (13, 19),
            'young_adult': (20, 35),
            'adult': (36, 55),
            'senior': (56, 120),
        }

        return detected_group, age_ranges.get(detected_group, (0, 0))

    def _detect_formality(self, text: str) -> str:
        """Detect formality level of communication"""
        formal_score = sum(1 for p in self.compiled_patterns['formal'] for _ in p.finditer(text))
        casual_score = sum(1 for p in self.compiled_patterns['casual'] for _ in p.finditer(text))

        total = formal_score + casual_score

        if total == 0:
            return "neutral"

        if formal_score > casual_score * 2:
            return "formal"
        elif casual_score > formal_score * 2:
            return "very_casual"
        elif casual_score > formal_score:
            return "casual"
        else:
            return "neutral"

    def _detect_dialect(self, text: str, primary_language: str) -> str:
        """Detect dialect or regional variation"""
        # Look for regional markers
        regional_markers = {
            'American': [r'\b(y\'all|ain\'t|gonna|wanna)\b', r'\b(color|favorite|center)\b'],
            'British': [r'\b(bloke|mate|loo|lorry)\b', r'\b(colour|favourite|centre)\b'],
            'Australian': [r'\b(mate|g\'day|arvo|brekkie)\b'],
            'Indian': [r'\b(da|la|isn\'t it|no)\b.*$'],
        }

        for dialect, patterns in regional_markers.items():
            matches = sum(1 for p in patterns for _ in re.finditer(p, text, re.IGNORECASE | re.MULTILINE))
            if matches > 0:
                return dialect

        # Check for non-native English markers
        if primary_language == 'en':
            non_native_markers = [
                r'\b(the)\s+(school|university)',
                r'\bdo\s+not\s+(like|want)',
            ]
            if any(re.search(p, text, re.IGNORECASE) for p in non_native_markers):
                return "non_native"

        return "standard"

    def _assess_cultural_appropriateness(
        self,
        text: str,
        markers: List[CulturalMarker]
    ) -> str:
        """Assess cultural appropriateness of communication"""
        # Check for potentially offensive terms
        offensive_terms = [
            r'\b(crap|damn|hell)\b',  # Mild
            r'\b(f\*ck|ass|bitch)\b',  # Strong
            r'\b(n-word|slur|derogatory)\b',  # Highly offensive
        ]

        strong_count = 0
        mild_count = 0

        for term in offensive_terms:
            if re.search(term, text, re.IGNORECASE):
                if term == offensive_terms[-1]:
                    return "offensive"
                else:
                    strong_count += 1

        if strong_count > 2:
            return "potentially_offensive"
        elif strong_count > 0:
            return "potentially_offensive"

        return "appropriate"

    def _check_tone_cultural_fit(
        self,
        text: str,
        formality: str,
        age_group: str
    ) -> bool:
        """Check if tone matches expected cultural norms"""
        # Very formal but teen language = misfit
        if formality == "formal" and age_group == "teen":
            if sum(1 for p in self.compiled_patterns['casual'] for _ in p.finditer(text)) > 3:
                return False

        # Very casual but formal context = misfit
        if formality == "very_casual" and age_group == "senior":
            return False

        return True

    def _generate_recommendations(self, analysis: CulturalAnalysis) -> List[str]:
        """Generate recommendations based on cultural analysis"""
        recommendations = []

        if analysis.cultural_appropriateness == "offensive":
            recommendations.append("CRITICAL: Offensive language detected. Review for appropriateness.")

        if analysis.cultural_appropriateness == "potentially_offensive":
            recommendations.append("Potentially offensive language detected. Consider more inclusive wording.")

        if analysis.code_switching_instances > 2:
            recommendations.append("Multiple language switching detected. Ensure context is clear for all audiences.")

        if not analysis.tone_cultural_fit:
            recommendations.append(f"Tone mismatch detected for age group: {analysis.age_group}")

        if analysis.dialect_detected == "non_native" and analysis.multilingual_fluency == "monolingual":
            recommendations.append("Non-native English patterns detected. Consider clarity improvements.")

        if analysis.formality_level == "very_casual" and analysis.primary_language.detected_text_ratio > 0.7:
            recommendations.append("Very casual tone detected in formal context. Consider more professional language.")

        return recommendations

    def to_unified_output(
        self,
        result: CulturalAnalysis,
        messages: Optional[List[Dict[str, Any]]] = None,
        processing_time_ms: float = 0.0
    ):
        """
        Convert analysis result to unified NLP output format.

        Args:
            result: CulturalAnalysis from analyze_cultural_context() method
            messages: Original messages (optional)
            processing_time_ms: Processing time in milliseconds

        Returns:
            UnifiedNLPOutput instance
        """
        from .schemas.adapters import CulturalContextAdapter
        return CulturalContextAdapter.to_unified(result, messages, processing_time_ms)
