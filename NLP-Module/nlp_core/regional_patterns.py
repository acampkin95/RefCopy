"""
Regional Language Pattern Integration Module
=============================================

Integrates Australian, British, and International English variants into NLP passes
to address bias/fairness concerns and improve accuracy across demographics.

Based on research from: reference/research/regional-language-patterns.py

References:
- Professor 2 (Forensic) Peer Review: Bias assessment across demographics required
- Regional language pattern research (Australian/British/US variants)
- Cultural context analysis for improved false negative prevention
"""

import re
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class RegionalDetection:
    """Results of regional language detection"""
    region: str  # 'australian', 'british', 'american', 'generic'
    confidence: float  # 0-1
    indicators_found: List[str]


class RegionalPatternLibrary:
    """
    Regional pattern integration for NLP passes

    Provides Australian and British English variants for:
    - PTSD/trauma patterns
    - Negation patterns
    - Temporal expressions
    - Severity indicators
    - Colloquial mental health expressions
    """

    # ========================================================================
    # REGIONAL TRAUMA PATTERNS (for trauma_language_detector.py)
    # ========================================================================

    AUSTRALIAN_TRAUMA_EXPOSURE = {
        'car_accident_au': [
            r'\b(?:car(?:e?\s+)?crash|smash|prang|ute\s+crash|multi\-?vehicle\s+incident)\b',
            r'\b(?:hit by|T-boned|rolled\s+(?:the|a)\s+(?:car|ute))\b',
            r'\b(?:cracked up|totaled|wrapped\s+(?:around|into))\s+(?:tree|pole|wall)\b',
            r'\b(?:came\s+off|crashed\s+(?:off|through))\s+(?:the\s+)?road\b'
        ],
        'bushfire_trauma': [
            r'\b(?:bushfire|bush\s+fire|wildfire|scrub\s+fire|grassfire|grass\s+fire)\b',
            r'\b(?:lost\s+(?:home|house)|property\s+destroyed|evacuated\s+(?:from\s+)?(?:house|home))\b',
            r'\b(?:got\s+out|fled|escaped)(?:\s+(?:with\s+)?(?:just\s+)?)?(?:clothes|lives)\b',
            r'\b(?:watched\s+(?:our|my|the)\s+(?:home|house)|everything\s+burn)\b'
        ],
        'assault_au': [
            r'\b(?:king\s+hit|one\s+punch|bashed|belted|flogged|smacked|clocked|worked\s+over)\b',
            r'\b(?:ganged\s+up|set\s+(?:upon|on)|jumped|ambushed)\b',
            r'\b(?:glassed|bottled|crowned)\b',
        ]
    }

    BRITISH_TRAUMA_EXPOSURE = {
        'road_accident_uk': [
            r'\b(?:road\s+traffic\s+accident|RTA|motor\s+accident|motorway\s+pileup)\b',
            r'\b(?:lorry|truck)(?:\s+(?:crash|hit|collision))\b',
            r'\b(?:hit\s+by\s+a?\s+(?:car|vehicle|bus|train))\b',
            r'\b(?:rolled\s+over|overturned|jackknifed)\b'
        ],
        'transport_trauma_uk': [
            r'\b(?:train\s+crash|railway\s+accident|derailment)\b',
            r'\b(?:tube|underground|subway)(?:\s+(?:accident|incident|crash))\b',
            r'\b(?:stampede|crush|crowd\s+surge)\b'
        ],
        'assault_uk': [
            r'\b(?:mugged|attacked|set\s+upon|assaulted)\b',
            r'\b(?:knife\s+(?:attack|crime)|stabbed|slashed)\b',
            r'\b(?:beaten\s+(?:senseless|to\s+(?:a\s+)?pulp|half\s+to\s+death))\b'
        ]
    }

    INTRUSION_REGIONAL = {
        'nightmares_au': [
            r'\b(?:waking\s+(?:up\s+)?(?:screaming|sweating|in\s+a\s+cold\s+sweat))\b',
            r'\b(?:can\'t|can\'t\s+remember|having\s+trouble)(?:\s+(?:sleeping|getting\s+back\s+to\s+sleep))\b',
        ],
        'flashbacks_uk': [
            r'\b(?:transported\s+back|thrown\s+back)\b',
            r'\b(?:dissociate|zoned\s+out|not\s+present|spacing\s+out)\b'
        ]
    }

    AVOIDANCE_REGIONAL = {
        'avoiding_places_au': [
            r'\b(?:won\'t|don\'t|refuse\s+to)(?:\s+(?:go|drive|travel)).*?(?:where|place|road|street|area)\b',
            r'\b(?:takes\s+(?:longer|the\s+long\s+way|a\s+detour))\b'
        ],
        'avoiding_places_uk': [
            r'\b(?:takes\s+(?:the\s+long\s+way|a\s+roundabout\s+route))\b',
            r'\b(?:hasn\'t\s+been\s+(?:back|there)|haven\'t\s+set\s+foot)\b'
        ]
    }

    # ========================================================================
    # REGIONAL NEGATION PATTERNS (for shared/assertion_detector.py)
    # ========================================================================

    AUSTRALIAN_NEGATION = {
        'explicit_deny_au': [
            r'\b(?:nah|nah mate|no worries|not at all)\b',
            r'\b(?:not\s+(?:a\s+)?(?:chance|hope))\b',
            r'\b(?:no\s+way(?:\s+(?:mate|jose))?)\b',
            r'\b(?:fair\s+dinkum.*?(?:no|not))\b',
        ],
        'temporal_negation_au': [
            r'\b(?:not\s+(?:anymore|any\s+more)|not\s+these\s+days|used\s+to\s+but\s+(?:not|no\s+longer))\b',
            r'\b(?:doesn\'t\s+happen|haven\'t\s+had)(?:\s+(?:it|that))\s+(?:in|for)\s+(?:ages|ages|years)\b',
            r'\b(?:bloody\s+ages?|fair\s+bit\s+of\s+time)(?:\s+(?:since|ago))\b'
        ]
    }

    BRITISH_NEGATION = {
        'explicit_deny_uk': [
            r'\b(?:absolutely\s+not|certainly\s+not|not\s+(?:in\s+the\s+least|remotely))\b',
            r'\b(?:nothing\s+(?:of\s+the\s+)?sort|perish\s+the\s+thought)\b',
            r'\b(?:not\s+on\s+your\s+(?:nelly|life))\b',
        ],
        'temporal_negation_uk': [
            r'\b(?:ages\s+(?:ago|since)|donkey\'s?\s+years|yonks)\b',
            r'\b(?:not\s+for\s+ages|not\s+in\s+ages|hadn\'t\s+(?:done|happened))\b',
        ]
    }

    # ========================================================================
    # REGIONAL TEMPORAL PATTERNS (for shared/temporal_normalizer.py)
    # ========================================================================

    AUSTRALIAN_TEMPORAL = {
        'vague_duration_au': [
            r'\b(?:bloody\s+ages|ages?\s+(?:ago|back|since))\b',
            r'\b(?:donkey\'s?\s+years|haven\'t\s+(?:seen|heard)\s+(?:it\s+)?in\s+(?:donkey\'s?|yonks))\b',
            r'\b(?:good\s+while\s+(?:ago|back)|fair\s+while)\b'
        ],
        'recent_duration_au': [
            r'\b(?:the\s+other\s+(?:day|week|month))\b',
            r'\b(?:last\s+(?:arvo|weekend|easter))\b',
        ],
        'chronic_duration_au': [
            r'\b(?:since\s+(?:I\s+was\s+|I\'ve\s+been)\s+(?:young|a\s+kid|little))\b',
            r'\b(?:been\s+like\s+this\s+(?:forever|all\s+my\s+life))\b',
            r'\b(?:through\s+(?:high\s+school|uni|university|my\s+(?:whole\s+)?life))\b'
        ]
    }

    BRITISH_TEMPORAL = {
        'vague_duration_uk': [
            r'\b(?:ages|yonks|donkey\'s?\s+years?)\b',
            r'\b(?:absolute\s+(?:ages|yonks)|quite\s+a\s+(?:long\s+)?while)\b',
        ],
        'recent_duration_uk': [
            r'\b(?:the\s+other\s+(?:day|week|month)|just\s+(?:the\s+other\s+)?day)\b',
            r'\b(?:only\s+(?:recently|the\s+other\s+day|just\s+now))\b',
        ],
        'chronic_duration_uk': [
            r'\b(?:since\s+(?:childhood|school|university|a\s+child))\b',
            r'\b(?:my\s+whole\s+life|forever|as\s+long\s+as\s+I\s+can\s+remember)\b',
        ]
    }

    # ========================================================================
    # REGIONAL SEVERITY PATTERNS (for shared/severity_scorer.py)
    # ========================================================================

    AUSTRALIAN_SEVERITY = {
        'severe_depression_au': [
            r'\b(?:absolutely\s+(?:stuffed|buggered|destroyed))\b',
            r'\b(?:total\s+(?:basket\s+case|mess|wreck))\b',
            r'\b(?:completely\s+(?:lost it|gone|off\s+(?:my\s+)?head))\b',
            r'\b(?:bloody\s+(?:useless|hopeless|couldn\'t\s+(?:care|be\s+bothered)))\b',
            r'\b(?:hitting\s+(?:rock\s+bottom|the\s+deck)|going\s+under)\b'
        ],
        'severe_anxiety_au': [
            r'\b(?:going\s+(?:mental|troppo|loopy|mad))\b',
            r'\b(?:absolutely\s+freaking|completely\s+(?:lost it|out\s+of\s+it))\b',
            r'\b(?:wound\s+(?:up|tighter|than\s+a\s+coiled\s+spring))\b'
        ],
        'mild_depression_au': [
            r'\b(?:bit\s+(?:down|flat|off|blue))\b',
            r'\b(?:not\s+quite\s+myself|not\s+firing\s+on\s+all\s+cylinders)\b',
            r'\b(?:a\s+bit\s+(?:rough|dusty)|rough\s+trot)\b',
        ]
    }

    BRITISH_SEVERITY = {
        'severe_depression_uk': [
            r'\b(?:absolutely\s+(?:shattered|destroyed|done\s+in))\b',
            r'\b(?:completely\s+(?:fallen\s+apart|going\s+under|at\s+my\s+wit\'s\s+end))\b',
            r'\b(?:rock\s+bottom|hit\s+the\s+wall|absolutely\s+broken)\b',
        ],
        'severe_anxiety_uk': [
            r'\b(?:absolutely\s+(?:terrified|petrified|panicked))\b',
            r'\b(?:can\'t\s+catch\s+(?:my\s+)?breath|heart\'s\s+racing|completely\s+undone)\b',
            r'\b(?:at\s+my\s+wit\'s\s+end|can\'t\s+stand\s+it)\b'
        ],
        'mild_depression_uk': [
            r'\b(?:a\s+bit\s+(?:down|low|blue|rough))\b',
            r'\b(?:not\s+quite\s+myself|feeling\s+a\s+bit\s+peaky)\b',
            r'\b(?:bit\s+of\s+a\s+rough\s+patch|going\s+through\s+it)\b',
        ]
    }

    # ========================================================================
    # REGIONAL COLLOQUIAL PATTERNS (for shared/semantic_analyzer.py)
    # ========================================================================

    AUSTRALIAN_COLLOQUIAL = {
        'depression_au': [
            r'\b(?:feeling\s+flat|flat\s+as|totally\s+flat)\b',
            r'\b(?:lost\s+the\s+plot|lost\s+my\s+marbles|gone\s+troppo)\b',
            r'\b(?:not\s+right|bit\s+wonky|off\s+the\s+rails)\b',
            r'\b(?:bag\s+of\s+nerves|basket\s+case|total\s+mess)\b',
            r'\b(?:in\s+a\s+dark\s+place|dark\s+thoughts|feeling\s+dark)\b',
        ],
        'anxiety_au': [
            r'\b(?:going\s+(?:mental|loopy|round\s+the\s+twist|troppo))\b',
            r'\b(?:head\'s\s+(?:spinning|spinning\s+out)|mind\'s\s+racing)\b',
            r'\b(?:wound\s+(?:up|tighter\s+than|like\s+a\s+coiled\s+spring))\b',
        ]
    }

    BRITISH_COLLOQUIAL = {
        'depression_uk': [
            r'\b(?:feeling\s+(?:low|blue|down\s+in\s+the\s+dumps))\b',
            r'\b(?:completely\s+knackered|absolutely\s+shattered|wrung\s+out)\b',
            r'\b(?:can\'t\s+face\s+(?:anything|the\s+day|going\s+out))\b',
            r'\b(?:bit\s+of\s+a\s+dark\s+cloud|dark\s+thoughts|gloomy)\b',
        ],
        'anxiety_uk': [
            r'\b(?:all\s+on\s+edge|completely\s+wound\s+up|wound\s+tight)\b',
            r'\b(?:mind\'s\s+racing|head\'s\s+all\s+over\s+the\s+place)\b',
            r'\b(?:going\s+round\s+the\s+bend|round\s+the\s+twist|losing\s+it)\b',
        ]
    }

    # ========================================================================
    # REGION DETECTION
    # ========================================================================

    @staticmethod
    def detect_region(text: str) -> RegionalDetection:
        """Detect likely region from language patterns"""
        au_indicators = [
            r'\b(?:mate|reckon|g\'day|no\s+worries|arvo|ute|servo)\b',
            r'\b(?:bloody|fair\s+dinkum|crook|agro)\b',
            r'\b(?:bushfire|rip\s+current)\b'
        ]

        uk_indicators = [
            r'\b(?:mate|cheers|lovely|brilliant|fab|blimey)\b',
            r'\b(?:lorry|boot|flat|lift|tube)\b',
            r'\b(?:ages|yonks|donkey\'s?\s+years)\b'
        ]

        au_found = []
        uk_found = []

        for pattern in au_indicators:
            matches = re.findall(pattern, text, re.IGNORECASE)
            au_found.extend(matches)

        for pattern in uk_indicators:
            matches = re.findall(pattern, text, re.IGNORECASE)
            uk_found.extend(matches)

        au_count = len(au_found)
        uk_count = len(uk_found)

        if au_count > uk_count and au_count > 0:
            return RegionalDetection(
                region='australian',
                confidence=min(0.9, 0.5 + (au_count * 0.1)),
                indicators_found=au_found
            )
        elif uk_count > au_count and uk_count > 0:
            return RegionalDetection(
                region='british',
                confidence=min(0.88, 0.5 + (uk_count * 0.1)),
                indicators_found=uk_found
            )
        elif au_count > 0 or uk_count > 0:
            return RegionalDetection(
                region='international',
                confidence=0.70,
                indicators_found=au_found + uk_found
            )
        else:
            return RegionalDetection(
                region='generic',
                confidence=0.80,
                indicators_found=[]
            )

    @staticmethod
    def get_regional_confidence_multiplier(region: str) -> float:
        """Get confidence multiplier for regional pattern matches"""
        multipliers = {
            'australian': 0.90,
            'british': 0.88,
            'american': 0.85,
            'international': 0.82,
            'generic': 0.80
        }
        return multipliers.get(region, 0.80)

    @staticmethod
    def get_trauma_patterns_by_region(region: str) -> List[str]:
        """Get trauma exposure patterns for specific region"""
        lib = RegionalPatternLibrary

        if region == 'australian':
            return (
                lib.AUSTRALIAN_TRAUMA_EXPOSURE.get('car_accident_au', []) +
                lib.AUSTRALIAN_TRAUMA_EXPOSURE.get('bushfire_trauma', []) +
                lib.AUSTRALIAN_TRAUMA_EXPOSURE.get('assault_au', []) +
                lib.INTRUSION_REGIONAL.get('nightmares_au', []) +
                lib.AVOIDANCE_REGIONAL.get('avoiding_places_au', [])
            )
        elif region == 'british':
            return (
                lib.BRITISH_TRAUMA_EXPOSURE.get('road_accident_uk', []) +
                lib.BRITISH_TRAUMA_EXPOSURE.get('transport_trauma_uk', []) +
                lib.BRITISH_TRAUMA_EXPOSURE.get('assault_uk', []) +
                lib.INTRUSION_REGIONAL.get('flashbacks_uk', []) +
                lib.AVOIDANCE_REGIONAL.get('avoiding_places_uk', [])
            )
        else:
            return []  # Use standard patterns

    @staticmethod
    def get_negation_patterns_by_region(region: str) -> List[str]:
        """Get negation patterns for specific region"""
        lib = RegionalPatternLibrary

        if region == 'australian':
            return (
                lib.AUSTRALIAN_NEGATION.get('explicit_deny_au', []) +
                lib.AUSTRALIAN_NEGATION.get('temporal_negation_au', [])
            )
        elif region == 'british':
            return (
                lib.BRITISH_NEGATION.get('explicit_deny_uk', []) +
                lib.BRITISH_NEGATION.get('temporal_negation_uk', [])
            )
        else:
            return []

    @staticmethod
    def get_temporal_patterns_by_region(region: str) -> List[str]:
        """Get temporal patterns for specific region"""
        lib = RegionalPatternLibrary

        if region == 'australian':
            return (
                lib.AUSTRALIAN_TEMPORAL.get('vague_duration_au', []) +
                lib.AUSTRALIAN_TEMPORAL.get('recent_duration_au', []) +
                lib.AUSTRALIAN_TEMPORAL.get('chronic_duration_au', [])
            )
        elif region == 'british':
            return (
                lib.BRITISH_TEMPORAL.get('vague_duration_uk', []) +
                lib.BRITISH_TEMPORAL.get('recent_duration_uk', []) +
                lib.BRITISH_TEMPORAL.get('chronic_duration_uk', [])
            )
        else:
            return []

    @staticmethod
    def get_severity_patterns_by_region(region: str) -> List[str]:
        """Get severity patterns for specific region"""
        lib = RegionalPatternLibrary

        if region == 'australian':
            return (
                lib.AUSTRALIAN_SEVERITY.get('severe_depression_au', []) +
                lib.AUSTRALIAN_SEVERITY.get('severe_anxiety_au', []) +
                lib.AUSTRALIAN_SEVERITY.get('mild_depression_au', [])
            )
        elif region == 'british':
            return (
                lib.BRITISH_SEVERITY.get('severe_depression_uk', []) +
                lib.BRITISH_SEVERITY.get('severe_anxiety_uk', []) +
                lib.BRITISH_SEVERITY.get('mild_depression_uk', [])
            )
        else:
            return []

    @staticmethod
    def get_colloquial_patterns_by_region(region: str) -> List[str]:
        """Get colloquial patterns for specific region"""
        lib = RegionalPatternLibrary

        if region == 'australian':
            return (
                lib.AUSTRALIAN_COLLOQUIAL.get('depression_au', []) +
                lib.AUSTRALIAN_COLLOQUIAL.get('anxiety_au', [])
            )
        elif region == 'british':
            return (
                lib.BRITISH_COLLOQUIAL.get('depression_uk', []) +
                lib.BRITISH_COLLOQUIAL.get('anxiety_uk', [])
            )
        else:
            return []


# Module exports
__all__ = [
    'RegionalPatternLibrary',
    'RegionalDetection'
]
