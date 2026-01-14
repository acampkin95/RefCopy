#!/usr/bin/env python3
"""
Example 5: Advanced Usage
Demonstrates advanced features and customization
"""

import sys
from pathlib import Path
import json

sys.path.insert(0, str(Path(__file__).parent.parent))

from nlp_module import NLPModule, ModuleConfig


def example_1_custom_pass_selection():
    """Example 1: Select specific passes to run"""
    print("=" * 60)
    print("Example 1: Custom Pass Selection")
    print("=" * 60)

    # Available pass groups:
    # 1-3: Normalization (sentiment, emotional dynamics)
    # 4-6: Behavioral (grooming, manipulation, deception)
    # 7-8: Communication (intent, risk)
    # 9-10: Timeline
    # 11-15: Person-centric
    # 21-25: Clinical psychology
    # 26-35: Advanced linguistic

    nlp = NLPModule()

    text = "I'm worried about the deadline but feeling confident we'll make it."

    # Run only sentiment and behavioral passes
    config = ModuleConfig(
        enable_sentiment_analysis=True,
        enable_behavioral_analysis=True,
        enable_grooming_detection=False,
        enable_risk_assessment=True
    )

    nlp_custom = NLPModule(config=config)
    result = nlp_custom.process_text(text)

    print(f"\n✓ Custom pass configuration applied")
    print(f"✓ Sentiment: {config.enable_sentiment_analysis}")
    print(f"✓ Behavioral: {config.enable_behavioral_analysis}")
    print(f"✓ Grooming: {config.enable_grooming_detection}")
    print()


def example_2_caching_optimization():
    """Example 2: Leverage caching for performance"""
    print("=" * 60)
    print("Example 2: Caching Optimization")
    print("=" * 60)

    import time

    nlp = NLPModule(preset='deep')

    text = "This is a sample text for caching demonstration. " * 10

    # First run (cold cache)
    start = time.time()
    result1 = nlp.process_text(text)
    cold_time = time.time() - start

    # Second run (warm cache)
    start = time.time()
    result2 = nlp.process_text(text)
    warm_time = time.time() - start

    print(f"\n✓ Cold cache: {cold_time:.3f}s")
    print(f"✓ Warm cache: {warm_time:.3f}s")
    print(f"✓ Speedup: {cold_time/warm_time:.2f}x")
    print()


def example_3_error_recovery():
    """Example 3: Graceful error handling"""
    print("=" * 60)
    print("Example 3: Error Recovery")
    print("=" * 60)

    nlp = NLPModule(preset='quick')

    # Test with various edge cases
    test_cases = [
        ("", "Empty string"),
        ("a", "Single character"),
        ("!" * 1000, "Repetitive punctuation"),
        ("Test 123 !@# $%^", "Mixed content"),
    ]

    for test_input, description in test_cases:
        try:
            result = nlp.process_text(test_input)
            print(f"✓ {description}: Processed successfully")
        except Exception as e:
            print(f"✗ {description}: {e}")

    print()


def example_4_export_to_json():
    """Example 4: Export results to JSON"""
    print("=" * 60)
    print("Example 4: JSON Export")
    print("=" * 60)

    nlp = NLPModule(preset='clinical')

    conversation = [
        {"timestamp": "2024-01-15 10:00:00", "speaker": "user",
         "text": "I'm feeling overwhelmed with everything going on."}
    ]

    result = nlp.process_text(conversation)

    # Export to JSON
    output_file = Path("/tmp/nlp_result.json")
    with open(output_file, 'w') as f:
        json.dump(result.analyses, f, indent=2, default=str)

    print(f"\n✓ Results exported to: {output_file}")
    print(f"✓ File size: {output_file.stat().st_size} bytes")

    # Show structure
    print(f"\n✓ Analysis keys:")
    for key in result.analyses.keys():
        print(f"   - {key}")

    print()


def example_5_multilingual_support():
    """Example 5: Process multilingual text"""
    print("=" * 60)
    print("Example 5: Multilingual Support")
    print("=" * 60)

    nlp = NLPModule(preset='quick')

    texts = {
        'English': "I'm feeling great today!",
        'Spanish': "¡Me siento genial hoy!",
        'French': "Je me sens très bien aujourd'hui!",
        'German': "Ich fühle mich heute großartig!"
    }

    print("\nProcessing multilingual texts:")
    for lang, text in texts.items():
        result = nlp.process_text(text)
        print(f"✓ {lang}: {len(result.analyses)} analyses completed")

    print("\n⚠ Note: Analysis quality may vary by language")
    print()


def example_6_real_time_streaming():
    """Example 6: Simulate real-time processing"""
    print("=" * 60)
    print("Example 6: Real-Time Processing Simulation")
    print("=" * 60)

    nlp = NLPModule(preset='sentiment_only')  # Fast preset for real-time

    # Simulate incoming messages
    messages = [
        "User joined the chat",
        "Hello everyone!",
        "How's everyone doing?",
        "I'm excited about this project",
        "Let's get started!"
    ]

    print("\nProcessing messages in real-time:")
    for i, msg in enumerate(messages, 1):
        result = nlp.process_text(msg)
        print(f"[{i}] {msg[:40]:40} → {len(result.analyses)} analyses")

    print()


def example_7_custom_metadata():
    """Example 7: Add custom metadata to results"""
    print("=" * 60)
    print("Example 7: Custom Metadata")
    print("=" * 60)

    from db.connector import DBConnector

    nlp = NLPModule(preset='behavioral')

    text = "Thanks for all your help with this project!"
    result = nlp.process_text(text)

    # Add custom metadata when logging
    with DBConnector(db_type='sqlite', db_path=':memory:') as db:
        result_id = db.log_analysis_result(result.analyses, metadata={
            'user_id': 'user_12345',
            'session_id': 'session_abc',
            'platform': 'web',
            'version': '1.0.0',
            'environment': 'production'
        })

        print(f"\n✓ Result logged with custom metadata")
        print(f"✓ Result ID: {result_id}")

    print()


def example_8_performance_profiling():
    """Example 8: Profile performance"""
    print("=" * 60)
    print("Example 8: Performance Profiling")
    print("=" * 60)

    import time

    presets = ['sentiment_only', 'quick', 'behavioral', 'clinical', 'deep']
    text = "This is a sample text for performance testing. " * 5

    print("\nPerformance comparison:")
    print(f"{'Preset':<20} {'Time (s)':<12} {'Passes':<10}")
    print("─" * 45)

    for preset in presets:
        nlp = NLPModule(preset=preset)

        start = time.time()
        result = nlp.process_text(text)
        elapsed = time.time() - start

        passes = {
            'sentiment_only': 3,
            'quick': 5,
            'behavioral': 13,
            'clinical': 11,
            'deep': 36
        }

        print(f"{preset:<20} {elapsed:<12.3f} {passes.get(preset, '?'):<10}")

    print()


def main():
    """Run all advanced examples"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 12 + "NLP MODULE - ADVANCED USAGE" + " " * 17 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    try:
        example_1_custom_pass_selection()
        example_2_caching_optimization()
        example_3_error_recovery()
        example_4_export_to_json()
        example_5_multilingual_support()
        example_6_real_time_streaming()
        example_7_custom_metadata()
        example_8_performance_profiling()

        print("=" * 60)
        print("✅ All advanced usage examples completed!")
        print("=" * 60)
        print()

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
