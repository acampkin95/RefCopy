#!/usr/bin/env python3
"""
Example 4: Audio Processing
Demonstrates audio transcription and NLP analysis
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from nlp_module import NLPModule


def example_1_whisper_transcription():
    """Example 1: Use Whisper for audio transcription"""
    print("=" * 60)
    print("Example 1: Whisper Audio Transcription")
    print("=" * 60)

    try:
        nlp = NLPModule(preset='deep')

        # Process audio file with Whisper
        # Note: Requires audio file and Whisper installation
        audio_path = "sample_audio.wav"

        print(f"\n⚠ This example requires:")
        print(f"  1. An audio file at: {audio_path}")
        print(f"  2. Whisper library: pip install openai-whisper")
        print(f"\nExample code:")
        print(f"  result = nlp.process_audio('{audio_path}', backend='whisper')")
        print(f"  print(result.transcript)")
        print(f"  print(result.analyses)")

    except Exception as e:
        print(f"\n⚠ Whisper not available: {e}")

    print()


def example_2_google_cloud_transcription():
    """Example 2: Use Google Cloud Speech-to-Text"""
    print("=" * 60)
    print("Example 2: Google Cloud Speech-to-Text")
    print("=" * 60)

    print("\n⚠ This example requires:")
    print("  1. Google Cloud credentials")
    print("  2. google-cloud-speech library")
    print("  3. Set GOOGLE_APPLICATION_CREDENTIALS environment variable")
    print("\nExample code:")
    print("  nlp = NLPModule(preset='quick')")
    print("  result = nlp.process_audio('audio.wav', backend='google')")
    print()


def example_3_vosk_offline():
    """Example 3: Use Vosk for offline transcription"""
    print("=" * 60)
    print("Example 3: Vosk Offline Transcription")
    print("=" * 60)

    print("\n⚠ This example requires:")
    print("  1. Vosk library: pip install vosk")
    print("  2. Vosk model downloaded")
    print("\nExample code:")
    print("  nlp = NLPModule(preset='quick')")
    print("  result = nlp.process_audio('audio.wav', backend='vosk', model_path='model')")
    print()


def example_4_batch_audio():
    """Example 4: Batch process multiple audio files"""
    print("=" * 60)
    print("Example 4: Batch Audio Processing")
    print("=" * 60)

    print("\nExample code for batch audio processing:")
    print("""
    nlp = NLPModule(preset='quick')

    audio_files = [
        'recording1.wav',
        'recording2.wav',
        'recording3.wav'
    ]

    results = []
    for audio_file in audio_files:
        result = nlp.process_audio(audio_file, backend='whisper')
        results.append(result)
        print(f"Processed: {audio_file}")

    print(f"Completed {len(results)} audio files")
    """)
    print()


def example_5_audio_with_db():
    """Example 5: Audio processing with database logging"""
    print("=" * 60)
    print("Example 5: Audio + Database Integration")
    print("=" * 60)

    print("\nExample code:")
    print("""
    from nlp_module import NLPModule
    from db.connector import DBConnector

    nlp = NLPModule(preset='clinical')
    result = nlp.process_audio('therapy_session.wav', backend='whisper')

    with DBConnector(db_type='postgresql') as db:
        result_id = db.log_analysis_result(result.analyses, {
            'source': 'audio',
            'file': 'therapy_session.wav',
            'duration': result.metadata.get('duration')
        })
        print(f"Logged to database: {result_id}")
    """)
    print()


def main():
    """Run audio processing examples"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 10 + "NLP MODULE - AUDIO PROCESSING" + " " * 17 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    print("📌 Note: Audio processing examples show code templates.")
    print("   Install required dependencies to run actual audio processing.\n")

    example_1_whisper_transcription()
    example_2_google_cloud_transcription()
    example_3_vosk_offline()
    example_4_batch_audio()
    example_5_audio_with_db()

    print("=" * 60)
    print("✅ Audio processing examples completed!")
    print("=" * 60)
    print("\nTo enable audio processing:")
    print("  pip install openai-whisper  # For Whisper")
    print("  pip install vosk            # For offline Vosk")
    print("  pip install google-cloud-speech  # For Google Cloud")
    print()


if __name__ == '__main__':
    main()
