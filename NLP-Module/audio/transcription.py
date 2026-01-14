"""
Audio Transcription Module
Supports multiple backends: Whisper (local), Vosk (local), Google, Azure, AWS
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field
from datetime import datetime
import json

logger = logging.getLogger(__name__)


@dataclass
class TranscriptionSegment:
    """A segment of transcribed audio"""
    text: str
    start_time: float
    end_time: float
    confidence: float = 1.0
    speaker: Optional[str] = None
    words: Optional[List[Dict[str, Any]]] = None


@dataclass
class TranscriptionResult:
    """Result of audio transcription"""
    text: str
    segments: List[TranscriptionSegment] = field(default_factory=list)
    language: Optional[str] = None
    confidence: float = 1.0
    duration: float = 0.0
    backend: str = "unknown"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'text': self.text,
            'segments': [
                {
                    'text': seg.text,
                    'start_time': seg.start_time,
                    'end_time': seg.end_time,
                    'confidence': seg.confidence,
                    'speaker': seg.speaker,
                    'words': seg.words
                }
                for seg in self.segments
            ],
            'language': self.language,
            'confidence': self.confidence,
            'duration': self.duration,
            'backend': self.backend,
            'metadata': self.metadata
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), indent=indent)


class AudioTranscriber:
    """Base class for audio transcribers"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize transcriber

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}

    def transcribe(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio file

        Args:
            audio_path: Path to audio file
            language: Language code (e.g., 'en', 'es'), auto-detect if None

        Returns:
            TranscriptionResult object

        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        raise NotImplementedError("Subclasses must implement transcribe()")

    def supports_speaker_diarization(self) -> bool:
        """Check if backend supports speaker diarization"""
        return False

    def supports_word_timestamps(self) -> bool:
        """Check if backend supports word-level timestamps"""
        return False


class WhisperTranscriber(AudioTranscriber):
    """OpenAI Whisper transcriber (local inference)"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Whisper transcriber

        Args:
            config: Configuration with whisper_model, whisper_device, etc.
        """
        super().__init__(config)
        self.model = None
        self.model_name = self.config.get('whisper_model', 'base')
        self.device = self.config.get('whisper_device', 'cpu')

    def _load_model(self):
        """Lazy load Whisper model"""
        if self.model is not None:
            return

        try:
            import whisper
            logger.info(f"Loading Whisper model: {self.model_name} on {self.device}")
            self.model = whisper.load_model(self.model_name, device=self.device)
            logger.info("Whisper model loaded successfully")
        except ImportError:
            raise ImportError(
                "Whisper not installed. Install with: pip install openai-whisper"
            )
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise

    def transcribe(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio using Whisper

        Args:
            audio_path: Path to audio file
            language: Language code (e.g., 'en', 'es')

        Returns:
            TranscriptionResult object
        """
        self._load_model()

        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        logger.info(f"Transcribing {audio_path.name} with Whisper...")

        try:
            # Transcribe with Whisper
            result = self.model.transcribe(
                str(audio_path),
                language=language,
                word_timestamps=self.config.get('word_timestamps', True)
            )

            # Extract segments
            segments = []
            if 'segments' in result:
                for seg in result['segments']:
                    segment = TranscriptionSegment(
                        text=seg['text'].strip(),
                        start_time=seg['start'],
                        end_time=seg['end'],
                        confidence=seg.get('confidence', 1.0),
                        words=seg.get('words')
                    )
                    segments.append(segment)

            # Build result
            transcription = TranscriptionResult(
                text=result['text'].strip(),
                segments=segments,
                language=result.get('language'),
                confidence=self._calculate_average_confidence(segments),
                duration=segments[-1].end_time if segments else 0.0,
                backend='whisper',
                metadata={
                    'model': self.model_name,
                    'device': self.device
                }
            )

            logger.info(
                f"Transcription complete: {len(transcription.text)} chars, "
                f"{len(segments)} segments, {transcription.duration:.1f}s"
            )

            return transcription

        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            raise

    def supports_word_timestamps(self) -> bool:
        """Whisper supports word-level timestamps"""
        return True

    def _calculate_average_confidence(
        self,
        segments: List[TranscriptionSegment]
    ) -> float:
        """Calculate average confidence across segments"""
        if not segments:
            return 1.0

        confidences = [seg.confidence for seg in segments if seg.confidence]
        return sum(confidences) / len(confidences) if confidences else 1.0


class VoskTranscriber(AudioTranscriber):
    """Vosk transcriber (local, offline)"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Vosk transcriber

        Args:
            config: Configuration with vosk_model_path, etc.
        """
        super().__init__(config)
        self.model = None
        self.recognizer = None
        self.model_path = self.config.get('vosk_model_path')

    def _load_model(self):
        """Lazy load Vosk model"""
        if self.model is not None:
            return

        try:
            from vosk import Model, KaldiRecognizer, SetLogLevel
            SetLogLevel(-1)  # Suppress Vosk logs

            if not self.model_path:
                raise ValueError("vosk_model_path must be specified in config")

            model_path = Path(self.model_path)
            if not model_path.exists():
                raise FileNotFoundError(f"Vosk model not found: {model_path}")

            logger.info(f"Loading Vosk model from {model_path}")
            self.model = Model(str(model_path))
            logger.info("Vosk model loaded successfully")

        except ImportError:
            raise ImportError(
                "Vosk not installed. Install with: pip install vosk"
            )
        except Exception as e:
            logger.error(f"Failed to load Vosk model: {e}")
            raise

    def transcribe(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio using Vosk

        Args:
            audio_path: Path to audio file
            language: Language code (ignored, model determines language)

        Returns:
            TranscriptionResult object
        """
        self._load_model()

        from vosk import KaldiRecognizer
        import wave

        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        logger.info(f"Transcribing {audio_path.name} with Vosk...")

        try:
            # Open WAV file
            wf = wave.open(str(audio_path), "rb")

            # Check format
            if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
                logger.warning(
                    f"Audio format should be mono PCM. "
                    f"Got {wf.getnchannels()} channels, {wf.getsampwidth()} bytes per sample"
                )

            # Create recognizer
            sample_rate = wf.getframerate()
            recognizer = KaldiRecognizer(self.model, sample_rate)
            recognizer.SetWords(True)  # Enable word-level timestamps

            # Process audio
            results = []
            while True:
                data = wf.readframes(4000)
                if len(data) == 0:
                    break
                if recognizer.AcceptWaveform(data):
                    result = json.loads(recognizer.Result())
                    results.append(result)

            # Final result
            final_result = json.loads(recognizer.FinalResult())
            results.append(final_result)

            wf.close()

            # Build transcription
            full_text = []
            segments = []
            for result in results:
                if 'text' in result and result['text']:
                    full_text.append(result['text'])

                    # Create segment
                    if 'result' in result:  # Has word-level data
                        words = result['result']
                        if words:
                            segment = TranscriptionSegment(
                                text=result['text'],
                                start_time=words[0]['start'],
                                end_time=words[-1]['end'],
                                confidence=sum(w.get('conf', 1.0) for w in words) / len(words),
                                words=words
                            )
                            segments.append(segment)

            transcription = TranscriptionResult(
                text=' '.join(full_text),
                segments=segments,
                language=language,
                confidence=self._calculate_average_confidence(segments),
                duration=segments[-1].end_time if segments else 0.0,
                backend='vosk',
                metadata={
                    'model_path': str(self.model_path),
                    'sample_rate': sample_rate
                }
            )

            logger.info(
                f"Transcription complete: {len(transcription.text)} chars, "
                f"{len(segments)} segments"
            )

            return transcription

        except Exception as e:
            logger.error(f"Vosk transcription failed: {e}")
            raise

    def supports_word_timestamps(self) -> bool:
        """Vosk supports word-level timestamps"""
        return True

    def _calculate_average_confidence(
        self,
        segments: List[TranscriptionSegment]
    ) -> float:
        """Calculate average confidence across segments"""
        if not segments:
            return 1.0

        confidences = [seg.confidence for seg in segments if seg.confidence]
        return sum(confidences) / len(confidences) if confidences else 1.0


class GoogleTranscriber(AudioTranscriber):
    """Google Cloud Speech-to-Text transcriber"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize Google transcriber

        Args:
            config: Configuration with google_api_key or credentials
        """
        super().__init__(config)
        self.client = None

    def _init_client(self):
        """Initialize Google Speech client"""
        if self.client is not None:
            return

        try:
            from google.cloud import speech

            # Initialize client (uses GOOGLE_APPLICATION_CREDENTIALS env var)
            self.client = speech.SpeechClient()
            logger.info("Google Speech client initialized")

        except ImportError:
            raise ImportError(
                "Google Cloud Speech not installed. "
                "Install with: pip install google-cloud-speech"
            )
        except Exception as e:
            logger.error(f"Failed to initialize Google Speech client: {e}")
            raise

    def transcribe(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None
    ) -> TranscriptionResult:
        """
        Transcribe audio using Google Cloud Speech-to-Text

        Args:
            audio_path: Path to audio file
            language: Language code (e.g., 'en-US')

        Returns:
            TranscriptionResult object
        """
        self._init_client()

        from google.cloud import speech

        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        logger.info(f"Transcribing {audio_path.name} with Google Cloud Speech...")

        try:
            # Load audio file
            with open(audio_path, 'rb') as audio_file:
                content = audio_file.read()

            audio = speech.RecognitionAudio(content=content)

            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=self.config.get('sample_rate', 16000),
                language_code=language or 'en-US',
                enable_word_time_offsets=True,
                enable_automatic_punctuation=self.config.get('auto_punctuation', True)
            )

            # Perform transcription
            response = self.client.recognize(config=config, audio=audio)

            # Process results
            full_text = []
            segments = []

            for result in response.results:
                alternative = result.alternatives[0]
                full_text.append(alternative.transcript)

                # Create segment with word timestamps
                if alternative.words:
                    words_data = [
                        {
                            'word': word.word,
                            'start': word.start_time.total_seconds(),
                            'end': word.end_time.total_seconds(),
                            'confidence': word.confidence if hasattr(word, 'confidence') else 1.0
                        }
                        for word in alternative.words
                    ]

                    segment = TranscriptionSegment(
                        text=alternative.transcript,
                        start_time=words_data[0]['start'],
                        end_time=words_data[-1]['end'],
                        confidence=alternative.confidence,
                        words=words_data
                    )
                    segments.append(segment)

            transcription = TranscriptionResult(
                text=' '.join(full_text),
                segments=segments,
                language=language or 'en-US',
                confidence=sum(r.alternatives[0].confidence for r in response.results) / len(response.results) if response.results else 1.0,
                duration=segments[-1].end_time if segments else 0.0,
                backend='google',
                metadata={}
            )

            logger.info(
                f"Transcription complete: {len(transcription.text)} chars, "
                f"{len(segments)} segments"
            )

            return transcription

        except Exception as e:
            logger.error(f"Google transcription failed: {e}")
            raise

    def supports_word_timestamps(self) -> bool:
        """Google Speech supports word-level timestamps"""
        return True


def get_transcriber(backend: str, config: Optional[Dict[str, Any]] = None) -> AudioTranscriber:
    """
    Factory function to get appropriate transcriber

    Args:
        backend: Backend name ('whisper', 'vosk', 'google', 'azure', 'aws')
        config: Configuration dictionary

    Returns:
        AudioTranscriber instance

    Raises:
        ValueError: If backend is not supported
    """
    backend = backend.lower()

    if backend == 'whisper':
        return WhisperTranscriber(config)
    elif backend == 'vosk':
        return VoskTranscriber(config)
    elif backend == 'google':
        return GoogleTranscriber(config)
    elif backend in ['azure', 'aws']:
        raise NotImplementedError(f"{backend.upper()} backend not yet implemented")
    else:
        raise ValueError(
            f"Unknown backend: {backend}. "
            f"Supported backends: whisper, vosk, google"
        )
