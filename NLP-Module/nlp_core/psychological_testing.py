#!/usr/bin/env python3
"""
Psychological Testing Framework
Implements PHQ-9, GAD-7, PCL-5, DASS-21 proxy screening.
"""

import re
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class Severity(Enum):
    NONE = "none"
    MINIMAL = "minimal"
    MILD = "mild"
    MODERATE = "moderate"
    MOD_SEVERE = "moderately_severe"
    SEVERE = "severe"


@dataclass
class Result:
    instrument: str
    score: float
    severity: Severity
    cutoff_met: bool = False
    subscales: Dict[str, float] = field(default_factory=dict)
    confidence: float = 0.0
    evidence: List[str] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)


class PHQ9:
    """PHQ-9 Depression Screener"""
    PATTERNS = {
        'anhedonia': [r'\b(no interest|lost interest|nothing matters|can\'t enjoy)\b'],
        'mood': [r'\b(depressed|sad|hopeless|down|miserable|crying)\b'],
        'sleep': [r'\b(can\'t sleep|insomnia|oversleeping|exhausted)\b'],
        'fatigue': [r'\b(no energy|fatigued|drained|tired)\b'],
        'appetite': [r'\b(no appetite|overeating|can\'t eat)\b'],
        'guilt': [r'\b(guilty|worthless|burden|failure)\b'],
        'concentration': [r'\b(can\'t concentrate|brain fog|can\'t focus)\b'],
        'psychomotor': [r'\b(slowed down|restless|agitated)\b'],
        'suicidal': [r'\b(want to die|suicidal|kill myself|self-harm)\b'],
    }
    
    def __init__(self):
        self.compiled = {d: [re.compile(p, re.I) for p in ps] for d, ps in self.PATTERNS.items()}
    
    def screen(self, text: str) -> Result:
        scores, evidence = {}, []
        for domain, patterns in self.compiled.items():
            matches = [m for p in patterns for m in p.findall(text)]
            scores[domain] = min(3, len(matches))
            if matches: evidence.append(f"{domain}: {matches[0]}")
        
        raw = sum(scores.values())
        sev = (Severity.MINIMAL if raw <= 4 else Severity.MILD if raw <= 9 
               else Severity.MODERATE if raw <= 14 else Severity.MOD_SEVERE if raw <= 19 else Severity.SEVERE)
        flags = ["CRITICAL: Suicidal ideation detected"] if scores.get('suicidal', 0) > 0 else []
        return Result("PHQ-9", raw, sev, raw >= 10, scores, min(0.3 + len(evidence)*0.1, 0.9), evidence, flags)


class GAD7:
    """GAD-7 Anxiety Screener"""
    PATTERNS = {
        'nervous': [r'\b(nervous|anxious|on edge|worried)\b'],
        'uncontrollable': [r'\b(can\'t stop worrying|racing thoughts|obsessing)\b'],
        'excessive': [r'\b(worry about everything|what if|catastrophizing)\b'],
        'restless': [r'\b(restless|can\'t relax|fidgety|jittery)\b'],
        'fatigue': [r'\b(tired|exhausted|worn out)\b'],
        'concentration': [r'\b(can\'t concentrate|distracted)\b'],
        'irritable': [r'\b(irritable|annoyed|short temper)\b'],
        'panic': [r'\b(panic|heart racing|can\'t breathe)\b'],
    }
    
    def __init__(self):
        self.compiled = {d: [re.compile(p, re.I) for p in ps] for d, ps in self.PATTERNS.items()}
    
    def screen(self, text: str) -> Result:
        scores, evidence = {}, []
        for domain, patterns in self.compiled.items():
            matches = [m for p in patterns for m in p.findall(text)]
            scores[domain] = min(3, len(matches))
            if matches: evidence.append(f"{domain}: {matches[0]}")
        
        raw = sum(scores.values())
        sev = (Severity.MINIMAL if raw <= 4 else Severity.MILD if raw <= 9 
               else Severity.MODERATE if raw <= 14 else Severity.SEVERE)
        flags = ["Panic symptoms detected"] if scores.get('panic', 0) >= 2 else []
        return Result("GAD-7", raw, sev, raw >= 10, scores, min(0.3 + len(evidence)*0.1, 0.9), evidence, flags)


class PCL5:
    """PCL-5 PTSD Screener"""
    PATTERNS = {
        'intrusion': [r'\b(flashback|nightmare|reliving|triggered)\b'],
        'avoidance': [r'\b(avoid|stay away|can\'t talk about|numb)\b'],
        'cognition': [r'\b(blame myself|can\'t trust|world is dangerous)\b'],
        'arousal': [r'\b(hypervigilant|startle|on guard|can\'t sleep)\b'],
    }
    
    def __init__(self):
        self.compiled = {d: [re.compile(p, re.I) for p in ps] for d, ps in self.PATTERNS.items()}
    
    def screen(self, text: str) -> Result:
        scores, evidence = {}, []
        for domain, patterns in self.compiled.items():
            matches = [m for p in patterns for m in p.findall(text)]
            scores[domain] = min(5, len(matches) * 2)
            if matches: evidence.append(f"{domain}: {matches[0]}")
        
        raw = sum(scores.values())
        sev = (Severity.MINIMAL if raw <= 10 else Severity.MILD if raw <= 20 
               else Severity.MODERATE if raw <= 40 else Severity.SEVERE)
        return Result("PCL-5", raw, sev, raw >= 31, scores, min(0.3 + len(evidence)*0.1, 0.9), evidence, [])


class PsychTestBattery:
    """Complete psychological testing battery"""
    
    def __init__(self):
        self.phq9 = PHQ9()
        self.gad7 = GAD7()
        self.pcl5 = PCL5()
    
    def run_battery(self, text: str) -> Dict[str, Result]:
        return {
            'depression': self.phq9.screen(text),
            'anxiety': self.gad7.screen(text),
            'trauma': self.pcl5.screen(text),
        }
    
    def get_summary(self, text: str) -> Dict:
        results = self.run_battery(text)
        flags = [f for r in results.values() for f in r.flags]
        max_sev = max(r.severity.value for r in results.values())
        
        return {
            'results': {k: {'score': v.score, 'severity': v.severity.value, 'cutoff_met': v.cutoff_met} 
                       for k, v in results.items()},
            'overall_severity': max_sev,
            'critical_flags': flags,
            'needs_referral': any(r.cutoff_met for r in results.values()),
        }
