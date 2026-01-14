#!/usr/bin/env python3
"""
Example 2: Database Integration
Demonstrates logging NLP results to PostgreSQL or SQLite
"""

import sys
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).parent.parent))

from nlp_module import NLPModule
from db.connector import DBConnector


def example_1_sqlite_memory():
    """Example 1: Use SQLite in-memory database"""
    print("=" * 60)
    print("Example 1: SQLite In-Memory Database")
    print("=" * 60)

    # Initialize NLP module
    nlp = NLPModule(preset='quick')

    # Analyze some text
    text = "I'm feeling really anxious about this upcoming project."
    result = nlp.process_text(text)

    # Log to in-memory database
    with DBConnector(db_type='sqlite', db_path=':memory:') as db:
        result_id = db.log_analysis_result(
            result.analyses,
            metadata={'source': 'example', 'version': '1.0'}
        )

        print(f"\n✓ Analysis logged to database")
        print(f"✓ Result ID: {result_id}")

        # Log individual components
        if 'detected_patterns' in result.analyses:
            pattern_ids = db.log_patterns(result.analyses['detected_patterns'])
            print(f"✓ Logged {len(pattern_ids)} patterns")

    print()


def example_2_sqlite_file():
    """Example 2: Use SQLite file database"""
    print("=" * 60)
    print("Example 2: SQLite File Database")
    print("=" * 60)

    nlp = NLPModule(preset='clinical')

    conversation = [
        {"timestamp": "2024-01-15 14:30:00", "speaker": "user1",
         "text": "I've been feeling really down lately."},
        {"timestamp": "2024-01-15 14:32:00", "speaker": "user2",
         "text": "I'm here for you. Want to talk about it?"},
        {"timestamp": "2024-01-15 14:35:00", "speaker": "user1",
         "text": "Yeah, work has been really stressful."}
    ]

    result = nlp.process_text(conversation)

    # Create temporary database file
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name

    try:
        with DBConnector(db_type='sqlite', db_path=db_path) as db:
            result_id = db.log_analysis_result(result.analyses)
            print(f"\n✓ Database created at: {db_path}")
            print(f"✓ Result ID: {result_id}")

            # Log sentiment
            if 'sentiment_analysis' in result.analyses:
                sentiment_id = db.log_sentiment(result.analyses['sentiment_analysis'])
                print(f"✓ Sentiment ID: {sentiment_id}")

    finally:
        # Cleanup
        Path(db_path).unlink()
        print(f"✓ Cleaned up temporary database")

    print()


def example_3_postgresql():
    """Example 3: Use PostgreSQL database (if available)"""
    print("=" * 60)
    print("Example 3: PostgreSQL Database")
    print("=" * 60)

    # Note: This requires PostgreSQL to be running and configured
    # Set environment variables: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

    try:
        nlp = NLPModule(preset='deep')

        text = "The team meeting went well. We discussed the roadmap and everyone is aligned."
        result = nlp.process_text(text)

        # Try to connect to PostgreSQL
        with DBConnector(db_type='postgresql') as db:
            result_id = db.log_analysis_result(result.analyses)

            print(f"\n✓ Connected to PostgreSQL")
            print(f"✓ Result ID: {result_id}")

            # Log profile
            if 'speaker_profiles' in result.analyses:
                profile = result.analyses['speaker_profiles'][0] if result.analyses['speaker_profiles'] else None
                if profile:
                    profile_id = db.log_profile(profile)
                    print(f"✓ Profile ID: {profile_id}")

    except Exception as e:
        print(f"\n⚠ PostgreSQL not available: {e}")
        print("  Set DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD environment variables")

    print()


def example_4_batch_logging():
    """Example 4: Batch process and log multiple analyses"""
    print("=" * 60)
    print("Example 4: Batch Processing with Database Logging")
    print("=" * 60)

    nlp = NLPModule(preset='quick')

    texts = [
        "Great presentation today! Everyone was impressed.",
        "I'm not sure about the new project direction.",
        "Thanks for the feedback, I'll incorporate your suggestions.",
        "Feeling overwhelmed with all these deadlines."
    ]

    # Batch process
    results = nlp.batch_process(texts, parallel=True)

    # Log all results
    with DBConnector(db_type='sqlite', db_path=':memory:') as db:
        result_ids = []
        for i, result in enumerate(results):
            result_id = db.log_analysis_result(
                result.analyses,
                metadata={'batch_id': 'example_batch', 'index': i}
            )
            result_ids.append(result_id)

        print(f"\n✓ Processed {len(texts)} texts")
        print(f"✓ Logged {len(result_ids)} results to database")
        print(f"✓ Result IDs:")
        for i, rid in enumerate(result_ids, 1):
            print(f"   {i}. {rid}")

    print()


def example_5_feedback_logging():
    """Example 5: Log user feedback on analysis results"""
    print("=" * 60)
    print("Example 5: Logging User Feedback")
    print("=" * 60)

    nlp = NLPModule(preset='behavioral')

    text = "You're the only one who really understands me."
    result = nlp.process_text(text)

    with DBConnector(db_type='sqlite', db_path=':memory:') as db:
        # Log the analysis
        result_id = db.log_analysis_result(result.analyses)
        print(f"\n✓ Analysis result ID: {result_id}")

        # Simulate user feedback
        feedback = {
            'result_id': result_id,
            'accuracy': 'high',
            'helpful': True,
            'comments': 'Pattern detection was accurate',
            'timestamp': '2024-01-15 15:00:00'
        }

        feedback_id = db.log_feedback(feedback)
        print(f"✓ Feedback logged: {feedback_id}")
        print(f"✓ Feedback accuracy: {feedback['accuracy']}")

    print()


def main():
    """Run all database integration examples"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 8 + "NLP MODULE - DATABASE INTEGRATION" + " " * 15 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    try:
        example_1_sqlite_memory()
        example_2_sqlite_file()
        example_3_postgresql()
        example_4_batch_logging()
        example_5_feedback_logging()

        print("=" * 60)
        print("✅ All database integration examples completed!")
        print("=" * 60)
        print("\nNote: PostgreSQL example requires database configuration")
        print()

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
