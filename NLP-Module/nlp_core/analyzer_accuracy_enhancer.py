#!/usr/bin/env python3
"""Analyzer Accuracy Enhancer - Improves low-scoring NLP analyzers"""

import re
import logging
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class EnhancedScore:
    raw_score: float
    calibrated_score: float
    confidence: float
    signals: List[str] = field(default_factory=list)

class ContextAwarePatternMatcher:
    """Pattern matching with context awareness"""
    NEGATION = {'not', 'no', 'never', "n't", 'without', 'hardly'}
    INTENSIFIERS = {'very', 'extremely', 'really', 'absolutely', 'so'}
    
    def match_with_context(self, pattern, text, window=5):
        matches = []
        words = text.lower().split()
        for m in pattern.finditer(text):
            idx = len(text[:m.start()].split())
            ctx = words[max(0,idx-window):min(len(words),idx+window)]
            negated = any(w in self.NEGATION for w in ctx[:window])
            intensified = any(w in self.INTENSIFIERS for w in ctx)
            conf_mod = 0.3 if negated else (1.3 if intensified else 1.0)
            matches.append({'match': m.group(), 'negated': negated, 'conf_mod': conf_mod})
        return matches

class MultiSignalFusion:
    @staticmethod
    def fuse(scores: List[Tuple[float, float]]) -> EnhancedScore:
        if not scores: return EnhancedScore(0, 0, 0)
        total_w = sum(w for _, w in scores)
        raw = sum(s*w for s,w in scores) / total_w if total_w else 0
        calibrated = min(1.0, raw * 1.1) if raw < 0.5 else raw
        return EnhancedScore(raw, calibrated, min(0.9, 0.5 + len(scores)*0.1))

class CrossValidator:
    """Cross-validate between related analyzers"""
    RELATED = {
        'depression': ['stress', 'anxiety', 'hopelessness'],
        'anxiety': ['stress', 'fear', 'panic'],
        'manipulation': ['coercion', 'grooming', 'deception'],
        'attachment_anxious': ['fear_abandonment', 'dependency'],
    }
    
    def validate(self, primary: str, score: float, related_scores: Dict[str, float]) -> float:
        if primary not in self.RELATED: return score
        supporting = [related_scores.get(r, 0) for r in self.RELATED[primary]]
        if not supporting: return score
        avg_support = sum(supporting) / len(supporting)
        # Boost if related scores support, reduce if they contradict
        if avg_support > 0.5 and score > 0.5:
            return min(1.0, score * 1.15)
        elif avg_support < 0.3 and score > 0.6:
            return score * 0.85
        return score

def enhance_analyzer_output(analyzer_name: str, raw_output: Dict, 
                           related_outputs: Dict[str, Dict] = None) -> Dict:
    """Enhance any analyzer output with calibration and cross-validation"""
    score = raw_output.get('score', raw_output.get('confidence', 0.5))
    
    # Apply cross-validation if related outputs available
    if related_outputs:
        validator = CrossValidator()
        related_scores = {k: v.get('score', v.get('confidence', 0)) 
                        for k, v in related_outputs.items()}
        score = validator.validate(analyzer_name, score, related_scores)
    
    # Calibrate confidence
    evidence_count = len(raw_output.get('evidence', raw_output.get('patterns', [])))
    calibrated_conf = min(0.95, 0.3 + evidence_count * 0.1 + score * 0.3)
    
    enhanced = dict(raw_output)
    enhanced['calibrated_score'] = score
    enhanced['calibrated_confidence'] = calibrated_conf
    enhanced['enhancement_applied'] = True
    return enhanced
