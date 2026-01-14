"""
Unit tests for Database Connector
Tests PostgreSQL and SQLite connections
"""

import json
import pytest
from pathlib import Path
from unittest.mock import Mock, patch

# Test imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.connector import DBConnector, SQLiteBackend
from db.postgresql_adapter import DatabaseConfig


class TestSQLiteBackend:
    """Test SQLite backend functionality"""

    def test_init_memory_database(self):
        """Test SQLite in-memory database initialization"""
        backend = SQLiteBackend(db_path=':memory:')
        assert backend.is_connected()
        assert backend.db_path == ':memory:'
        backend.close()

    def test_init_file_database(self, tmp_path):
        """Test SQLite file database initialization"""
        db_file = tmp_path / "test.db"
        backend = SQLiteBackend(db_path=db_file)
        assert backend.is_connected()
        backend.close()
        assert db_file.exists()

    def test_log_analysis_result(self):
        """Test logging analysis result"""
        backend = SQLiteBackend()
        result = {
            'risk_level': 'high',
            'patterns': ['pattern1', 'pattern2'],
            'score': 0.85
        }
        metadata = {'source': 'test', 'version': '1.0'}

        result_id = backend.log_analysis_result(result, metadata)
        assert result_id
        assert len(result_id) == 36  # UUID length

        backend.close()

    def test_log_feedback(self):
        """Test logging user feedback"""
        backend = SQLiteBackend()
        feedback = {
            'result_id': 'test-result-id',
            'feedback_type': 'helpful',
            'comment': 'Great analysis',
            'user_id': 'user-123'
        }

        feedback_id = backend.log_feedback(feedback)
        assert feedback_id
        assert len(feedback_id) == 36

        backend.close()

    def test_log_speaker_profile(self):
        """Test logging speaker profile"""
        backend = SQLiteBackend()
        profile = {
            'speaker_id': 'speaker-123',
            'personality_traits': {'introvert': 0.7},
            'psychological_indicators': {'anxiety': 0.4},
            'risk_factors': ['isolation', 'depression']
        }

        profile_id = backend.log_profile(profile)
        assert profile_id
        assert len(profile_id) == 36

        backend.close()

    def test_log_sentiment(self):
        """Test logging sentiment analysis"""
        backend = SQLiteBackend()
        sentiment = {
            'message_id': 'msg-123',
            'sentiment_score': 0.75,
            'emotions': {'joy': 0.8, 'trust': 0.6},
            'confidence': 0.85
        }

        sentiment_id = backend.log_sentiment(sentiment)
        assert sentiment_id
        assert len(sentiment_id) == 36

        backend.close()

    def test_log_patterns(self):
        """Test logging detected patterns"""
        backend = SQLiteBackend()
        patterns = [
            {
                'pattern_type': 'grooming',
                'matched_text': 'I love you so much',
                'severity': 0.8,
                'confidence': 0.9,
                'context': {'speaker': 'John', 'timestamp': '2023-01-01'}
            },
            {
                'pattern_type': 'manipulation',
                'matched_text': 'You should listen to me',
                'severity': 0.6,
                'confidence': 0.7,
                'context': {}
            }
        ]

        pattern_ids = backend.log_patterns(patterns)
        assert len(pattern_ids) == 2
        assert all(len(pid) == 36 for pid in pattern_ids)

        backend.close()


class TestDBConnector:
    """Test DBConnector with various backends"""

    def test_init_sqlite_memory(self):
        """Test SQLite memory connector initialization"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            assert conn.is_connected()
            assert conn.db_type == 'sqlite'

    def test_init_sqlite_file(self, tmp_path):
        """Test SQLite file connector initialization"""
        db_file = tmp_path / "test.db"
        with DBConnector(db_type='sqlite', db_path=db_file) as conn:
            assert conn.is_connected()
            db_file.exists()

    def test_log_analysis_result(self):
        """Test logging analysis result through connector"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            result = {
                'risk_level': 'high',
                'patterns': ['pattern1'],
                'confidence': 0.85
            }
            result_id = conn.log_analysis_result(result)
            assert result_id
            assert len(result_id) == 36

    def test_log_feedback(self):
        """Test logging feedback through connector"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            feedback = {
                'result_id': 'test-result',
                'feedback_type': 'incorrect',
                'comment': 'This was wrong',
                'user_id': 'user-456'
            }
            feedback_id = conn.log_feedback(feedback)
            assert feedback_id
            assert len(feedback_id) == 36

    def test_log_profile(self):
        """Test logging profile through connector"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            profile = {
                'speaker_name': 'Alice',
                'attachment_style': 'anxious',
                'risk_score': 0.65
            }
            profile_id = conn.log_profile(profile)
            assert profile_id
            assert len(profile_id) == 36

    def test_log_sentiment(self):
        """Test logging sentiment through connector"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            sentiment = {
                'text': 'I am very happy',
                'sentiment_score': 0.9,
                'emotions': {'joy': 0.95},
                'confidence': 0.88
            }
            sentiment_id = conn.log_sentiment(sentiment)
            assert sentiment_id
            assert len(sentiment_id) == 36

    def test_log_patterns(self):
        """Test logging patterns through connector"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            patterns = [
                {
                    'pattern_type': 'boundary_violation',
                    'matched_text': 'Stay away from others',
                    'severity': 0.75,
                    'confidence': 0.8,
                    'context': {}
                }
            ]
            pattern_ids = conn.log_patterns(patterns)
            assert len(pattern_ids) == 1
            assert len(pattern_ids[0]) == 36

    def test_context_manager(self):
        """Test connector as context manager"""
        conn = DBConnector(db_type='sqlite', db_path=':memory:')
        assert conn.is_connected()

        with conn:
            assert conn.is_connected()

        assert not conn.is_connected()

    def test_unsupported_db_type(self):
        """Test error handling for unsupported database type"""
        with pytest.raises(ValueError, match="Unsupported database type"):
            DBConnector(db_type='mongodb')

    def test_repr(self):
        """Test string representation"""
        with DBConnector(db_type='sqlite', db_path=':memory:') as conn:
            repr_str = repr(conn)
            assert 'DBConnector' in repr_str
            assert 'sqlite' in repr_str
            assert 'connected' in repr_str


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
