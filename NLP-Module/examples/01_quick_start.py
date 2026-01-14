#!/usr/bin/env python3
"""
Example 1: Quick Start Guide
Simple introduction to using the NLP Module
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from nlp_module import NLPModule


def example_1_simple_text():
    """Example 1: Analyze a simple text string"""
    print("=" * 60)
    print("Example 1: Simple Text Analysis")
    print("=" * 60)

    # Initialize the module with quick preset
    nlp = NLPModule(preset='quick')

    # Analyze a text
    text = "I'm feeling anxious about the upcoming presentation. My heart is racing."

    result = nlp.process_text(text)

    print(f"\n✓ Analyzed text: '{text[:50]}...'")
    print(f"✓ Input length: {result.input_length} characters")
    print(f"✓ Timestamp: {result.timestamp}")
    print(f"✓ Number of analyses: {len(result.analyses)}")
    print()


def example_2_conversation():
    """Example 2: Analyze a conversation"""
    print("=" * 60)
    print("Example 2: Conversation Analysis")
    print("=" * 60)

    nlp = NLPModule(preset='quick')

    conversation = [
        {
            "timestamp": "2024-01-15 14:30:00",
            "speaker": "alice",
            "text": "How are you doing today?"
        },
        {
            "timestamp": "2024-01-15 14:32:00",
            "speaker": "bob",
            "text": "I'm okay, just a bit stressed about work."
        },
        {
            "timestamp": "2024-01-15 14:33:00",
            "speaker": "alice",
            "text": "Want to talk about it? I'm here for you."
        }
    ]

    result = nlp.process_text(conversation)

    print(f"\n✓ Analyzed {len(conversation)} messages")
    print(f"✓ Participants: alice, bob")
    print(f"✓ Analysis completed at: {result.timestamp}")
    print()


def example_3_different_presets():
    """Example 3: Compare different processing presets"""
    print("=" * 60)
    print("Example 3: Different Processing Presets")
    print("=" * 60)

    text = "Just got some great news! I'm so excited about this opportunity!"

    # Quick preset (5 passes, ~1-2s)
    print("\n1. Quick Preset (5 passes):")
    nlp_quick = NLPModule(preset='quick')
    result_quick = nlp_quick.process_text(text)
    print(f"   ✓ Completed with {len(result_quick.analyses)} analyses")

    # Sentiment-only preset (3 passes, <1s)
    print("\n2. Sentiment-Only Preset (3 passes):")
    nlp_sentiment = NLPModule(preset='sentiment_only')
    result_sentiment = nlp_sentiment.process_text(text)
    print(f"   ✓ Completed with {len(result_sentiment.analyses)} analyses")

    # Clinical preset (11 passes, safety-focused)
    print("\n3. Clinical Preset (11 passes):")
    nlp_clinical = NLPModule(preset='clinical')
    result_clinical = nlp_clinical.process_text(text)
    print(f"   ✓ Completed with {len(result_clinical.analyses)} analyses")

    print()


def example_4_batch_processing():
    """Example 4: Batch process multiple texts"""
    print("=" * 60)
    print("Example 4: Batch Processing")
    print("=" * 60)

    nlp = NLPModule(preset='quick')

    texts = [
        "I'm so happy today!",
        "Feeling a bit down and unmotivated.",
        "The meeting went well, we made good progress.",
        "I'm worried about the upcoming deadline."
    ]

    print(f"\nProcessing {len(texts)} texts...")
    results = nlp.batch_process(texts, parallel=True)

    print(f"✓ Completed batch processing")
    print(f"✓ Results: {len(results)} analyses")
    for i, result in enumerate(results, 1):
        print(f"   {i}. '{texts[i-1][:40]}...' - {len(result.analyses)} analyses")

    print()


def example_5_custom_config():
    """Example 5: Use custom configuration"""
    print("=" * 60)
    print("Example 5: Custom Configuration")
    print("=" * 60)

    from nlp_module import ModuleConfig

    # Create custom config
    config = ModuleConfig(
        enable_sentiment_analysis=True,
        enable_behavioral_analysis=True,
        enable_caching=True,
        include_confidence_scores=True,
        include_explanations=True
    )

    nlp = NLPModule(config=config)

    text = "Thank you so much for your help. I really appreciate it!"
    result = nlp.process_text(text)

    print("\n✓ Using custom configuration")
    print(f"✓ Sentiment analysis: {config.enable_sentiment_analysis}")
    print(f"✓ Behavioral analysis: {config.enable_behavioral_analysis}")
    print(f"✓ Confidence scores: {config.include_confidence_scores}")
    print(f"✓ Analysis completed with {len(result.analyses)} results")
    print()


def main():
    """Run all examples"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 10 + "NLP MODULE - QUICK START EXAMPLES" + " " * 15 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    try:
        example_1_simple_text()
        example_2_conversation()
        example_3_different_presets()
        example_4_batch_processing()
        example_5_custom_config()

        print("=" * 60)
        print("✅ All examples completed successfully!")
        print("=" * 60)
        print()

    except Exception as e:
        print(f"\n❌ Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
