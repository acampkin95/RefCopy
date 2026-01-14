"""
Audio Analyzer with MiniMax Integration
Transcribes audio and analyzes for safety concerns
"""

import os
import io
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from .core_analyzer import CoreAnalyzer

logger = logging.getLogger(__name__)


@dataclass
class AudioSegment:
    """Audio transcription segment"""
    text: str
    start_time: float
    end_time: float
    confidence: float = 1.0
    speaker: Optional[str] = None


@dataclass
class AudioAnalysisResult:
    """Complete audio analysis result"""
    transcription: str
    segments: List[AudioSegment]
    analysis: Dict[str, Any]
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            'transcription': self.transcription,
            'segments': [
                {
                    'text': seg.text,
                    'start_time': seg.start_time,
                    'end_time': seg.end_time,
                    'confidence': seg.confidence,
                    'speaker': seg.speaker
                }
                for seg in self.segments
            ],
            'analysis': self.analysis,
            'metadata': self.metadata
        }


class AudioAnalyzer:
    """
    Analyzes audio files for safety and behavioral concerns
    Supports multiple transcription backends including MiniMax
    """

    SUPPORTED_FORMATS = ['.wav', '.mp3', '.m4a', '.flac', '.ogg', '.webm']

    def __init__(self, use_minimax: bool = True):
        self.core = CoreAnalyzer()
        self.use_minimax = use_minimax
        self.minimax_config = self._load_minimax_config()

    def analyze_audio_file(self, audio_path: str) -> Dict[str, Any]:
        """
        Analyze audio file for safety concerns

        Args:
            audio_path: Path to audio file

        Returns:
            Analysis results
        """
        try:
            audio_path = Path(audio_path)

            if not audio_path.exists():
                return {'error': f'Audio file not found: {audio_path}'}

            if audio_path.suffix.lower() not in self.SUPPORTED_FORMATS:
                return {'error': f'Unsupported format: {audio_path.suffix}'}

            # Transcribe audio
            transcription_result = self._transcribe_audio(str(audio_path))

            if 'error' in transcription_result:
                return transcription_result

            # Analyze transcribed text
            analysis = self._analyze_transcription(
                transcription_result['text'],
                transcription_result.get('segments', [])
            )

            return {
                'file_info': {
                    'path': str(audio_path),
                    'size': audio_path.stat().st_size,
                    'format': audio_path.suffix
                },
                'transcription': transcription_result,
                'analysis': analysis,
                'highlights': self._extract_highlights(transcription_result)
            }

        except Exception as e:
            logger.error(f'Audio analysis failed: {str(e)}')
            return {'error': f'Analysis failed: {str(e)}'}

    def _transcribe_audio(self, audio_path: str) -> Dict[str, Any]:
        """
        Transcribe audio using available backend

        Args:
            audio_path: Path to audio file

        Returns:
            Transcription result with text and segments
        """
        # Try MiniMax first if enabled
        if self.use_minimax and self.minimax_config:
            try:
                result = self._transcribe_with_minimax(audio_path)
                if result and 'error' not in result:
                    result['backend'] = 'minimax'
                    return result
            except Exception as e:
                logger.warning(f'MiniMax transcription failed: {str(e)}')

        # Fallback to local transcription (if available)
        return self._transcribe_local(audio_path)

    def _transcribe_with_minimax(self, audio_path: str) -> Dict[str, Any]:
        """
        Transcribe using MiniMax TTS/speech API

        Args:
            audio_path: Path to audio file

        Returns:
            Transcription result
        """
        # This would use MiniMax's speech-to-text API
        # For now, returning a placeholder that indicates it's available

        api_url = self.minimax_config.get('api_url', '')
        api_key = self.minimax_config.get('api_key', '')

        if not api_url or not api_key:
            return {'error': 'MiniMax credentials not configured'}

        try:
            # Read audio file
            with open(audio_path, 'rb') as f:
                audio_data = f.read()

            # Prepare request (pseudo-code - actual implementation would use proper API)
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'audio/wav'
            }

            # Note: This is a placeholder. Actual MiniMax API integration would go here
            # For now, we'll simulate a successful transcription

            return {
                'text': '[Audio transcription would appear here - MiniMax API integration needed]',
                'segments': [],
                'language': 'en',
                'confidence': 0.0,
                'duration': 0.0
            }

        except Exception as e:
            return {'error': f'MiniMax API error: {str(e)}'}

    def _transcribe_local(self, audio_path: str) -> Dict[str, Any]:
        """
        Fallback local transcription using simple methods

        Args:
            audio_path: Path to audio file

        Returns:
            Basic transcription result
        """
        # This is a placeholder for local transcription
        # In production, this would integrate with:
        # - OpenAI Whisper
        # - Vosk
        # - SpeechRecognition
        # - Other local STT engines

        return {
            'text': '[Local transcription engine not available - install whisper or similar]',
            'segments': [],
            'language': 'unknown',
            'confidence': 0.0,
            'duration': 0.0,
            'backend': 'local_fallback',
            'note': 'Install whisper or configure MiniMax for transcription'
        }

    def _analyze_transcription(self, transcription: str, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze transcribed text for safety concerns

        Args:
            transcription: Transcribed text
            segments: Audio segments with timestamps

        Returns:
            Analysis results
        """
        if not transcription or transcription.strip() == '':
            return {'error': 'No transcription available'}

        # Core text analysis
        core_result = self.core.analyze_text(transcription)

        # Analyze segments if available
        segment_analysis = []
        if segments:
            for i, seg in enumerate(segments):
                seg_text = seg.get('text', '')
                if seg_text:
                    seg_result = self.core.analyze_text(seg_text)
                    segment_analysis.append({
                        'segment_index': i,
                        'start_time': seg.get('start_time', 0),
                        'end_time': seg.get('end_time', 0),
                        'text': seg_text,
                        'risk_score': seg_result.risk_score,
                        'risk_level': seg_result.risk_level,
                        'indicators': seg_result.indicators
                    })

        # Timeline analysis
        timeline = self._analyze_timeline(segment_analysis)

        # Overall assessment
        assessment = {
            'overall_risk': {
                'level': core_result.risk_level,
                'score': core_result.risk_score,
                'indicators': core_result.indicators
            },
            'transcription_quality': {
                'text_length': len(transcription),
                'word_count': len(transcription.split()),
                'segments_count': len(segments)
            },
            'segment_analysis': segment_analysis,
            'timeline': timeline
        }

        return assessment

    def _analyze_timeline(self, segment_analysis: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze risk timeline across audio segments"""
        if not segment_analysis:
            return {'no_timeline': True}

        # Extract risk scores over time
        risk_scores = [seg['risk_score'] for seg in segment_analysis]
        times = [seg['start_time'] for seg in segment_analysis]

        # Calculate statistics
        avg_risk = sum(risk_scores) / len(risk_scores) if risk_scores else 0
        max_risk = max(risk_scores) if risk_scores else 0

        # Detect escalation
        if len(risk_scores) >= 3:
            first_third = risk_scores[:len(risk_scores)//3]
            last_third = risk_scores[-len(risk_scores)//3:]

            first_avg = sum(first_third) / len(first_third)
            last_avg = sum(last_third) / len(last_third)

            escalating = last_avg > first_avg * 1.3
        else:
            escalating = False

        # Find high-risk moments
        high_risk_moments = [
            {
                'start_time': seg['start_time'],
                'end_time': seg['end_time'],
                'risk_score': seg['risk_score'],
                'text_snippet': seg['text'][:100]
            }
            for seg in segment_analysis
            if seg['risk_score'] >= 0.5
        ]

        return {
            'average_risk': round(avg_risk, 3),
            'maximum_risk': round(max_risk, 3),
            'escalating': escalating,
            'high_risk_moments': high_risk_moments,
            'total_segments': len(segment_analysis)
        }

    def _extract_highlights(self, transcription_result: Dict[str, Any]) -> Dict[str, Any]:
        """Extract key highlights from analysis"""
        segments = transcription_result.get('segments', [])

        # Find concerning segments
        concerning = []
        for seg in segments:
            # Analyze this segment
            seg_text = seg.get('text', '')
            if seg_text:
                result = self.core.analyze_text(seg_text)
                if result.risk_score >= 0.4:
                    concerning.append({
                        'start_time': seg.get('start_time', 0),
                        'text': seg_text[:200],
                        'risk_score': result.risk_score,
                        'indicators': result.indicators
                    })

        # Summary statistics
        total_segments = len(segments)
        high_risk_count = len(concerning)

        return {
            'concerning_moments': concerning,
            'summary': {
                'total_segments': total_segments,
                'high_risk_segments': high_risk_count,
                'percentage_concerning': round((high_risk_count / total_segments) * 100, 2) if total_segments > 0 else 0
            }
        }

    def _load_minimax_config(self) -> Optional[Dict[str, str]]:
        """Load MiniMax configuration from environment"""
        config = {
            'api_url': os.getenv('MINIMAX_API_URL', 'https://api.minimax.io/anthropic'),
            'api_key': os.getenv('MINIMAX_API_KEY', '')
        }

        # Only return config if API key is available
        return config if config['api_key'] else None

    def get_transcription_help(self) -> Dict[str, Any]:
        """Get help information about transcription options"""
        return {
            'available_backends': [],
            'minimax_configured': self.minimax_config is not None,
            'installation_instructions': {
                'whisper': 'pip install openai-whisper',
                'vosk': 'pip install vosk',
                'minimax': 'Set MINIMAX_API_KEY environment variable'
            },
            'supported_formats': self.SUPPORTED_FORMATS
        }
