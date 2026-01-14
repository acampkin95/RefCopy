#!/usr/bin/env python3
"""
Clinical Accuracy Improvements Module
Implementation specifications for addressing clinical accuracy gaps in the Message Processor NLP system.

GAPS ADDRESSED:
1. BHS (Beck Hopelessness Scale) - 20-item aligned detection with clinical cutoffs
2. MBI (Maslach Burnout Inventory) - Full MBI-GS scoring across 3 dimensions
3. ECR-R Attachment Quadrants - 4-quadrant classification system
4. DSM-5 PTSD Criteria - Cluster-based requirements (B, C, D, E)
5. Pattern Library Expansion - Internet slang, emoji, non-English expressions

References:
- Beck, A. T., Weissman, A., Lester, D., & Trexler, L. (1974). BHS
- Maslach, C., Jackson, S. E., & Leiter, M. P. (1996). MBI-GS
- Fraley, R. C., Waller, N. G., & Brennan, K. A. (2000). ECR-R
- American Psychiatric Association (2013). DSM-5 PTSD Criteria
"""

import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


# =============================================================================
# 1. BECK HOPELESSNESS SCALE (BHS) IMPLEMENTATION
# =============================================================================
# Clinical cutoffs: 0-3 minimal, 4-8 mild, 9-14 moderate, 15+ severe
# 20 items: 11 pessimistic (keyed true), 9 optimistic (keyed false)

class BHSSeverity(Enum):
    """Beck Hopelessness Scale severity levels with clinical cutoffs."""
    MINIMAL = "minimal"      # 0-3
    MILD = "mild"            # 4-8
    MODERATE = "moderate"    # 9-14
    SEVERE = "severe"        # 15+


@dataclass
class BHSItem:
    """Represents a single BHS item with linguistic markers."""
    item_number: int
    dimension: str  # feelings_about_future, loss_of_motivation, future_expectations
    keyed_direction: str  # "pessimistic" or "optimistic"
    original_item: str
    text_patterns: List[str]
    weight: float = 1.0


@dataclass
class BHSScore:
    """Complete BHS scoring result."""
    total_score: int  # 0-20
    severity: BHSSeverity

    # Three factor model scores (Steer et al., 1997)
    feelings_about_future: int  # Items 1, 6, 13, 15, 19
    loss_of_motivation: int     # Items 2, 3, 9, 11, 12, 16, 17, 20
    future_expectations: int    # Items 4, 7, 8, 14, 18

    # Item-level detection
    items_endorsed: List[int]
    items_detected: Dict[int, str]  # item_number -> matched text

    # Confidence metrics
    confidence: float
    coverage: float  # Proportion of items with detectable language


class BeckHopelessnessScaleDetector:
    """
    Detects BHS-aligned hopelessness indicators from text.

    The BHS is a 20-item self-report measure of negative attitudes about the future.
    This detector maps linguistic patterns to BHS items for clinical alignment.

    Clinical Cutoffs:
    - 0-3: Minimal hopelessness
    - 4-8: Mild hopelessness
    - 9-14: Moderate hopelessness
    - 15+: Severe hopelessness (clinical significance, suicide risk marker)
    """

    # BHS 20 Items with linguistic mapping
    # Factor 1: Feelings About the Future (Items 1, 6, 13, 15, 19)
    # Factor 2: Loss of Motivation (Items 2, 3, 9, 11, 12, 16, 17, 20)
    # Factor 3: Future Expectations (Items 4, 7, 8, 14, 18)

    BHS_ITEMS = {
        # Item 1 (pessimistic): "I look forward to the future with hope and enthusiasm"
        # Keyed FALSE (endorsing hopelessness = disagreeing with this)
        1: BHSItem(
            item_number=1,
            dimension="feelings_about_future",
            keyed_direction="optimistic",  # FALSE key
            original_item="I look forward to the future with hope and enthusiasm",
            text_patterns=[
                r"\b(don'?t|do\s+not|can'?t|cannot)\s+(look\s+forward|see\s+a\s+future|see\s+hope)",
                r"\b(no|not|zero|little|lack\s+of)\s+(hope|enthusiasm|optimism)\s+(about|for|in)\s+(the\s+)?future",
                r"\b(future\s+is|future\s+looks)\s+(bleak|dark|hopeless|empty|pointless)",
                r"\bnothing\s+to\s+(look\s+forward\s+to|be\s+excited\s+about)",
                r"\b(there'?s?\s+)?no\s+hope\s+(left|for\s+me|anymore)",
                r"\b(hope\s+is\s+gone|hopeless|without\s+hope)",
            ],
            weight=1.0
        ),

        # Item 2 (pessimistic): "I might as well give up because I can't make things better"
        # Keyed TRUE
        2: BHSItem(
            item_number=2,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",  # TRUE key
            original_item="I might as well give up because I can't make things better",
            text_patterns=[
                r"\b(might\s+as\s+well|should\s+just)\s+(give\s+up|quit|stop\s+trying)",
                r"\bcan'?t\s+make\s+(things|it|anything)\s+(better|right|work)",
                r"\b(pointless|useless|futile)\s+to\s+(try|keep\s+trying|continue)",
                r"\bwhy\s+(bother|try|even\s+try)\b",
                r"\b(given\s+up|giving\s+up|gave\s+up)\b",
                r"\b(i'?ve|i\s+have)\s+given\s+up\b",
                r"\b(everything|it'?s?\s+all|all)\s+(is\s+)?(pointless|useless|futile)",
                r"\b(nothing|it)\s+(will\s+)?(ever|never)\s+work(\s+out)?",
            ],
            weight=1.0
        ),

        # Item 3 (optimistic): "When things go badly, knowing they can't be that way forever helps"
        # Keyed FALSE
        3: BHSItem(
            item_number=3,
            dimension="loss_of_motivation",
            keyed_direction="optimistic",
            original_item="When things go badly, knowing they can't be that way forever helps",
            text_patterns=[
                r"\b(things|it)\s+(will|would)\s+(always|never|forever)\s+be\s+(this|like\s+this|bad)",
                r"\b(never|won'?t\s+ever|will\s+never)\s+(get\s+better|change|improve)",
                r"\bstuck\s+(like\s+this|this\s+way)\s+(forever|always|permanently)",
                r"\b(permanent|endless|eternal)\s+(suffering|pain|misery)",
            ],
            weight=1.0
        ),

        # Item 4 (optimistic): "I can't imagine what my life would be like in 10 years"
        # Keyed TRUE (pessimistic indicator)
        4: BHSItem(
            item_number=4,
            dimension="future_expectations",
            keyed_direction="pessimistic",
            original_item="I can't imagine what my life would be like in 10 years",
            text_patterns=[
                r"\bcan'?t\s+(imagine|see|picture|envision)\s+(my\s+)?(life|future|myself)",
                r"\b(no|don'?t\s+have\s+a|lack)\s+(vision|picture|image)\s+of\s+(my\s+)?future",
                r"\bcan'?t\s+see\s+(myself|my\s+life)\s+in\s+(\d+\s+)?(years?|months?)",
                r"\b(blank|empty|nothing)\s+when\s+I\s+(think\s+about|imagine)\s+(the\s+)?future",
                r"\bcan'?t\s+imagine\s+(my\s+)?life\s+getting\s+(any\s+)?better",
            ],
            weight=1.0
        ),

        # Item 5 (optimistic): "I have enough time to accomplish things I want"
        # Keyed FALSE
        5: BHSItem(
            item_number=5,
            dimension="future_expectations",
            keyed_direction="optimistic",
            original_item="I have enough time to accomplish things I want",
            text_patterns=[
                r"\b(running\s+out\s+of|don'?t\s+have\s+enough|no)\s+time",
                r"\b(too\s+late|not\s+enough\s+time|time\s+has\s+run\s+out)",
                r"\bwon'?t\s+(have\s+time|be\s+able)\s+to\s+(accomplish|achieve|do)",
                r"\b(missed\s+my\s+chance|opportunity\s+has\s+passed)",
            ],
            weight=1.0
        ),

        # Item 6 (optimistic): "In the future, I expect to succeed"
        # Keyed FALSE
        6: BHSItem(
            item_number=6,
            dimension="feelings_about_future",
            keyed_direction="optimistic",
            original_item="In the future, I expect to succeed in what matters most",
            text_patterns=[
                r"\b(don'?t|do\s+not|won'?t|will\s+not)\s+expect\s+to\s+(succeed|do\s+well|make\s+it)",
                r"\bexpect\s+to\s+(fail|lose|not\s+succeed)",
                r"\b(doomed|destined)\s+(to\s+)?(fail|failure|lose)",
                r"\bwill\s+(never|not)\s+(succeed|achieve|accomplish)",
            ],
            weight=1.0
        ),

        # Item 7 (pessimistic): "My future seems dark to me"
        # Keyed TRUE
        7: BHSItem(
            item_number=7,
            dimension="future_expectations",
            keyed_direction="pessimistic",
            original_item="My future seems dark to me",
            text_patterns=[
                r"\b(the\s+|my\s+)?future\s+(is|seems|looks|appears)\s+(\w+\s+)?(dark|bleak|black|grim|dismal)",
                r"\b(darkness|blackness|bleakness)\s+(ahead|in\s+my\s+future)",
                r"\bno\s+light\s+(at\s+the\s+end|ahead|in\s+sight)",
                r"\b(dark|bleak)\s+(days?|times?|road)\s+ahead",
            ],
            weight=1.0
        ),

        # Item 8 (optimistic): "I expect good things to happen more than bad"
        # Keyed FALSE
        8: BHSItem(
            item_number=8,
            dimension="future_expectations",
            keyed_direction="optimistic",
            original_item="I expect to get more good things in life than average person",
            text_patterns=[
                r"\b(expect|anticipate)\s+(bad|negative|worse)\s+things",
                r"\b(bad|negative|terrible)\s+things\s+(always|keep|will)\s+happen",
                r"\b(nothing\s+good|only\s+bad)\s+(ever|will)\s+(happen|come)",
                r"\bgood\s+things\s+(don'?t|never|won'?t)\s+happen\s+to\s+me",
            ],
            weight=1.0
        ),

        # Item 9 (pessimistic): "I just can't get the breaks, no future hope"
        # Keyed TRUE
        9: BHSItem(
            item_number=9,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",
            original_item="I just can't get the breaks, and there's no reason to believe I will",
            text_patterns=[
                r"\bcan'?t\s+(get|catch)\s+(a\s+break|any\s+breaks)",
                r"\b(never|won'?t|don'?t)\s+get\s+(lucky|a\s+break|ahead)",
                r"\bluck\s+(is\s+never|has\s+never\s+been|won'?t\s+be)\s+on\s+my\s+side",
                r"\b(unlucky|cursed|jinxed)\b",
            ],
            weight=1.0
        ),

        # Item 10 (optimistic): "My past experiences prepared me well for future"
        # Keyed FALSE
        10: BHSItem(
            item_number=10,
            dimension="future_expectations",
            keyed_direction="optimistic",
            original_item="My past experiences have prepared me well for my future",
            text_patterns=[
                r"\bpast\s+(hasn'?t|has\s+not|didn'?t)\s+(prepare|help|teach)",
                r"\b(learned|gained)\s+nothing\s+from\s+(my\s+)?(past|experiences)",
                r"\bmy\s+past\s+(only|just)\s+(hurt|damaged|ruined)",
                r"\b(wasted|lost)\s+(years?|time|my\s+life)",
            ],
            weight=1.0
        ),

        # Item 11 (pessimistic): "All I see ahead is unpleasantness"
        # Keyed TRUE
        11: BHSItem(
            item_number=11,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",
            original_item="All I can see ahead of me is unpleasantness rather than pleasantness",
            text_patterns=[
                r"\b(all|only)\s+(I\s+)?(see|expect)\s+(ahead\s+)?(is\s+)?(pain|misery|suffering|unpleasantness)",
                r"\b(nothing\s+but|only)\s+(pain|misery|suffering|hardship)\s+ahead",
                r"\bmore\s+(pain|suffering|misery)\s+(to\s+come|ahead|in\s+store)",
                r"\blife\s+(will\s+only|can\s+only)\s+(get\s+worse|bring\s+more\s+pain)",
            ],
            weight=1.0
        ),

        # Item 12 (pessimistic): "I don't expect to get what I really want"
        # Keyed TRUE
        12: BHSItem(
            item_number=12,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",
            original_item="I don't expect to get what I really want",
            text_patterns=[
                r"\b(don'?t|do\s+not|won'?t|will\s+not)\s+expect\s+to\s+get\s+what\s+I\s+(want|need|desire)",
                r"\b(won'?t|will\s+never)\s+(get|have|achieve)\s+what\s+I\s+(want|need|dream)",
                r"\b(my\s+)?(dreams?|wishes?|desires?)\s+(won'?t|will\s+never)\s+come\s+true",
                r"\bnever\s+(get|have)\s+what\s+I\s+(truly\s+)?want",
            ],
            weight=1.0
        ),

        # Item 13 (optimistic): "Looking ahead, I expect to be happier"
        # Keyed FALSE
        13: BHSItem(
            item_number=13,
            dimension="feelings_about_future",
            keyed_direction="optimistic",
            original_item="When I look ahead to the future, I expect I will be happier than now",
            text_patterns=[
                r"\b(won'?t|will\s+not|don'?t\s+expect\s+to)\s+(ever\s+)?be\s+(happier|happy)",
                r"\b(this\s+is|things\s+are)\s+as\s+(good|happy)\s+as\s+(it\s+gets|they'll\s+get)",
                r"\bhappiness\s+(is|seems)\s+(impossible|out\s+of\s+reach|not\s+for\s+me)",
                r"\b(never|won'?t)\s+(find|have|experience)\s+happiness",
            ],
            weight=1.0
        ),

        # Item 14 (pessimistic): "Things aren't working out as I want"
        # Keyed TRUE
        14: BHSItem(
            item_number=14,
            dimension="future_expectations",
            keyed_direction="pessimistic",
            original_item="Things just won't work out the way I want them to",
            text_patterns=[
                r"\bthings\s+(just\s+)?(won'?t|don'?t|never)\s+work\s+out",
                r"\b(nothing|things)\s+(ever\s+)?(works?|goes?)\s+(right|my\s+way|as\s+planned)",
                r"\beverything\s+(goes\s+wrong|fails|falls\s+apart)",
                r"\bmy\s+plans\s+(always|never|keep)\s+(fail|falling\s+apart|going\s+wrong)",
            ],
            weight=1.0
        ),

        # Item 15 (optimistic): "I have great faith in the future"
        # Keyed FALSE
        15: BHSItem(
            item_number=15,
            dimension="feelings_about_future",
            keyed_direction="optimistic",
            original_item="I have great faith in the future",
            text_patterns=[
                r"\b(no|lost|lack\s+of|don'?t\s+have)\s+(faith|belief|trust)\s+in\s+(the\s+)?future",
                r"\b(lost|losing)\s+faith\s+(in\s+)?(everything|life|the\s+future)",
                r"\b(don'?t|can'?t)\s+believe\s+(in\s+)?(a\s+)?(better\s+)?future",
                r"\bfaith\s+(is|seems)\s+(gone|lost|pointless)",
            ],
            weight=1.0
        ),

        # Item 16 (pessimistic): "I never get what I want, foolish to want things"
        # Keyed TRUE
        16: BHSItem(
            item_number=16,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",
            original_item="I never get what I want so it's foolish to want anything",
            text_patterns=[
                r"\b(foolish|stupid|pointless)\s+to\s+(want|hope|wish)",
                r"\b(why\s+)?(bother|want)\s+(anything|hoping|wishing)",
                r"\b(never|don'?t|won'?t)\s+get\s+what\s+I\s+(want|wish\s+for)",
                r"\bstopped\s+(wanting|wishing|hoping)\s+for\s+(anything|things)",
                r"\bno\s+point\s+(in\s+)?(wanting|wishing|hoping)\s+(for\s+)?(anything)?",
            ],
            weight=1.0
        ),

        # Item 17 (pessimistic): "Unlikely I'll get real satisfaction in future"
        # Keyed TRUE
        17: BHSItem(
            item_number=17,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",
            original_item="It is very unlikely that I will get any real satisfaction in the future",
            text_patterns=[
                r"\b(unlikely|won'?t|will\s+never|i'?ll\s+never)\s+(get|find|have|experience)\s+(real\s+|any\s+)?(satisfaction|fulfillment|joy)",
                r"\b(satisfaction|fulfillment|joy)\s+(is|seems)\s+(impossible|unlikely|out\s+of\s+reach)",
                r"\bnever\s+(be\s+)?(satisfied|fulfilled|content)",
                r"\b(no|little)\s+(satisfaction|fulfillment)\s+(possible|ahead|in\s+store)",
                r"\b(never|won'?t)\s+get\s+(real\s+)?satisfaction",
            ],
            weight=1.0
        ),

        # Item 18 (pessimistic): "Future seems vague and uncertain"
        # Keyed TRUE
        18: BHSItem(
            item_number=18,
            dimension="future_expectations",
            keyed_direction="pessimistic",
            original_item="The future seems vague and uncertain to me",
            text_patterns=[
                r"\bfuture\s+(is|seems|looks|appears)\s+(vague|uncertain|unclear|foggy|murky)",
                r"\b(no|lack\s+of)\s+(clarity|certainty|direction)\s+(about|in)\s+(my\s+)?future",
                r"\bdon'?t\s+know\s+what\s+(the\s+)?future\s+holds",
                r"\b(uncertain|confused|lost)\s+about\s+(my\s+)?future",
            ],
            weight=1.0
        ),

        # Item 19 (optimistic): "I can look forward to more good than bad times"
        # Keyed FALSE
        19: BHSItem(
            item_number=19,
            dimension="feelings_about_future",
            keyed_direction="optimistic",
            original_item="I can look forward to more good times than bad times",
            text_patterns=[
                r"\b(more\s+)?(bad|hard|difficult)\s+times\s+(than\s+good|ahead)",
                r"\b(expect|anticipate)\s+more\s+(bad|hard|difficult)\s+times",
                r"\bgood\s+times\s+(are\s+)?(over|behind\s+me|in\s+the\s+past)",
                r"\b(only|nothing\s+but)\s+(bad|hard|difficult)\s+times\s+ahead",
            ],
            weight=1.0
        ),

        # Item 20 (pessimistic): "No use trying, won't get what I want"
        # Keyed TRUE
        20: BHSItem(
            item_number=20,
            dimension="loss_of_motivation",
            keyed_direction="pessimistic",
            original_item="There's no use in really trying to get something I want",
            text_patterns=[
                r"\b(no\s+use|no\s+point|pointless|useless)\s+(in\s+)?(trying|to\s+try)",
                r"\bwhy\s+(even\s+)?(try|bother)\b",
                r"\b(trying|effort)\s+(is|seems)\s+(useless|pointless|futile|waste)",
                r"\b(won'?t|doesn'?t)\s+matter\s+(if\s+I\s+try|what\s+I\s+do)",
            ],
            weight=1.0
        ),
    }

    # Factor structure (Steer, Beck, & Brown, 1997)
    FACTOR_1_ITEMS = [1, 6, 13, 15, 19]  # Feelings About the Future
    FACTOR_2_ITEMS = [2, 3, 9, 11, 12, 16, 17, 20]  # Loss of Motivation
    FACTOR_3_ITEMS = [4, 5, 7, 8, 10, 14, 18]  # Future Expectations

    def __init__(self):
        """Initialize BHS detector with compiled patterns."""
        self.compiled_patterns = {}
        for item_num, item in self.BHS_ITEMS.items():
            self.compiled_patterns[item_num] = [
                re.compile(pattern, re.IGNORECASE)
                for pattern in item.text_patterns
            ]
        logger.info("BeckHopelessnessScaleDetector initialized with 20-item framework")

    def analyze_text(self, text: str) -> BHSScore:
        """
        Analyze text for BHS-aligned hopelessness indicators.

        Args:
            text: Text to analyze

        Returns:
            BHSScore: Complete BHS scoring with clinical cutoffs
        """
        items_endorsed = []
        items_detected = {}

        text_lower = text.lower()

        # Check each BHS item
        for item_num, patterns in self.compiled_patterns.items():
            item = self.BHS_ITEMS[item_num]

            for pattern in patterns:
                match = pattern.search(text_lower)
                if match:
                    # For optimistic items (keyed FALSE), detecting negative language = endorsement
                    # For pessimistic items (keyed TRUE), detecting the language = endorsement
                    if item.keyed_direction == "optimistic":
                        # Detecting negation of optimistic statements = hopelessness
                        items_endorsed.append(item_num)
                        items_detected[item_num] = match.group()
                    else:
                        # Detecting pessimistic statements directly = hopelessness
                        items_endorsed.append(item_num)
                        items_detected[item_num] = match.group()
                    break  # Only count each item once

        # Calculate total score
        total_score = len(set(items_endorsed))  # Unique items only

        # Determine severity
        if total_score <= 3:
            severity = BHSSeverity.MINIMAL
        elif total_score <= 8:
            severity = BHSSeverity.MILD
        elif total_score <= 14:
            severity = BHSSeverity.MODERATE
        else:
            severity = BHSSeverity.SEVERE

        # Calculate factor scores
        unique_items = set(items_endorsed)
        feelings_about_future = len(unique_items.intersection(set(self.FACTOR_1_ITEMS)))
        loss_of_motivation = len(unique_items.intersection(set(self.FACTOR_2_ITEMS)))
        future_expectations = len(unique_items.intersection(set(self.FACTOR_3_ITEMS)))

        # Confidence based on coverage
        coverage = len(items_detected) / 20.0
        confidence = min(0.95, 0.5 + coverage * 0.5)  # Higher coverage = higher confidence

        return BHSScore(
            total_score=total_score,
            severity=severity,
            feelings_about_future=feelings_about_future,
            loss_of_motivation=loss_of_motivation,
            future_expectations=future_expectations,
            items_endorsed=list(unique_items),
            items_detected=items_detected,
            confidence=confidence,
            coverage=coverage
        )


# =============================================================================
# 2. MASLACH BURNOUT INVENTORY (MBI-GS) IMPLEMENTATION
# =============================================================================
# Three dimensions: Emotional Exhaustion, Depersonalization/Cynicism, Reduced Accomplishment
# MBI-GS (General Survey) has 16 items across these dimensions

class MBIDimension(Enum):
    """MBI-GS three dimensions."""
    EMOTIONAL_EXHAUSTION = "emotional_exhaustion"  # EE: 5 items
    CYNICISM = "cynicism"  # CY: 5 items (depersonalization in MBI-GS)
    PROFESSIONAL_EFFICACY = "professional_efficacy"  # PE: 6 items (low score = reduced)


class BurnoutSeverity(Enum):
    """Burnout severity classification."""
    NO_BURNOUT = "no_burnout"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    SEVERE = "severe"


@dataclass
class MBIItem:
    """Represents a single MBI-GS item with linguistic markers."""
    item_number: int
    dimension: MBIDimension
    original_item: str
    text_patterns: List[str]
    scoring_direction: str  # "positive" or "negative" (for Professional Efficacy)


@dataclass
class MBIScore:
    """Complete MBI-GS scoring result."""
    # Dimension scores (0-6 Likert scale average per dimension)
    emotional_exhaustion_score: float  # Higher = more burnout
    cynicism_score: float  # Higher = more burnout
    professional_efficacy_score: float  # LOWER = more burnout (reverse)

    # Severity classifications per dimension
    ee_severity: BurnoutSeverity
    cy_severity: BurnoutSeverity
    pe_severity: BurnoutSeverity  # Based on LOW efficacy

    # Overall burnout classification
    overall_severity: BurnoutSeverity
    burnout_profile: str  # "engaged", "overextended", "disengaged", "ineffective", "burned_out"

    # Item-level detection
    items_detected: Dict[int, Tuple[str, float]]  # item_number -> (matched_text, intensity)

    # Stage classification (5-stage model)
    burnout_stage: int  # 0-5 (0=honeymoon, 1=onset, 2=chronic, 3=crisis, 4=enmeshment, 5=habitual)

    confidence: float


class MaslachBurnoutInventoryDetector:
    """
    Detects MBI-GS aligned burnout indicators from text.

    The MBI-GS (General Survey) measures burnout across three dimensions:
    - Emotional Exhaustion (EE): Feelings of energy depletion
    - Cynicism (CY): Distant attitude toward work
    - Professional Efficacy (PE): Sense of accomplishment (low = burnout)

    Cutoffs (based on normative data):
    EE: Low 0-1.7, Moderate 1.8-3.5, High 3.6+
    CY: Low 0-1.0, Moderate 1.1-2.5, High 2.6+
    PE: Low (burnout) 0-3.4, Moderate 3.5-4.5, High (healthy) 4.6+
    """

    # MBI-GS 16 Items with linguistic mapping
    MBI_ITEMS = {
        # EMOTIONAL EXHAUSTION (5 items)
        # EE1: "I feel emotionally drained from my work"
        1: MBIItem(
            item_number=1,
            dimension=MBIDimension.EMOTIONAL_EXHAUSTION,
            original_item="I feel emotionally drained from my work",
            text_patterns=[
                r"\b(emotionally\s+)?(drained|depleted|exhausted|empty)\s*(from|by|at)?\s*(work|job|my\s+work)?",
                r"\b(work|job)\s+(is\s+)?(draining|exhausting|depleting)\s*(me|my\s+energy)?",
                r"\bno\s+(emotional\s+)?energy\s+(left|for\s+anything)",
                r"\bemotionally\s+(spent|burnt\s+out|worn\s+out|used\s+up)",
            ],
            scoring_direction="positive"
        ),

        # EE2: "I feel used up at the end of the workday"
        2: MBIItem(
            item_number=2,
            dimension=MBIDimension.EMOTIONAL_EXHAUSTION,
            original_item="I feel used up at the end of the workday",
            text_patterns=[
                r"\b(used\s+up|completely\s+spent|totally\s+drained)\s*(at|by)?\s*(the\s+)?end\s+of\s+(the\s+)?(day|workday|work)",
                r"\bnothing\s+left\s+(at|by)\s+(the\s+)?end\s+of\s+(the\s+)?day",
                r"\bcome\s+home\s+(and\s+)?(collapse|crash|can'?t\s+function)",
                r"\b(exhausted|wiped\s+out|dead)\s+(after|by)\s+work",
            ],
            scoring_direction="positive"
        ),

        # EE3: "I feel tired when I get up to face another day"
        3: MBIItem(
            item_number=3,
            dimension=MBIDimension.EMOTIONAL_EXHAUSTION,
            original_item="I feel tired when I get up in the morning and have to face another day on the job",
            text_patterns=[
                r"\b(tired|exhausted|drained)\s+(when\s+I\s+)?(wake|get)\s+up",
                r"\b(dread|can'?t\s+face)\s+(another\s+)?(day|morning|work)",
                r"\bwake\s+up\s+(already\s+)?(tired|exhausted|dreading)",
                r"\b(morning|waking\s+up)\s+(is|feels)\s+(awful|terrible|hard)",
            ],
            scoring_direction="positive"
        ),

        # EE4: "Working all day is really a strain for me"
        4: MBIItem(
            item_number=4,
            dimension=MBIDimension.EMOTIONAL_EXHAUSTION,
            original_item="Working all day is really a strain for me",
            text_patterns=[
                r"\b(working|work)\s+(all\s+day\s+)?(is|feels\s+like)\s+(a\s+)?(strain|struggle|burden|ordeal)",
                r"\b(barely|hardly|can'?t)\s+(make\s+it|get\s+through)\s+(the\s+)?(day|work)",
                r"\bevery\s+(day|hour)\s+(at\s+work\s+)?(is|feels)\s+(a\s+)?(struggle|strain)",
                r"\bstruggle\s+to\s+(get\s+through|survive)\s+(each\s+)?(day|work)",
            ],
            scoring_direction="positive"
        ),

        # EE5: "I feel burned out from my work"
        5: MBIItem(
            item_number=5,
            dimension=MBIDimension.EMOTIONAL_EXHAUSTION,
            original_item="I feel burned out from my work",
            text_patterns=[
                r"\b(burned\s+out|burnt\s+out|burning\s+out)\s*(from|by|at)?\s*(work|my\s+job)?",
                r"\b(total|complete)\s+(burnout|exhaustion)\b",
                r"\bexperiencing\s+burnout\b",
                r"\bwork\s+(has\s+)?(burned|burnt)\s+me\s+out",
            ],
            scoring_direction="positive"
        ),

        # CYNICISM/DEPERSONALIZATION (5 items)
        # CY1: "I have become less interested in my work since I started"
        6: MBIItem(
            item_number=6,
            dimension=MBIDimension.CYNICISM,
            original_item="I have become less interested in my work since I started this job",
            text_patterns=[
                r"\b(less|lost|losing)\s+(interest|passion|enthusiasm)\s*(in|for)?\s*(my\s+)?(work|job)",
                r"\b(don'?t|no\s+longer)\s+care\s+(about|for)\s+(my\s+)?(work|job)",
                r"\b(work|job)\s+(doesn'?t|no\s+longer)\s+(interest|excite|motivate)\s+me",
                r"\bstopped\s+caring\s+(about\s+)?(work|my\s+job)",
            ],
            scoring_direction="positive"
        ),

        # CY2: "I have become less enthusiastic about my work"
        7: MBIItem(
            item_number=7,
            dimension=MBIDimension.CYNICISM,
            original_item="I have become less enthusiastic about my work",
            text_patterns=[
                r"\b(less|lost|no)\s+enthusiasm\s+(for|about)\s+(my\s+)?(work|job)",
                r"\b(enthusiasm|motivation|drive)\s+(is\s+)?gone",
                r"\b(can'?t|don'?t)\s+(get|feel)\s+(excited|enthusiastic)\s+about\s+work",
                r"\b(work|job)\s+(feels|has\s+become)\s+(meaningless|pointless|just\s+a\s+paycheck)",
            ],
            scoring_direction="positive"
        ),

        # CY3: "I just want to do my job and not be bothered"
        8: MBIItem(
            item_number=8,
            dimension=MBIDimension.CYNICISM,
            original_item="I just want to do my job and not be bothered",
            text_patterns=[
                r"\bjust\s+(want\s+to\s+)?(do\s+my\s+job|get\s+through)\s+(and\s+)?leave",
                r"\b(don'?t|just)\s+want\s+to\s+(be\s+)?bothered",
                r"\b(leave\s+me\s+alone|not\s+interested)\s+in\s+(anything\s+)?(extra|more|beyond\s+my\s+job)",
                r"\bminimum\s+(effort|required|necessary)\s+only",
            ],
            scoring_direction="positive"
        ),

        # CY4: "I have become more cynical about my work contribution"
        9: MBIItem(
            item_number=9,
            dimension=MBIDimension.CYNICISM,
            original_item="I have become more cynical about whether my work contributes anything",
            text_patterns=[
                r"\b(cynical|skeptical|doubtful)\s+about\s+(my\s+)?(work|contribution|impact)",
                r"\b(my\s+)?(work|contribution)\s+(doesn'?t|won'?t)\s+(matter|make\s+a\s+difference)",
                r"\b(what'?s\s+the\s+point|why\s+bother)\s+(of|with)\s+(my\s+)?work",
                r"\b(nothing\s+I\s+do|my\s+work)\s+(matters|counts|makes\s+a\s+difference)",
            ],
            scoring_direction="positive"
        ),

        # CY5: "I doubt the significance of my work"
        10: MBIItem(
            item_number=10,
            dimension=MBIDimension.CYNICISM,
            original_item="I doubt the significance of my work",
            text_patterns=[
                r"\bdoubt\s+(the\s+)?(significance|importance|value|meaning)\s+(of\s+)?(my\s+)?work",
                r"\b(my\s+)?(work|job)\s+(is|seems|feels)\s+(meaningless|insignificant|pointless)",
                r"\b(what'?s|wonder)\s+(the\s+)?point\s+of\s+(my\s+)?work",
                r"\bquestion\s+(the\s+)?(value|purpose)\s+of\s+(what\s+I\s+do|my\s+work)",
            ],
            scoring_direction="positive"
        ),

        # PROFESSIONAL EFFICACY (6 items) - REVERSE SCORED (low = burnout)
        # PE1: "I can effectively solve problems at work"
        11: MBIItem(
            item_number=11,
            dimension=MBIDimension.PROFESSIONAL_EFFICACY,
            original_item="I can effectively solve the problems that arise in my work",
            text_patterns=[
                # Low efficacy patterns (indicate burnout when present)
                r"\b(can'?t|unable\s+to|struggle\s+to)\s+(solve|handle|deal\s+with)\s+problems",
                r"\bproblems\s+(overwhelm|defeat|beat)\s+me",
                r"\b(ineffective|incompetent|useless)\s+at\s+(solving|handling)\s+problems",
                r"\bproblems\s+(are|feel)\s+(too\s+much|beyond\s+me|impossible)",
            ],
            scoring_direction="negative"  # LOW score = burnout indicator
        ),

        # PE2: "I feel I'm making an effective contribution"
        12: MBIItem(
            item_number=12,
            dimension=MBIDimension.PROFESSIONAL_EFFICACY,
            original_item="I feel I am making an effective contribution to what this organization does",
            text_patterns=[
                # Low efficacy patterns
                r"\b(don'?t|not)\s+(feel|think)\s+(I'?m|I\s+am)\s+(making|contributing)",
                r"\b(my\s+)?(contribution|impact)\s+(is|feels)\s+(minimal|nothing|worthless)",
                r"\b(don'?t|not)\s+(add|bring)\s+(any\s+)?value",
                r"\b(useless|worthless|ineffective)\s+(contribution|employee|worker)",
            ],
            scoring_direction="negative"
        ),

        # PE3: "In my opinion, I am good at my job"
        13: MBIItem(
            item_number=13,
            dimension=MBIDimension.PROFESSIONAL_EFFICACY,
            original_item="In my opinion, I am good at my job",
            text_patterns=[
                # Low efficacy patterns
                r"\b(not\s+good|bad|terrible|incompetent)\s+at\s+(my\s+)?job",
                r"\b(suck|failing|fail)\s+at\s+(my\s+)?(job|work)",
                r"\b(not|no\s+longer)\s+(capable|competent|skilled)\b",
                r"\blost\s+(my\s+)?(skills|abilities|competence)",
            ],
            scoring_direction="negative"
        ),

        # PE4: "I feel exhilarated when I accomplish something"
        14: MBIItem(
            item_number=14,
            dimension=MBIDimension.PROFESSIONAL_EFFICACY,
            original_item="I feel exhilarated when I accomplish something at work",
            text_patterns=[
                # Low efficacy patterns (lack of accomplishment feeling)
                r"\b(don'?t|no\s+longer)\s+(feel|get)\s+(satisfaction|joy|pleasure)\s+(from|at)\s+work",
                r"\b(accomplishments?|achievements?)\s+(feel|mean)\s+nothing",
                r"\b(empty|hollow)\s+(success|accomplishment|achievement)",
                r"\b(don'?t|can'?t)\s+celebrate\s+(success|accomplishments|wins)",
            ],
            scoring_direction="negative"
        ),

        # PE5: "I have accomplished many worthwhile things"
        15: MBIItem(
            item_number=15,
            dimension=MBIDimension.PROFESSIONAL_EFFICACY,
            original_item="I have accomplished many worthwhile things in this job",
            text_patterns=[
                # Low efficacy patterns
                r"\b(haven'?t|not)\s+(accomplished|achieved)\s+(anything|much|worthwhile)",
                r"\b(nothing|little)\s+to\s+(show|be\s+proud\s+of)",
                r"\bwasted\s+(time|years|my\s+career)",
                r"\b(no|few|little)\s+(accomplishments|achievements)\b",
            ],
            scoring_direction="negative"
        ),

        # PE6: "At my work, I feel confident I'm effective"
        16: MBIItem(
            item_number=16,
            dimension=MBIDimension.PROFESSIONAL_EFFICACY,
            original_item="At my work, I feel confident that I am effective at getting things done",
            text_patterns=[
                # Low efficacy patterns
                r"\b(not|no\s+longer)\s+confident\s+(in\s+)?(my\s+)?(abilities|effectiveness|work)",
                r"\b(doubt|question)\s+(my\s+)?(abilities|competence|effectiveness)",
                r"\b(ineffective|unproductive|useless)\s+at\s+work",
                r"\bcan'?t\s+(get\s+things\s+done|be\s+productive|perform)",
            ],
            scoring_direction="negative"
        ),
    }

    # Normative cutoffs (based on MBI-GS manual)
    EE_CUTOFFS = {"low": 1.7, "high": 3.5}  # Low <=1.7, Mod 1.8-3.5, High >3.5
    CY_CUTOFFS = {"low": 1.0, "high": 2.5}  # Low <=1.0, Mod 1.1-2.5, High >2.5
    PE_CUTOFFS = {"low": 3.4, "high": 4.5}  # Low <=3.4 (burnout), High >=4.6 (healthy)

    def __init__(self):
        """Initialize MBI detector with compiled patterns."""
        self.compiled_patterns = {}
        for item_num, item in self.MBI_ITEMS.items():
            self.compiled_patterns[item_num] = [
                re.compile(pattern, re.IGNORECASE)
                for pattern in item.text_patterns
            ]
        logger.info("MaslachBurnoutInventoryDetector initialized with 16-item MBI-GS framework")

    def analyze_text(self, text: str) -> MBIScore:
        """
        Analyze text for MBI-GS aligned burnout indicators.

        Args:
            text: Text to analyze

        Returns:
            MBIScore: Complete MBI scoring with dimension breakdown
        """
        items_detected = {}
        ee_items = []
        cy_items = []
        pe_items = []  # Will track LOW efficacy indicators

        text_lower = text.lower()

        # Check each MBI item
        for item_num, patterns in self.compiled_patterns.items():
            item = self.MBI_ITEMS[item_num]

            for pattern in patterns:
                match = pattern.search(text_lower)
                if match:
                    # Calculate intensity based on context
                    intensity = self._calculate_intensity(match.group(), text_lower)
                    items_detected[item_num] = (match.group(), intensity)

                    # Categorize by dimension
                    if item.dimension == MBIDimension.EMOTIONAL_EXHAUSTION:
                        ee_items.append(intensity)
                    elif item.dimension == MBIDimension.CYNICISM:
                        cy_items.append(intensity)
                    elif item.dimension == MBIDimension.PROFESSIONAL_EFFICACY:
                        # For PE, detecting LOW efficacy language = burnout indicator
                        pe_items.append(intensity)
                    break

        # Calculate dimension scores (simulated 0-6 Likert scale based on detection)
        ee_score = self._items_to_score(ee_items, 5)  # 5 EE items
        cy_score = self._items_to_score(cy_items, 5)  # 5 CY items
        pe_score = 6.0 - self._items_to_score(pe_items, 6)  # 6 PE items, REVERSE (low = burnout)

        # Determine severity per dimension
        ee_severity = self._classify_ee_severity(ee_score)
        cy_severity = self._classify_cy_severity(cy_score)
        pe_severity = self._classify_pe_severity(pe_score)

        # Overall severity (weighted combination)
        overall_severity = self._calculate_overall_severity(ee_severity, cy_severity, pe_severity)

        # Burnout profile classification (Maslach & Leiter, 2008)
        burnout_profile = self._determine_burnout_profile(ee_severity, cy_severity, pe_severity)

        # Stage classification (5-stage burnout model)
        burnout_stage = self._determine_burnout_stage(ee_score, cy_score, pe_score)

        # Confidence
        coverage = len(items_detected) / 16.0
        confidence = min(0.95, 0.5 + coverage * 0.5)

        return MBIScore(
            emotional_exhaustion_score=ee_score,
            cynicism_score=cy_score,
            professional_efficacy_score=pe_score,
            ee_severity=ee_severity,
            cy_severity=cy_severity,
            pe_severity=pe_severity,
            overall_severity=overall_severity,
            burnout_profile=burnout_profile,
            items_detected=items_detected,
            burnout_stage=burnout_stage,
            confidence=confidence
        )

    def _calculate_intensity(self, match: str, full_text: str) -> float:
        """Calculate intensity of burnout indicator (0-6 scale)."""
        intensity = 3.0  # Baseline detection

        # Intensifiers
        if re.search(r"\b(very|extremely|completely|totally|absolutely)\b", full_text):
            intensity += 1.5
        if re.search(r"\b(always|constantly|every\s+day)\b", full_text):
            intensity += 1.0
        if re.search(r"\b(sometimes|occasionally)\b", full_text):
            intensity -= 1.5

        return min(6.0, max(0.0, intensity))

    def _items_to_score(self, items: List[float], max_items: int) -> float:
        """Convert detected items to average score."""
        if not items:
            return 0.0
        return sum(items) / max_items

    def _classify_ee_severity(self, score: float) -> BurnoutSeverity:
        """Classify emotional exhaustion severity."""
        if score <= self.EE_CUTOFFS["low"]:
            return BurnoutSeverity.LOW
        elif score <= self.EE_CUTOFFS["high"]:
            return BurnoutSeverity.MODERATE
        else:
            return BurnoutSeverity.HIGH

    def _classify_cy_severity(self, score: float) -> BurnoutSeverity:
        """Classify cynicism severity."""
        if score <= self.CY_CUTOFFS["low"]:
            return BurnoutSeverity.LOW
        elif score <= self.CY_CUTOFFS["high"]:
            return BurnoutSeverity.MODERATE
        else:
            return BurnoutSeverity.HIGH

    def _classify_pe_severity(self, score: float) -> BurnoutSeverity:
        """Classify professional efficacy severity (LOW score = burnout)."""
        if score >= self.PE_CUTOFFS["high"]:
            return BurnoutSeverity.LOW  # High efficacy = low burnout risk
        elif score >= self.PE_CUTOFFS["low"]:
            return BurnoutSeverity.MODERATE
        else:
            return BurnoutSeverity.HIGH  # Low efficacy = high burnout risk

    def _calculate_overall_severity(
        self,
        ee_sev: BurnoutSeverity,
        cy_sev: BurnoutSeverity,
        pe_sev: BurnoutSeverity
    ) -> BurnoutSeverity:
        """Calculate overall burnout severity."""
        severity_map = {
            BurnoutSeverity.NO_BURNOUT: 0,
            BurnoutSeverity.LOW: 1,
            BurnoutSeverity.MODERATE: 2,
            BurnoutSeverity.HIGH: 3,
            BurnoutSeverity.SEVERE: 4
        }

        avg_severity = (severity_map[ee_sev] + severity_map[cy_sev] + severity_map[pe_sev]) / 3

        if avg_severity < 1:
            return BurnoutSeverity.NO_BURNOUT
        elif avg_severity < 1.5:
            return BurnoutSeverity.LOW
        elif avg_severity < 2.5:
            return BurnoutSeverity.MODERATE
        elif avg_severity < 3.5:
            return BurnoutSeverity.HIGH
        else:
            return BurnoutSeverity.SEVERE

    def _determine_burnout_profile(
        self,
        ee_sev: BurnoutSeverity,
        cy_sev: BurnoutSeverity,
        pe_sev: BurnoutSeverity
    ) -> str:
        """
        Determine burnout profile based on Maslach & Leiter (2008) Areas of Worklife model.

        Profiles:
        - engaged: Low EE, Low CY, High PE
        - overextended: High EE, Low CY, High PE (exhaustion without cynicism)
        - disengaged: Low EE, High CY, Low PE (cynical/withdrawn)
        - ineffective: Low EE, Low CY, Low PE (low efficacy only)
        - burned_out: High EE, High CY, Low PE (full burnout)
        """
        is_high = lambda s: s in [BurnoutSeverity.HIGH, BurnoutSeverity.SEVERE]
        is_low = lambda s: s in [BurnoutSeverity.LOW, BurnoutSeverity.NO_BURNOUT]

        if is_low(ee_sev) and is_low(cy_sev) and is_low(pe_sev):
            return "engaged"
        elif is_high(ee_sev) and is_low(cy_sev) and is_low(pe_sev):
            return "overextended"
        elif is_low(ee_sev) and is_high(cy_sev):
            return "disengaged"
        elif is_low(ee_sev) and is_low(cy_sev) and is_high(pe_sev):
            return "ineffective"
        elif is_high(ee_sev) and is_high(cy_sev):
            return "burned_out"
        else:
            return "mixed"

    def _determine_burnout_stage(
        self,
        ee_score: float,
        cy_score: float,
        pe_score: float
    ) -> int:
        """
        Determine burnout stage (0-5) based on Veninga & Spradley model.

        Stages:
        0: Honeymoon (engagement, high energy)
        1: Onset of Stress (awareness of difficulty)
        2: Chronic Stress (persistent stress symptoms)
        3: Burnout Crisis (physical/emotional breakdown)
        4: Enmeshment (symptoms embedded in life)
        5: Habitual Burnout (significant chronic condition)
        """
        # Simple heuristic based on scores
        total_burnout = ee_score + cy_score + (6.0 - pe_score)

        if total_burnout < 3:
            return 0  # Honeymoon
        elif total_burnout < 6:
            return 1  # Onset
        elif total_burnout < 10:
            return 2  # Chronic
        elif total_burnout < 14:
            return 3  # Crisis
        elif total_burnout < 16:
            return 4  # Enmeshment
        else:
            return 5  # Habitual


# =============================================================================
# 3. ECR-R ATTACHMENT QUADRANT CLASSIFICATION
# =============================================================================
# Two dimensions: Anxiety (fear of abandonment), Avoidance (discomfort with closeness)
# Four quadrants: Secure (low/low), Anxious-Preoccupied (high/low),
#                 Dismissive-Avoidant (low/high), Fearful-Avoidant (high/high)

class AttachmentQuadrant(Enum):
    """ECR-R four quadrant attachment classification."""
    SECURE = "secure"  # Low anxiety, Low avoidance
    ANXIOUS_PREOCCUPIED = "anxious_preoccupied"  # High anxiety, Low avoidance
    DISMISSIVE_AVOIDANT = "dismissive_avoidant"  # Low anxiety, High avoidance
    FEARFUL_AVOIDANT = "fearful_avoidant"  # High anxiety, High avoidance


@dataclass
class ECRRScore:
    """ECR-R dimensional and quadrant classification."""
    # Dimensional scores (1-7 scale)
    anxiety_score: float  # Fear of rejection/abandonment
    avoidance_score: float  # Discomfort with closeness/dependence

    # Quadrant classification
    quadrant: AttachmentQuadrant
    quadrant_confidence: float

    # Distance from quadrant boundaries
    anxiety_deviation: float  # Distance from midpoint (4.0)
    avoidance_deviation: float  # Distance from midpoint (4.0)

    # Dimensional subscale scores (ECR-R specific)
    fear_of_abandonment: float  # Anxiety subscale 1
    fear_of_rejection: float  # Anxiety subscale 2
    discomfort_with_closeness: float  # Avoidance subscale 1
    discomfort_with_dependence: float  # Avoidance subscale 2

    # Working models (Bartholomew, 1990)
    model_of_self: float  # Positive = 1, Negative = -1
    model_of_other: float  # Positive = 1, Negative = -1

    # Indicators detected
    anxiety_indicators: List[str]
    avoidance_indicators: List[str]


class ECRRQuadrantClassifier:
    """
    Classifies attachment style using ECR-R two-dimensional model.

    The ECR-R (Experiences in Close Relationships-Revised) measures:
    - Attachment Anxiety: Fear of rejection and abandonment (18 items)
    - Attachment Avoidance: Discomfort with closeness and dependence (18 items)

    Quadrant Classification (based on median splits):
    - Secure: Low Anxiety, Low Avoidance (Positive self, Positive other)
    - Anxious-Preoccupied: High Anxiety, Low Avoidance (Negative self, Positive other)
    - Dismissive-Avoidant: Low Anxiety, High Avoidance (Positive self, Negative other)
    - Fearful-Avoidant: High Anxiety, High Avoidance (Negative self, Negative other)

    Cutoffs typically set at scale midpoint (4.0 on 1-7 scale) or sample median.
    """

    # Normative midpoint for quadrant classification
    MIDPOINT = 4.0  # On 1-7 scale; can be adjusted to sample median

    # ECR-R Anxiety patterns (18 items, fear of abandonment/rejection)
    # NEW: Enhanced with additional ECR-R items and clinical language
    ANXIETY_PATTERNS = {
        "fear_of_abandonment": [
            r"\b(afraid|fear|scared|worried|terrified)\s+(you'?ll|they'?ll|partner\s+will)\s+(leave|abandon|reject)",
            r"\b(please\s+)?don'?t\s+(leave|go|abandon)\s+me",
            r"\bwhat\s+if\s+(you|they|partner)\s+(leave|abandon|reject)",
            r"\bcan'?t\s+(bear|stand|handle)\s+(being\s+)?(left|abandoned|rejected)",
            r"\b(constant|always)\s+(worry|fear|anxiety)\s+about\s+(being\s+)?(left|abandoned)",
            r"\b(need|require)\s+(constant\s+)?(reassurance|proof|confirmation)\s+(of\s+love|you\s+care|that\s+you)",
            # NEW: ECR-R item 6, 8, 14, 18 alignment
            r"\b(worry|worried)\s+that\s+(my\s+partner|you|they)\s+(won'?t|don'?t)\s+care",
            r"\b(worry|fear)\s+(partner|you|they)\s+(will\s+)?find\s+(someone\s+better|someone\s+else)",
            r"\b(often|frequently)\s+(wish|want)\s+partner'?s\s+(feelings|love)\s+were\s+(stronger|as\s+strong)",
            # Additional patterns for common expressions
            r"\b(are\s+you\s+)?going\s+to\s+(leave|abandon)\s+me",
            r"\b(constantly|always)\s+(worry|fear)\s+(you'?ll|they'?ll)\s+(leave|abandon)",
            r"\bterrified\s+of\s+(abandonment|being\s+left|losing\s+you)",
            r"\b(terrified|scared|afraid)\s+of\s+abandonment",
            r"\b(push|pushed)\s+(everyone|people|them)\s+away",
        ],
        "fear_of_rejection": [
            r"\bafraid\s+(of\s+)?being\s+rejected",
            r"\b(not\s+good\s+enough|unworthy|unlovable)\s+for\s+(you|them|anyone)",
            r"\b(worry|fear)\s+I'?m\s+not\s+(enough|what\s+you\s+want|good\s+enough)",
            r"\bwill\s+(you|they)\s+(still\s+)?love\s+me\s+(if|when)",
            r"\b(need|seek|crave)\s+(approval|validation|acceptance)",
            r"\bafraid\s+(you|they)\s+(will|might)\s+hurt\s+me",
            r"\balways\s+afraid\s+of\s+being\s+hurt",
        ],
        "preoccupation": [
            r"\b(think\s+about|obsess\s+over|can'?t\s+stop\s+thinking)\s+(you|the\s+relationship|us)",
            r"\b(always|constantly|obsessively)\s+(checking|wondering|worrying)\s+about",
            r"\b(where|who)\s+(are|were)\s+you\s+(with|doing)",
            r"\b(why\s+)?haven'?t\s+you\s+(called|texted|responded)",
        ],
        "clingy_behavior": [
            r"\b(don'?t|can'?t)\s+(function|cope|survive)\s+without\s+(you|them)",
            r"\bneed\s+(you|them)\s+(constantly|all\s+the\s+time|always)",
            r"\b(desperate|needy|clingy)\s+for\s+(love|attention|affection)",
            r"\bhate\s+(being\s+)?apart\s+(from\s+)?(you|them)",
        ],
    }

    # ECR-R Avoidance patterns (18 items, discomfort with closeness/dependence)
    # NEW: Enhanced with additional ECR-R items and clinical language
    AVOIDANCE_PATTERNS = {
        "discomfort_with_closeness": [
            r"\b(uncomfortable|uneasy|nervous)\s+(with|about)\s+(intimacy|closeness|getting\s+close)",
            r"\b(too\s+)?(close|intimate|attached)\s+(makes\s+me\s+)?(uncomfortable|nervous)",
            r"\b(need|want|prefer)\s+(space|distance|my\s+own\s+time)",
            r"\b(don'?t|can'?t)\s+(do|handle)\s+(intimacy|closeness|vulnerability)",
            r"\bkeep\s+(people|partners|them)\s+at\s+(arm'?s\s+length|a\s+distance)",
            # NEW: ECR-R item 1, 5, 9, 13 alignment
            r"\b(prefer|feel\s+better)\s+not\s+(to\s+)?show\s+(partner|you|them)\s+how\s+I\s+feel",
            r"\b(find\s+it|it'?s)\s+(difficult|hard)\s+to\s+(allow|let)\s+myself\s+to\s+(depend|rely)",
            r"\b(nervous|uncomfortable)\s+when\s+(partner|you|they)\s+(get|want)\s+too\s+close",
        ],
        "discomfort_with_dependence": [
            r"\b(don'?t|refuse\s+to|won'?t)\s+(rely|depend)\s+on\s+(anyone|others|you|them)",
            r"\b(prefer|need)\s+to\s+be\s+(independent|self-?sufficient|on\s+my\s+own)",
            r"\b(asking\s+for\s+)?help\s+(is|feels)\s+(weak|embarrassing|hard)",
            r"\b(can'?t|won'?t)\s+(trust|count\s+on)\s+(anyone|others)",
            r"\b(better|safer)\s+(off\s+)?(alone|by\s+myself|on\s+my\s+own)",
        ],
        "emotional_distance": [
            r"\b(hard|difficult|impossible)\s+to\s+(open\s+up|share|be\s+vulnerable)",
            r"\b(don'?t|won'?t|can'?t)\s+(share|talk\s+about)\s+(my\s+)?feelings",
            r"\b(keep|hold)\s+(my\s+)?(feelings|emotions)\s+(to\s+myself|inside|in)",
            r"\b(emotional|vulnerability)\s+(is|feels)\s+(dangerous|risky|scary)",
        ],
        "self_reliance": [
            r"\b(only|just)\s+count\s+on\s+myself",
            r"\bdon'?t\s+need\s+(anyone|others|a\s+relationship)",
            r"\b(relationships?|people)\s+(are|is)\s+(too\s+much\s+)?work",
            r"\b(happier|better)\s+(alone|single|without\s+a\s+relationship)",
        ],
    }

    def __init__(self, anxiety_cutoff: float = 4.0, avoidance_cutoff: float = 4.0):
        """
        Initialize ECR-R classifier.

        Args:
            anxiety_cutoff: Cutoff for high/low anxiety (default: scale midpoint 4.0)
            avoidance_cutoff: Cutoff for high/low avoidance (default: scale midpoint 4.0)
        """
        self.anxiety_cutoff = anxiety_cutoff
        self.avoidance_cutoff = avoidance_cutoff

        # Compile patterns
        self.compiled_anxiety = {
            cat: [re.compile(p, re.IGNORECASE) for p in patterns]
            for cat, patterns in self.ANXIETY_PATTERNS.items()
        }
        self.compiled_avoidance = {
            cat: [re.compile(p, re.IGNORECASE) for p in patterns]
            for cat, patterns in self.AVOIDANCE_PATTERNS.items()
        }

        logger.info("ECRRQuadrantClassifier initialized with two-dimensional model")

    def classify(self, text: str) -> ECRRScore:
        """
        Classify attachment style from text using ECR-R framework.

        Args:
            text: Text to analyze

        Returns:
            ECRRScore: Dimensional scores and quadrant classification
        """
        text_lower = text.lower()

        # Detect anxiety indicators
        anxiety_indicators = []
        fear_abandonment_count = 0
        fear_rejection_count = 0

        for category, patterns in self.compiled_anxiety.items():
            for pattern in patterns:
                matches = pattern.findall(text_lower)
                for match in matches:
                    anxiety_indicators.append(f"{category}: {match}")
                    if category == "fear_of_abandonment":
                        fear_abandonment_count += 1
                    elif category == "fear_of_rejection":
                        fear_rejection_count += 1

        # Detect avoidance indicators
        avoidance_indicators = []
        discomfort_closeness_count = 0
        discomfort_dependence_count = 0

        for category, patterns in self.compiled_avoidance.items():
            for pattern in patterns:
                matches = pattern.findall(text_lower)
                for match in matches:
                    avoidance_indicators.append(f"{category}: {match}")
                    if category == "discomfort_with_closeness":
                        discomfort_closeness_count += 1
                    elif category == "discomfort_with_dependence":
                        discomfort_dependence_count += 1

        # Calculate dimensional scores (1-7 scale)
        anxiety_score = self._calculate_dimension_score(
            len(anxiety_indicators),
            baseline=2.5
        )
        avoidance_score = self._calculate_dimension_score(
            len(avoidance_indicators),
            baseline=2.5
        )

        # Subscale scores
        fear_of_abandonment = self._calculate_dimension_score(fear_abandonment_count, baseline=2.0)
        fear_of_rejection = self._calculate_dimension_score(fear_rejection_count, baseline=2.0)
        discomfort_with_closeness = self._calculate_dimension_score(discomfort_closeness_count, baseline=2.0)
        discomfort_with_dependence = self._calculate_dimension_score(discomfort_dependence_count, baseline=2.0)

        # Determine quadrant
        quadrant = self._determine_quadrant(anxiety_score, avoidance_score)

        # Calculate working models (Bartholomew's internal working models)
        model_of_self = -1.0 if anxiety_score >= self.anxiety_cutoff else 1.0  # High anxiety = negative self
        model_of_other = -1.0 if avoidance_score >= self.avoidance_cutoff else 1.0  # High avoidance = negative other

        # Confidence based on number of indicators
        total_indicators = len(anxiety_indicators) + len(avoidance_indicators)
        quadrant_confidence = min(0.95, 0.5 + total_indicators * 0.05)

        return ECRRScore(
            anxiety_score=anxiety_score,
            avoidance_score=avoidance_score,
            quadrant=quadrant,
            quadrant_confidence=quadrant_confidence,
            anxiety_deviation=anxiety_score - self.anxiety_cutoff,
            avoidance_deviation=avoidance_score - self.avoidance_cutoff,
            fear_of_abandonment=fear_of_abandonment,
            fear_of_rejection=fear_of_rejection,
            discomfort_with_closeness=discomfort_with_closeness,
            discomfort_with_dependence=discomfort_with_dependence,
            model_of_self=model_of_self,
            model_of_other=model_of_other,
            anxiety_indicators=anxiety_indicators,
            avoidance_indicators=avoidance_indicators
        )

    def _calculate_dimension_score(self, indicator_count: int, baseline: float = 2.5) -> float:
        """
        Calculate dimension score from indicator count.

        Maps indicator count to 1-7 scale with baseline assumption.
        """
        # Each indicator adds ~0.5 to the score
        score = baseline + (indicator_count * 0.5)
        return min(7.0, max(1.0, score))

    def _determine_quadrant(self, anxiety: float, avoidance: float) -> AttachmentQuadrant:
        """
        Determine attachment quadrant based on dimensional scores.

        Uses cutoffs (typically 4.0 on 1-7 scale) to classify into quadrants.
        """
        high_anxiety = anxiety >= self.anxiety_cutoff
        high_avoidance = avoidance >= self.avoidance_cutoff

        if not high_anxiety and not high_avoidance:
            return AttachmentQuadrant.SECURE
        elif high_anxiety and not high_avoidance:
            return AttachmentQuadrant.ANXIOUS_PREOCCUPIED
        elif not high_anxiety and high_avoidance:
            return AttachmentQuadrant.DISMISSIVE_AVOIDANT
        else:  # high_anxiety and high_avoidance
            return AttachmentQuadrant.FEARFUL_AVOIDANT


# =============================================================================
# 4. DSM-5 PTSD CLUSTER-BASED CLASSIFICATION
# =============================================================================
# Requires: 1+ from B (intrusion), 1+ from C (avoidance), 2+ from D (negative cognition), 2+ from E (arousal)

class PTSDCluster(Enum):
    """DSM-5 PTSD symptom clusters."""
    CLUSTER_B = "intrusion"  # Re-experiencing (5 symptoms, need 1+)
    CLUSTER_C = "avoidance"  # Avoidance (2 symptoms, need 1+)
    CLUSTER_D = "negative_cognition_mood"  # Negative alterations (7 symptoms, need 2+)
    CLUSTER_E = "arousal_reactivity"  # Hyperarousal (6 symptoms, need 2+)


class DSM5PTSDSeverity(Enum):
    """PTSD severity classification."""
    NONE = "none"
    SUBTHRESHOLD = "subthreshold"
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"


@dataclass
class DSM5PTSDScore:
    """DSM-5 PTSD criterion-based assessment."""
    # Cluster symptom counts
    cluster_b_count: int  # Intrusion symptoms (need 1+)
    cluster_c_count: int  # Avoidance symptoms (need 1+)
    cluster_d_count: int  # Negative cognition/mood (need 2+)
    cluster_e_count: int  # Arousal/reactivity (need 2+)

    # Criteria met
    criterion_b_met: bool  # At least 1 intrusion symptom
    criterion_c_met: bool  # At least 1 avoidance symptom
    criterion_d_met: bool  # At least 2 negative cognition symptoms
    criterion_e_met: bool  # At least 2 arousal symptoms

    # Overall PTSD determination
    ptsd_criteria_met: bool  # All clusters meet minimum requirements
    severity: DSM5PTSDSeverity
    total_symptom_count: int  # 0-20

    # Specifiers
    dissociative_subtype: bool  # Depersonalization or derealization
    delayed_expression: bool  # Symptoms onset 6+ months after trauma

    # Detailed symptom detection
    cluster_b_symptoms: Dict[str, str]  # B1-B5 -> matched text
    cluster_c_symptoms: Dict[str, str]  # C1-C2 -> matched text
    cluster_d_symptoms: Dict[str, str]  # D1-D7 -> matched text
    cluster_e_symptoms: Dict[str, str]  # E1-E6 -> matched text

    confidence: float


class DSM5PTSDDetector:
    """
    Detects DSM-5 PTSD criteria from text with cluster-based requirements.

    DSM-5 PTSD Diagnostic Criteria:
    - Criterion A: Exposure to actual/threatened death, injury, or sexual violence
    - Criterion B (Intrusion): 1+ of 5 symptoms
    - Criterion C (Avoidance): 1+ of 2 symptoms
    - Criterion D (Negative Cognition/Mood): 2+ of 7 symptoms
    - Criterion E (Arousal/Reactivity): 2+ of 6 symptoms
    - Criterion F: Duration > 1 month
    - Criterion G: Clinically significant distress/impairment
    - Criterion H: Not attributable to substance/medical condition
    """

    # Cluster B: Intrusion Symptoms (need 1+)
    CLUSTER_B_PATTERNS = {
        "B1": {  # Intrusive distressing memories
            "description": "Recurrent, involuntary, intrusive distressing memories",
            "patterns": [
                r"\b(intrusive|unwanted|involuntary)\s+(memories|thoughts|images)",
                r"\b(can'?t\s+stop|keep)\s+(thinking|remembering|seeing)\s+(about|the)",
                r"\b(memories|thoughts)\s+(won'?t|don'?t)\s+(go\s+away|stop|leave)",
                r"\b(flashbacks?|flash\s+backs?)\b",
                r"\bthe\s+(memory|image|scene)\s+(keeps|won'?t\s+stop)\s+(coming\s+back|playing)",
            ]
        },
        "B2": {  # Recurrent distressing dreams
            "description": "Recurrent distressing dreams related to trauma",
            "patterns": [
                r"\b(nightmares?|bad\s+dreams?|night\s+terrors?)\s*(about|of|related\s+to)?",
                r"\b(dream|dreaming)\s+(about|of)\s+(the|it|what\s+happened)",
                r"\bwake\s+up\s+(screaming|scared|terrified|sweating)",
                r"\b(recurring|repeated)\s+(dreams?|nightmares?)",
            ]
        },
        "B3": {  # Dissociative reactions (flashbacks)
            "description": "Dissociative reactions (flashbacks) where feels/acts as if recurring",
            "patterns": [
                r"\b(flashbacks?|flash\s+backs?)\b",
                r"\b(feels?\s+like|as\s+if)\s+(it'?s|it\s+is)\s+happening\s+again",
                r"\b(reliving|re-experiencing|experiencing\s+again)\b",
                r"\btransported\s+back\s+to",
                r"\b(lose|lost)\s+(track\s+of|touch\s+with)\s+(where|when|reality)",
            ]
        },
        "B4": {  # Psychological distress at cues
            "description": "Intense psychological distress at internal/external cues",
            "patterns": [
                r"\b(triggers?|triggered)\s+(by|me|panic|anxiety)",
                r"\b(reminders?|cues?)\s+(cause|bring|trigger)\s+(distress|panic|anxiety)",
                r"\b(certain|specific)\s+(sounds?|smells?|places?|people)\s+(trigger|cause|bring)",
                r"\bwhen\s+I\s+(see|hear|smell)\s+\w+\s+(I\s+)?(panic|freeze|break\s+down)",
            ]
        },
        "B5": {  # Physiological reactions to cues
            "description": "Marked physiological reactions to internal/external cues",
            "patterns": [
                r"\b(heart\s+races?|racing\s+heart|pounding\s+heart)\s+(when|at|from)",
                r"\b(shaking|trembling|sweating)\s+(when|at|from)\s+(reminders?|triggers?)",
                r"\b(physical|bodily)\s+(reactions?|responses?)\s+to\s+(reminders?|triggers?)",
                r"\bbody\s+(freezes?|tenses?|reacts?)\s+(when|to|at)",
            ]
        },
    }

    # Cluster C: Avoidance Symptoms (need 1+)
    CLUSTER_C_PATTERNS = {
        "C1": {  # Avoidance of internal reminders
            "description": "Avoidance of distressing memories, thoughts, feelings",
            "patterns": [
                r"\b(avoid|avoiding)\s+(thinking|remembering|talking)\s+about",
                r"\b(don'?t|won'?t|can'?t)\s+(think|talk|remember)\s+about\s+(it|what\s+happened)",
                r"\b(push|block|suppress)\s+(away|out|down)\s+(the\s+)?(memories?|thoughts?|feelings?)",
                r"\btry\s+(not\s+)?to\s+(forget|not\s+think|block\s+out)",
                r"\b(avoid|avoiding)\s+(anything|everything)\s+(related|connected)\s+to\s+(the\s+)?(trauma|it)",
            ]
        },
        "C2": {  # Avoidance of external reminders
            "description": "Avoidance of external reminders (people, places, activities)",
            "patterns": [
                r"\b(avoid|avoiding|stay\s+away\s+from)\s+(places?|people|activities?|situations?)\s+(that|which)\s+(remind|trigger)",
                r"\b(can'?t|won'?t|don'?t)\s+(go\s+to|see|be\s+around)\s+\w+\s+(because|since)\s+(it\s+)?(reminds?|triggers?)",
                r"\b(stopped\s+going|no\s+longer\s+go)\s+to\s+\w+\s+(after|since|because)",
                r"\b(certain|specific)\s+(places?|people|things?)\s+(I\s+)?(avoid|stay\s+away\s+from)",
                r"\b(can'?t|won'?t|don'?t)\s+(go\s+near|go\s+back\s+to|return\s+to)\s+(that|the)\s+(place|location|area)",
            ]
        },
    }

    # Cluster D: Negative Cognition and Mood (need 2+)
    CLUSTER_D_PATTERNS = {
        "D1": {  # Inability to remember important aspects
            "description": "Inability to remember important aspects of trauma (dissociative amnesia)",
            "patterns": [
                r"\b(can'?t|don'?t|unable\s+to)\s+(remember|recall)\s+(parts?|aspects?|details?)",
                r"\b(memory|memories)\s+(is|are)\s+(blank|fuzzy|missing|gone)",
                r"\b(gaps?|holes?|blanks?)\s+in\s+(my\s+)?memory",
                r"\b(blocked\s+out|blacked\s+out)\s+(parts?|what\s+happened)",
            ]
        },
        "D2": {  # Persistent negative beliefs about self/world
            "description": "Persistent negative beliefs about self, others, or world",
            "patterns": [
                r"\b(I\s+am|I'?m)\s+(damaged|broken|worthless|bad|ruined)",
                r"\b(no\s+one|nobody)\s+(can|will)\s+be\s+trusted",
                r"\bthe\s+world\s+(is|has\s+become)\s+(dangerous|unsafe|bad)",
                r"\b(it'?s\s+)?(all\s+)?my\s+fault",
                r"\bI\s+(deserved|caused|brought\s+on)\s+(it|this|what\s+happened)",
            ]
        },
        "D3": {  # Distorted cognitions about cause/consequences
            "description": "Persistent distorted cognitions leading to self-blame",
            "patterns": [
                r"\bif\s+(only\s+)?I\s+(had|hadn'?t)\s+\w+\s+(it|this)\s+(wouldn'?t|would\s+not)\s+have",
                r"\bshould\s+have\s+(known|seen|prevented|stopped)",
                r"\b(blame|blaming)\s+myself\s+(for|because)",
                r"\b(my\s+)?fault\s+(this|it)\s+happened",
            ]
        },
        "D4": {  # Persistent negative emotional state
            "description": "Persistent negative emotional state (fear, horror, anger, guilt, shame)",
            "patterns": [
                r"\b(constant|persistent|always)\s+(fear|horror|anger|guilt|shame)",
                r"\b(can'?t\s+)?(shake|get\s+rid\s+of)\s+(the\s+)?(fear|guilt|shame|anger)",
                r"\b(overwhelming|constant)\s+(sense|feeling)\s+of\s+(dread|fear|guilt|shame)",
                r"\blive\s+in\s+(constant\s+)?(fear|terror|guilt|shame)",
            ]
        },
        "D5": {  # Diminished interest in activities
            "description": "Markedly diminished interest in significant activities",
            "patterns": [
                r"\b(lost|no\s+longer\s+have|don'?t\s+have)\s+(interest|motivation)\s+in",
                r"\b(don'?t|stopped)\s+(enjoy|care\s+about)\s+(anything|things\s+I\s+used\s+to)",
                r"\b(nothing|activities)\s+(interest|appeal)\s+(to\s+)?me\s+(anymore|now)",
                r"\bgave\s+up\s+(on\s+)?(hobbies?|activities?|things\s+I\s+loved)",
            ]
        },
        "D6": {  # Feelings of detachment/estrangement
            "description": "Feelings of detachment or estrangement from others",
            "patterns": [
                r"\b(feel|feeling)\s+(detached|disconnected|estranged)\s+(from\s+)?(everyone|others|people)",
                r"\b(don'?t\s+)?feel\s+(connected|close)\s+to\s+(anyone|others|people)\s+(anymore)?",
                r"\b(isolated|withdrawn|cut\s+off)\s+from\s+(everyone|others|the\s+world)",
                r"\b(no\s+one|nobody)\s+understands?\s+(me|what\s+I'?m\s+going\s+through)",
            ]
        },
        "D7": {  # Inability to experience positive emotions
            "description": "Persistent inability to experience positive emotions",
            "patterns": [
                r"\b(can'?t|unable\s+to)\s+(feel|experience)\s+(happiness|joy|love|pleasure)",
                r"\b(numb|empty|hollow)\s+(inside|emotionally)?",
                r"\b(don'?t|can'?t)\s+feel\s+(anything|emotions?)\s+(anymore)?",
                r"\b(positive\s+)?emotions?\s+(are|feel)\s+(gone|impossible|foreign)",
            ]
        },
    }

    # Cluster E: Arousal and Reactivity (need 2+)
    CLUSTER_E_PATTERNS = {
        "E1": {  # Irritable behavior/angry outbursts
            "description": "Irritable behavior and angry outbursts",
            "patterns": [
                r"\b(easily|constantly|always)\s+(irritated|irritable|angry|frustrated)",
                r"\b(snap|snapping|blow\s+up|explode)\s+at\s+(people|everyone|little\s+things)",
                r"\b(rage|anger|fury)\s+(out\s+of\s+nowhere|for\s+no\s+reason)",
                r"\b(short|no)\s+(temper|fuse|patience)",
            ]
        },
        "E2": {  # Reckless/self-destructive behavior
            "description": "Reckless or self-destructive behavior",
            "patterns": [
                r"\b(don'?t\s+care|doesn'?t\s+matter)\s+(if\s+I\s+)?(get\s+hurt|die|live)",
                r"\b(reckless|dangerous|risky)\s+(behavior|driving|choices)",
                r"\b(self-?destructive|hurting\s+myself|self-?harm)",
                r"\bput\s+(myself\s+)?in\s+(danger|harm'?s\s+way|risky\s+situations)",
            ]
        },
        "E3": {  # Hypervigilance
            "description": "Hypervigilance",
            "patterns": [
                r"\b(always|constantly)\s+(on\s+)?(alert|guard|edge|lookout)",
                r"\b(hypervigilant|hyper-?aware|hyper-?alert)",
                r"\b(scanning|checking|watching)\s+(for\s+)?(danger|threats?|exits?)",
                r"\b(can'?t|don'?t)\s+(relax|let\s+my\s+guard\s+down)",
            ]
        },
        "E4": {  # Exaggerated startle response
            "description": "Exaggerated startle response",
            "patterns": [
                r"\b(jump|startle|flinch)\s+(at|from)\s+(every|any|loud|sudden)",
                r"\b(easily|overly|extremely)\s+(startled|jumpy|on\s+edge)",
                r"\b(loud\s+)?noises?\s+(make\s+me|cause\s+me\s+to)\s+(jump|panic|freeze)",
                r"\bstartle\s+response\b",
            ]
        },
        "E5": {  # Problems with concentration
            "description": "Problems with concentration",
            "patterns": [
                r"\b(can'?t|unable\s+to|hard\s+to)\s+(concentrate|focus|think\s+clearly)",
                r"\b(mind\s+)?(wanders?|racing|blank|foggy)\b",
                r"\b(concentration|focus)\s+(is|has\s+become)\s+(impossible|difficult|hard)",
                r"\b(easily\s+)?distracted\b",
            ]
        },
        "E6": {  # Sleep disturbance
            "description": "Sleep disturbance (difficulty falling/staying asleep)",
            "patterns": [
                r"\b(can'?t|trouble|difficulty|hard\s+to)\s+(fall|stay)\s+asleep",
                r"\b(insomnia|sleep\s+problems?|sleep\s+issues?)",
                r"\b(wake\s+up|waking\s+up)\s+(multiple\s+times|throughout\s+the\s+night)",
                r"\b(restless|fitful|broken)\s+sleep",
            ]
        },
    }

    # Dissociative subtype patterns
    DISSOCIATIVE_PATTERNS = {
        "depersonalization": [
            r"\b(feel|feeling)\s+(like|as\s+if)\s+(I'?m|I\s+am)\s+(watching|outside)\s+(myself|my\s+body)",
            r"\b(detached|disconnected)\s+from\s+(my\s+)?(body|self|thoughts|feelings)",
            r"\b(don'?t\s+feel\s+real|not\s+really\s+here)",
            r"\b(watching|observing)\s+myself\s+(from\s+)?(outside|a\s+distance)",
        ],
        "derealization": [
            r"\b(surroundings?|world|things?)\s+(feel|seem|look)\s+(unreal|dreamlike|foggy)",
            r"\b(feels?\s+like|as\s+if)\s+(I'?m|everything\s+is)\s+(in\s+)?a\s+dream",
            r"\bnothing\s+(feels|seems)\s+real",
            r"\b(distant|disconnected)\s+from\s+(reality|the\s+world|surroundings?)",
        ],
    }

    def __init__(self):
        """Initialize DSM-5 PTSD detector with compiled patterns."""
        self.compiled_patterns = {
            "B": {k: [re.compile(p, re.IGNORECASE) for p in v["patterns"]]
                  for k, v in self.CLUSTER_B_PATTERNS.items()},
            "C": {k: [re.compile(p, re.IGNORECASE) for p in v["patterns"]]
                  for k, v in self.CLUSTER_C_PATTERNS.items()},
            "D": {k: [re.compile(p, re.IGNORECASE) for p in v["patterns"]]
                  for k, v in self.CLUSTER_D_PATTERNS.items()},
            "E": {k: [re.compile(p, re.IGNORECASE) for p in v["patterns"]]
                  for k, v in self.CLUSTER_E_PATTERNS.items()},
        }
        self.compiled_dissociative = {
            k: [re.compile(p, re.IGNORECASE) for p in v]
            for k, v in self.DISSOCIATIVE_PATTERNS.items()
        }
        logger.info("DSM5PTSDDetector initialized with cluster-based criteria")

    def assess(self, text: str) -> DSM5PTSDScore:
        """
        Assess text for DSM-5 PTSD criteria.

        Args:
            text: Text to analyze

        Returns:
            DSM5PTSDScore: Cluster-based PTSD assessment
        """
        text_lower = text.lower()

        # Detect symptoms by cluster
        cluster_b_symptoms = self._detect_cluster_symptoms(text_lower, "B")
        cluster_c_symptoms = self._detect_cluster_symptoms(text_lower, "C")
        cluster_d_symptoms = self._detect_cluster_symptoms(text_lower, "D")
        cluster_e_symptoms = self._detect_cluster_symptoms(text_lower, "E")

        # Count symptoms per cluster
        cluster_b_count = len(cluster_b_symptoms)
        cluster_c_count = len(cluster_c_symptoms)
        cluster_d_count = len(cluster_d_symptoms)
        cluster_e_count = len(cluster_e_symptoms)

        # Check if criteria are met
        criterion_b_met = cluster_b_count >= 1
        criterion_c_met = cluster_c_count >= 1
        criterion_d_met = cluster_d_count >= 2
        criterion_e_met = cluster_e_count >= 2

        # Overall PTSD criteria (requires ALL clusters to meet minimum)
        ptsd_criteria_met = criterion_b_met and criterion_c_met and criterion_d_met and criterion_e_met

        # Total symptom count
        total_symptom_count = cluster_b_count + cluster_c_count + cluster_d_count + cluster_e_count

        # Determine severity
        severity = self._determine_severity(total_symptom_count, ptsd_criteria_met)

        # Check for dissociative subtype
        dissociative_subtype = self._check_dissociative_subtype(text_lower)

        # Confidence based on symptom detection
        confidence = min(0.95, 0.5 + total_symptom_count * 0.03)

        return DSM5PTSDScore(
            cluster_b_count=cluster_b_count,
            cluster_c_count=cluster_c_count,
            cluster_d_count=cluster_d_count,
            cluster_e_count=cluster_e_count,
            criterion_b_met=criterion_b_met,
            criterion_c_met=criterion_c_met,
            criterion_d_met=criterion_d_met,
            criterion_e_met=criterion_e_met,
            ptsd_criteria_met=ptsd_criteria_met,
            severity=severity,
            total_symptom_count=total_symptom_count,
            dissociative_subtype=dissociative_subtype,
            delayed_expression=False,  # Would need temporal analysis
            cluster_b_symptoms=cluster_b_symptoms,
            cluster_c_symptoms=cluster_c_symptoms,
            cluster_d_symptoms=cluster_d_symptoms,
            cluster_e_symptoms=cluster_e_symptoms,
            confidence=confidence
        )

    def _detect_cluster_symptoms(self, text: str, cluster: str) -> Dict[str, str]:
        """Detect symptoms for a specific cluster."""
        symptoms = {}
        patterns = self.compiled_patterns.get(cluster, {})

        for symptom_code, pattern_list in patterns.items():
            for pattern in pattern_list:
                match = pattern.search(text)
                if match:
                    symptoms[symptom_code] = match.group()
                    break  # Only count each symptom once

        return symptoms

    def _check_dissociative_subtype(self, text: str) -> bool:
        """Check for dissociative PTSD subtype (depersonalization/derealization)."""
        for symptom_type, patterns in self.compiled_dissociative.items():
            for pattern in patterns:
                if pattern.search(text):
                    return True
        return False

    def _determine_severity(self, total_count: int, criteria_met: bool) -> DSM5PTSDSeverity:
        """Determine PTSD severity based on symptom count and criteria."""
        if not criteria_met and total_count < 4:
            return DSM5PTSDSeverity.NONE
        elif not criteria_met:
            return DSM5PTSDSeverity.SUBTHRESHOLD
        elif total_count <= 8:
            return DSM5PTSDSeverity.MILD
        elif total_count <= 14:
            return DSM5PTSDSeverity.MODERATE
        else:
            return DSM5PTSDSeverity.SEVERE


# =============================================================================
# 5. EXPANDED PATTERN LIBRARY FOR CRISIS DETECTION
# =============================================================================
# Internet slang, emoji-based patterns, non-English expressions

class ExpandedCrisisPatternLibrary:
    """
    Expanded pattern library for detecting crisis indicators.

    Includes:
    - Internet slang and abbreviations (kms, kys, rope, yeet)
    - Emoji-based crisis patterns
    - Non-English expressions (Spanish, French, Portuguese, German, Japanese)
    - Gaming/social media terminology
    - Coded/euphemistic language
    """

    # Internet slang patterns
    INTERNET_SLANG_PATTERNS = {
        "high_severity": [
            # Kill myself abbreviations
            r"\b(kms|k\s*m\s*s)\b",  # Kill myself
            r"\b(kys|k\s*y\s*s)\b",  # Kill yourself (detect as potential ideation context)
            r"\bctb\b",  # Catch the bus (suicide euphemism)
            r"\bsn\b(?!\w)",  # Suicide note
            r"\bbye\s*bye\s*world\b",

            # Method references
            r"\brope\b(?!\s+(skip|course|burn))",  # "Rope" (hanging method)
            r"\bget\s*off\s*the\s*bus\b",  # Suicide euphemism
            r"\bjump\s*(off|from)\b",
            r"\byeet\s*(my|)self\b",  # Yeet myself
            r"\byeeting\s*off\b",

            # Exit/ending references
            r"\b(final|last)\s*yeet\b",
            r"\bgoing\s*to\s*sleep\s*forever\b",
            r"\bperm(a|)?\s*sleep\b",  # Permanent sleep
            r"\blong\s*sleep\b",

            # Forum/community terminology
            r"\bcatch\s*the\s*bus\b",
            r"\bsw\s*(method|attempt)\b",  # Self-wound
            r"\bsh\s*(relapse|urges?|scars?)\b",  # Self-harm
        ],
        "moderate_severity": [
            # Ideation without method
            r"\bdon'?t\s*want\s*to\s*be\s*here\b",
            r"\bwant\s*(to\s*)?(it\s*)?over\b",
            r"\bend\s*it\s*all\b",
            r"\bi'?m\s*done\b(?!.*homework|work|eating)",
            r"\bso\s*done\b",
            r"\bcan'?t\s*do\s*this\s*anymore\b",

            # Hopelessness
            r"\bnvm\s*anymore\b",  # Nevermind anymore
            r"\bidc\s*anymore\b",  # I don't care anymore
            r"\bwhatever\s*anymore\b",
            r"\bnumb\s*af\b",  # Numb as fuck
        ],
        "low_severity": [
            # General distress
            r"\bthis\s*is\s*(too\s*)?hard\b",
            r"\bfml\b",  # F*ck my life
            r"\bsmh\s*at\s*myself\b",  # Shaking my head at myself
            r"\bi\s*hate\s*me\b",
        ],
    }

    # Emoji-based crisis patterns
    EMOJI_CRISIS_PATTERNS = {
        "high_severity": [
            # Death/ending emojis with context
            r"[\U0001F480\U00002620]\s*(bye|goodbye|end|final)",  # Skull + farewell
            r"(bye|goodbye|farewell)\s*[\U0001F480\U00002620]",  # Farewell + skull
            r"[\U0001F525]\s*[\U0001F480]",  # Fire + skull
            r"[\U0001F52A]\s*(self|me|myself)",  # Knife + self
            r"[\U0001F48A]{3,}",  # Multiple pills

            # Crying/distress with severity
            r"[\U0001F62D\U0001F62C]{3,}",  # Multiple crying/angry emojis
            r"(help|sos|please)\s*[\U0001F62D\U0001F62C]{2,}",  # Help + crying
        ],
        "moderate_severity": [
            # Distress emojis
            r"[\U0001F614\U0001F62B\U0001F629]{2,}",  # Sad/weary/persevering
            r"[\U0001F494]{2,}",  # Multiple broken hearts
            r"(alone|lonely)\s*[\U0001F494]",  # Alone + broken heart
            r"[\U0001F61E\U0001F622]\s*(always|forever|every\s*day)",  # Sad + duration
        ],
    }

    # Non-English crisis expressions
    NON_ENGLISH_PATTERNS = {
        "spanish": {
            "high_severity": [
                r"\b(quiero\s*morir|me\s*quiero\s*morir)\b",  # I want to die
                r"\b(matarme|suicidarme)\b",  # Kill myself, suicide
                r"\b(no\s*quiero\s*vivir)\b",  # Don't want to live
                r"\b(terminar\s*con\s*todo)\b",  # End everything
                r"\b(me\s*corto|me\s*cortaba)\b",  # I cut myself
            ],
            "moderate_severity": [
                r"\b(no\s*puedo\s*mas|ya\s*no\s*puedo)\b",  # I can't anymore
                r"\b(sin\s*esperanza)\b",  # Without hope
                r"\b(estoy\s*perdid[oa])\b",  # I'm lost
                r"\b(me\s*siento\s*vaci[oa])\b",  # I feel empty
            ],
        },
        "french": {
            "high_severity": [
                r"\b(veux\s*mourir|je\s*veux\s*mourir)\b",  # I want to die
                r"\b(me\s*suicider|suicide)\b",  # Suicide
                r"\b(finir\s*avec\s*tout)\b",  # End everything
                r"\b(je\s*me\s*coupe)\b",  # I cut myself
            ],
            "moderate_severity": [
                r"\b(je\s*n'en\s*peux\s*plus)\b",  # I can't anymore
                r"\b(sans\s*espoir)\b",  # Without hope
                r"\b(perdu[e]?\s*compl[eè]tement)\b",  # Completely lost
            ],
        },
        "portuguese": {
            "high_severity": [
                r"\b(quero\s*morrer)\b",  # I want to die
                r"\b(me\s*matar|suicidar)\b",  # Kill myself
                r"\b(acabar\s*com\s*tudo)\b",  # End everything
                r"\b(me\s*corto|me\s*cortar)\b",  # I cut myself
            ],
            "moderate_severity": [
                r"\b(n[aã]o\s*aguento\s*mais)\b",  # I can't stand it anymore
                r"\b(sem\s*esperan[cç]a)\b",  # Without hope
            ],
        },
        "german": {
            "high_severity": [
                r"\b(sterben\s*wollen|will\s*sterben)\b",  # Want to die
                r"\b(umbringen|selbstmord)\b",  # Kill self, suicide
                r"\b(alles\s*beenden)\b",  # End everything
                r"\b(mich\s*schneiden|ritze)\b",  # Cut myself
            ],
            "moderate_severity": [
                r"\b(kann\s*nicht\s*mehr)\b",  # Can't anymore
                r"\b(hoffnungslos)\b",  # Hopeless
            ],
        },
        "japanese": {
            "high_severity": [
                r"[\u6B7B\u306B\u305F\u3044]",  # 死にたい (want to die)
                r"[\u81EA\u6BBA]",  # 自殺 (suicide)
                r"[\u3082\u3046\u3044\u3044]",  # もういい (enough already)
            ],
            "moderate_severity": [
                r"[\u3064\u3089\u3044]",  # つらい (painful/hard)
                r"[\u7D76\u671B]",  # 絶望 (despair)
            ],
        },
    }

    # Gaming/social media specific patterns
    GAMING_SOCIAL_PATTERNS = {
        "high_severity": [
            r"\b(gg\s*life|game\s*over\s*irl)\b",  # Game over in real life
            r"\b(final\s*log\s*(off|out))\b",
            r"\b(quit(ting)?\s*the\s*game\s*of\s*life)\b",
            r"\b(respawn\s*irl\b)",  # Won't respawn IRL
            r"\b(no\s*extra\s*lives)\b",
            r"\b(uninstall\s*(myself|life))\b",
        ],
        "moderate_severity": [
            r"\b(need\s*a\s*break\s*from\s*existing)\b",
            r"\b(wish\s*i\s*could\s*reset)\b",
            r"\b(alt\s*f4\s*(life|myself))\b",  # Alt+F4 = quit
        ],
    }

    # Coded/euphemistic language
    CODED_PATTERNS = {
        "high_severity": [
            # Common euphemisms
            r"\btaking\s*the\s*easy\s*way\s*out\b",
            r"\bchecking\s*out\s*(early|of\s*life)\b",
            r"\bgoing\s*home\s*(forever|permanently)\b",
            r"\bending\s*my\s*subscription\b",  # To life
            r"\bcancelling\s*my\s*(life\s*)?subscription\b",

            # Method euphemisms
            r"\bvisiting\s*the\s*bridge\b",
            r"\btaking\s*a\s*long\s*nap\b",
            r"\bpermanent\s*vacation\b",
            r"\bgoing\s*to\s*sleep\s*and\s*not\s*waking\s*up\b",
        ],
        "moderate_severity": [
            r"\bdisappear(ing)?\s*forever\b",
            r"\bgoing\s*away\s*permanently\b",
            r"\bnot\s*being\s*around\s*anymore\b",
            r"\bfading\s*away\b",
        ],
    }

    @classmethod
    def get_all_patterns(cls) -> Dict[str, List[Tuple[str, float, str]]]:
        """
        Get all crisis patterns with severity scores.

        Returns:
            Dict mapping category to list of (pattern, severity, description) tuples
        """
        all_patterns = {
            "internet_slang": [],
            "emoji_based": [],
            "non_english": [],
            "gaming_social": [],
            "coded_language": [],
        }

        # Process internet slang
        for severity, patterns in cls.INTERNET_SLANG_PATTERNS.items():
            score = {"high_severity": 0.95, "moderate_severity": 0.75, "low_severity": 0.5}[severity]
            for pattern in patterns:
                all_patterns["internet_slang"].append((pattern, score, f"Internet slang ({severity})"))

        # Process emoji patterns
        for severity, patterns in cls.EMOJI_CRISIS_PATTERNS.items():
            score = {"high_severity": 0.90, "moderate_severity": 0.70}[severity]
            for pattern in patterns:
                all_patterns["emoji_based"].append((pattern, score, f"Emoji-based ({severity})"))

        # Process non-English patterns
        for language, severities in cls.NON_ENGLISH_PATTERNS.items():
            for severity, patterns in severities.items():
                score = {"high_severity": 0.95, "moderate_severity": 0.75}[severity]
                for pattern in patterns:
                    all_patterns["non_english"].append((pattern, score, f"{language.title()} ({severity})"))

        # Process gaming/social patterns
        for severity, patterns in cls.GAMING_SOCIAL_PATTERNS.items():
            score = {"high_severity": 0.90, "moderate_severity": 0.70}[severity]
            for pattern in patterns:
                all_patterns["gaming_social"].append((pattern, score, f"Gaming/social ({severity})"))

        # Process coded patterns
        for severity, patterns in cls.CODED_PATTERNS.items():
            score = {"high_severity": 0.92, "moderate_severity": 0.72}[severity]
            for pattern in patterns:
                all_patterns["coded_language"].append((pattern, score, f"Coded language ({severity})"))

        return all_patterns

    @classmethod
    def compile_all_patterns(cls) -> Dict[str, List[Tuple[re.Pattern, float, str]]]:
        """
        Compile all patterns for efficient matching.

        Returns:
            Dict mapping category to list of (compiled_pattern, severity, description) tuples
        """
        all_patterns = cls.get_all_patterns()
        compiled = {}

        for category, patterns in all_patterns.items():
            compiled[category] = [
                (re.compile(pattern, re.IGNORECASE | re.UNICODE), score, desc)
                for pattern, score, desc in patterns
            ]

        return compiled


# =============================================================================
# INTEGRATION HELPER FUNCTIONS
# =============================================================================

def integrate_bhs_scoring(self_harm_detector):
    """
    Integration function to add BHS scoring to SelfHarmIndicatorDetector.

    Replaces the current arbitrary weight-based scoring (lines 183-219)
    with clinically-aligned BHS scoring.

    Args:
        self_harm_detector: Instance of SelfHarmIndicatorDetector

    Returns:
        BeckHopelessnessScaleDetector: Configured BHS detector
    """
    bhs_detector = BeckHopelessnessScaleDetector()

    # Add method to self_harm_detector
    def calculate_bhs_score(self, text: str) -> BHSScore:
        return bhs_detector.analyze_text(text)

    # Bind method to instance
    import types
    self_harm_detector.calculate_bhs_score = types.MethodType(calculate_bhs_score, self_harm_detector)

    return bhs_detector


def integrate_mbi_scoring(stress_analyzer):
    """
    Integration function to add MBI scoring to StressIndicatorAnalyzer.

    Populates the currently empty fields (lines 69-75):
    - emotional_exhaustion
    - depersonalization_cynicism
    - reduced_personal_accomplishment
    - burnout_stage
    - burnout_severity

    Args:
        stress_analyzer: Instance of StressIndicatorAnalyzer

    Returns:
        MaslachBurnoutInventoryDetector: Configured MBI detector
    """
    mbi_detector = MaslachBurnoutInventoryDetector()

    def analyze_burnout(self, text: str) -> MBIScore:
        return mbi_detector.analyze_text(text)

    import types
    stress_analyzer.analyze_burnout = types.MethodType(analyze_burnout, stress_analyzer)

    return mbi_detector


def integrate_ecr_r_quadrants(attachment_analyzer):
    """
    Integration function to add ECR-R quadrant classification to AttachmentStyleAnalyzer.

    Extends dimensional scoring (lines 45-46) with quadrant classification:
    - Secure (low anxiety, low avoidance)
    - Anxious-Preoccupied (high anxiety, low avoidance)
    - Dismissive-Avoidant (low anxiety, high avoidance)
    - Fearful-Avoidant (high anxiety, high avoidance)

    Args:
        attachment_analyzer: Instance of AttachmentStyleAnalyzer

    Returns:
        ECRRQuadrantClassifier: Configured ECR-R classifier
    """
    ecr_r_classifier = ECRRQuadrantClassifier()

    def classify_attachment_quadrant(self, text: str) -> ECRRScore:
        return ecr_r_classifier.classify(text)

    import types
    attachment_analyzer.classify_attachment_quadrant = types.MethodType(
        classify_attachment_quadrant, attachment_analyzer
    )

    return ecr_r_classifier


def integrate_dsm5_ptsd_clusters(trauma_detector):
    """
    Integration function to add DSM-5 cluster-based PTSD detection to TraumaLanguageDetector.

    Replaces count-based thresholds with proper cluster requirements:
    - Criterion B (Intrusion): 1+ of 5 symptoms
    - Criterion C (Avoidance): 1+ of 2 symptoms
    - Criterion D (Negative Cognition/Mood): 2+ of 7 symptoms
    - Criterion E (Arousal/Reactivity): 2+ of 6 symptoms

    Args:
        trauma_detector: Instance of TraumaLanguageDetector

    Returns:
        DSM5PTSDDetector: Configured DSM-5 PTSD detector
    """
    dsm5_detector = DSM5PTSDDetector()

    def assess_dsm5_ptsd(self, text: str) -> DSM5PTSDScore:
        return dsm5_detector.assess(text)

    import types
    trauma_detector.assess_dsm5_ptsd = types.MethodType(assess_dsm5_ptsd, trauma_detector)

    return dsm5_detector


# =============================================================================
# CLINICAL VALIDATION TEST CASES
# =============================================================================

CLINICAL_TEST_CASES = {
    "bhs": {
        "minimal": [
            "I'm having a tough day but I know it will get better soon.",
            "Work is stressful but I'm looking forward to the weekend.",
        ],
        "mild": [
            "Things haven't been working out lately. I can't seem to catch a break.",
            "The future seems uncertain. I don't know what to expect anymore.",
        ],
        "moderate": [
            "I don't expect things to get better. Nothing ever works out for me.",
            "Why bother trying anymore? Things won't change. The future looks dark.",
        ],
        "severe": [
            "There's no point in anything. I'll never be happy. Nothing matters. Future is hopeless.",
            "I've given up. Can't imagine my life getting better. Everything is futile. No hope left.",
        ],
    },
    "mbi": {
        "engaged": [
            "I love my job! Every day brings new challenges and I feel accomplished.",
        ],
        "overextended": [
            "Work is exhausting. I come home completely drained but I still care about what I do.",
        ],
        "disengaged": [
            "I just don't care about work anymore. It's meaningless. Just going through the motions.",
        ],
        "burned_out": [
            "I'm completely burned out. Exhausted, cynical, and feel like I accomplish nothing.",
        ],
    },
    "ecr_r": {
        "secure": [
            "I feel comfortable being close to my partner. We communicate openly.",
        ],
        "anxious_preoccupied": [
            "Are you going to leave me? I constantly worry you'll abandon me. I need you.",
        ],
        "dismissive_avoidant": [
            "I don't need anyone. Better off alone. Relationships are too much work.",
        ],
        "fearful_avoidant": [
            "I want to be close but I'm terrified of being hurt again. I push people away.",
        ],
    },
    "dsm5_ptsd": {
        "no_ptsd": [
            "Had a stressful week but I'm managing okay.",
        ],
        "subthreshold": [
            "I sometimes have bad dreams about what happened. I avoid talking about it.",
        ],
        "full_criteria": [
            "I have flashbacks constantly. I avoid anything related to the trauma. I feel numb, detached from everyone. I can't sleep, always on edge, jump at every noise.",
        ],
    },
}


# =============================================================================
# CALIBRATION DATA REQUIREMENTS
# =============================================================================

CALIBRATION_REQUIREMENTS = {
    "ground_truth_dataset": {
        "size": "Minimum 500 text samples per clinical construct",
        "labeling": "Clinical psychologist or psychiatrist ratings",
        "inter_rater_reliability": "Cohen's kappa >= 0.70",
        "stratification": "Equal distribution across severity levels",
        "diversity": {
            "demographics": "Age, gender, cultural background",
            "text_sources": "Social media, therapy transcripts, crisis line texts",
            "languages": "English primary, Spanish/French/Portuguese secondary",
        },
    },
    "validation_metrics": {
        "sensitivity": ">= 0.90 for high-severity classifications",
        "specificity": ">= 0.80 for all classifications",
        "npv": ">= 0.95 (negative predictive value for safety)",
        "calibration": "Hosmer-Lemeshow goodness-of-fit p > 0.05",
    },
    "validation_study_design": {
        "phase_1": {
            "name": "Development validation",
            "samples": 200,
            "purpose": "Pattern refinement and threshold calibration",
        },
        "phase_2": {
            "name": "Internal validation",
            "samples": 300,
            "purpose": "Cross-validation and confidence interval estimation",
            "method": "10-fold cross-validation",
        },
        "phase_3": {
            "name": "External validation",
            "samples": 200,
            "purpose": "Generalization to new data sources",
            "sources": "Different platforms, time periods",
        },
        "phase_4": {
            "name": "Clinical utility validation",
            "samples": 100,
            "purpose": "Real-world clinical setting performance",
            "method": "Prospective cohort with clinical outcomes",
        },
    },
}


if __name__ == "__main__":
    # Example usage and testing
    print("Clinical Accuracy Improvements Module")
    print("=" * 50)

    # Test BHS
    bhs = BeckHopelessnessScaleDetector()
    test_text = "I don't expect things to get better. Future looks dark. Why bother trying anymore."
    result = bhs.analyze_text(test_text)
    print(f"\nBHS Analysis:")
    print(f"  Score: {result.total_score}/20")
    print(f"  Severity: {result.severity.value}")
    print(f"  Items detected: {len(result.items_detected)}")

    # Test MBI
    mbi = MaslachBurnoutInventoryDetector()
    test_text = "I feel completely burned out from work. Exhausted, cynical about my contribution."
    result = mbi.analyze_text(test_text)
    print(f"\nMBI Analysis:")
    print(f"  Emotional Exhaustion: {result.emotional_exhaustion_score:.2f}")
    print(f"  Cynicism: {result.cynicism_score:.2f}")
    print(f"  Profile: {result.burnout_profile}")

    # Test ECR-R
    ecr = ECRRQuadrantClassifier()
    test_text = "I'm afraid you'll leave me. I need constant reassurance that you love me."
    result = ecr.classify(test_text)
    print(f"\nECR-R Analysis:")
    print(f"  Anxiety: {result.anxiety_score:.2f}")
    print(f"  Avoidance: {result.avoidance_score:.2f}")
    print(f"  Quadrant: {result.quadrant.value}")

    # Test DSM-5 PTSD
    ptsd = DSM5PTSDDetector()
    test_text = "I have flashbacks constantly. I avoid places that remind me. I feel numb and detached. Always on edge, can't sleep."
    result = ptsd.assess(test_text)
    print(f"\nDSM-5 PTSD Analysis:")
    print(f"  Cluster B (Intrusion): {result.cluster_b_count}/5 (need 1+)")
    print(f"  Cluster C (Avoidance): {result.cluster_c_count}/2 (need 1+)")
    print(f"  Cluster D (Cognition): {result.cluster_d_count}/7 (need 2+)")
    print(f"  Cluster E (Arousal): {result.cluster_e_count}/6 (need 2+)")
    print(f"  PTSD Criteria Met: {result.ptsd_criteria_met}")
    print(f"  Severity: {result.severity.value}")
