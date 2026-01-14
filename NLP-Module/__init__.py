"""
NLP-Module - Standalone NLP Processing System
Production-ready text and audio analysis with 36-pass pipeline

Features:
- 40+ specialized NLP analyzers
- 36-pass processing pipeline with 6 parallel groups
- Audio transcription + NLP analysis
- Batch processing with parallelization
- Smart caching and lazy loading
- Multiple processing presets (quick, deep, clinical, etc.)
"""

__version__ = "2.0.0"
__author__ = "Message Processor Team"

from nlp_module import NLPModule, ModuleConfig, ProcessingResult, ProcessingMode

__all__ = [
    "NLPModule",
    "ModuleConfig",
    "ProcessingResult",
    "ProcessingMode",
    "UnifiedNLPOutput",
    "PRESETS",
    "get_preset",
]
