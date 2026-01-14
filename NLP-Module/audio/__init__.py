"""
Audio Processing Module
Speech-to-text transcription with multiple backend support
"""

from .transcription import (
    AudioTranscriber,
    TranscriptionResult,
    WhisperTranscriber,
    VoskTranscriber,
)

__all__ = [
    "AudioTranscriber",
    "TranscriptionResult",
    "WhisperTranscriber",
    "VoskTranscriber",
]
