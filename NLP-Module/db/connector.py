"""
Flexible Database Connector for NLP Module
Supports PostgreSQL, SQLite, and custom backends with unified interface
"""

import json
import logging
import sqlite3
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)


class BaseDBBackend(ABC):
    """Abstract base class for database backends"""

    @abstractmethod
    def log_analysis_result(self, result: Dict[str, Any], metadata: Optional[Dict[str, Any]] = None) -> str:
        """Log complete NLP analysis result"""
        pass

    @abstractmethod
    def log_feedback(self, feedback_data: Dict[str, Any]) -> str:
        """Log user feedback on analysis results"""
        pass

    @abstractmethod
    def log_profile(self, speaker_profile: Dict[str, Any]) -> str:
        """Log speaker psychological profile"""
        pass

    @abstractmethod
    def log_sentiment(self, sentiment_data: Dict[str, Any]) -> str:
        """Log sentiment analysis results"""
        pass

    @abstractmethod
    def log_patterns(self, patterns: List[Dict[str, Any]]) -> List[str]:
        """Log detected behavioral patterns"""
        pass

    @abstractmethod
    def close(self) -> None:
        """Close database connection"""
        pass

    @abstractmethod
    def is_connected(self) -> bool:
        """Check if database is connected"""
        pass


class SQLiteBackend(BaseDBBackend):
    """SQLite database backend for standalone or test usage"""

    def __init__(self, db_path: Union[str, Path] = ':memory:') -> None:
        """Initialize SQLite backend

        Args:
            db_path: Path to SQLite database file or ':memory:' for in-memory database
        """
        self.db_path = Path(db_path) if db_path != ':memory:' else ':memory:'
        self._connected = False

        try:
            self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self._init_schema()
            self._connected = True
            logger.info(f"SQLite backend initialized at {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"Failed to initialize SQLite backend: {e}")
            raise

    def _init_schema(self) -> None:
        """Initialize SQLite schema"""
        cursor = self.conn.cursor()

        # Create tables
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS nlp_analysis_results (
                id TEXT PRIMARY KEY,
                result_data TEXT NOT NULL,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS nlp_feedback (
                id TEXT PRIMARY KEY,
                result_id TEXT,
                feedback_type TEXT,
                comment TEXT,
                user_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS speaker_profiles (
                id TEXT PRIMARY KEY,
                speaker_identifier TEXT UNIQUE,
                profile_data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sentiment_analysis (
                id TEXT PRIMARY KEY,
                message_reference TEXT,
                sentiment_score REAL,
                emotion_data TEXT,
                confidence REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS detected_patterns (
                id TEXT PRIMARY KEY,
                pattern_type TEXT,
                matched_text TEXT,
                severity REAL,
                confidence REAL,
                context_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self.conn.commit()
        logger.debug("SQLite schema initialized")

    def log_analysis_result(
        self,
        result: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Log complete NLP analysis result"""
        result_id = str(uuid.uuid4())
        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO nlp_analysis_results (id, result_data, metadata, created_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            result_id,
            json.dumps(result),
            json.dumps(metadata or {})
        ))

        self.conn.commit()
        logger.debug(f"Logged analysis result: {result_id}")
        return result_id

    def log_feedback(self, feedback_data: Dict[str, Any]) -> str:
        """Log user feedback on analysis results"""
        feedback_id = str(uuid.uuid4())
        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO nlp_feedback (id, result_id, feedback_type, comment, user_id, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            feedback_id,
            feedback_data.get('result_id'),
            feedback_data.get('feedback_type'),
            feedback_data.get('comment'),
            feedback_data.get('user_id')
        ))

        self.conn.commit()
        logger.debug(f"Logged feedback: {feedback_id}")
        return feedback_id

    def log_profile(self, speaker_profile: Dict[str, Any]) -> str:
        """Log speaker psychological profile"""
        profile_id = str(uuid.uuid4())
        cursor = self.conn.cursor()
        speaker_id = speaker_profile.get('speaker_id') or speaker_profile.get('speaker_name')

        cursor.execute("""
            INSERT OR REPLACE INTO speaker_profiles (id, speaker_identifier, profile_data, created_at, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """, (
            profile_id,
            speaker_id,
            json.dumps(speaker_profile)
        ))

        self.conn.commit()
        logger.debug(f"Logged speaker profile: {profile_id}")
        return profile_id

    def log_sentiment(self, sentiment_data: Dict[str, Any]) -> str:
        """Log sentiment analysis results"""
        sentiment_id = str(uuid.uuid4())
        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO sentiment_analysis (id, message_reference, sentiment_score, emotion_data, confidence, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            sentiment_id,
            sentiment_data.get('message_id') or sentiment_data.get('text', ''),
            sentiment_data.get('sentiment_score', 0.0),
            json.dumps(sentiment_data.get('emotions', {})),
            sentiment_data.get('confidence', 0.0)
        ))

        self.conn.commit()
        logger.debug(f"Logged sentiment analysis: {sentiment_id}")
        return sentiment_id

    def log_patterns(self, patterns: List[Dict[str, Any]]) -> List[str]:
        """Log detected behavioral patterns"""
        pattern_ids = []
        cursor = self.conn.cursor()

        for pattern in patterns:
            pattern_id = str(uuid.uuid4())
            pattern_ids.append(pattern_id)

            cursor.execute("""
                INSERT INTO detected_patterns (id, pattern_type, matched_text, severity, confidence, context_data, created_at)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (
                pattern_id,
                pattern.get('pattern_type'),
                pattern.get('matched_text'),
                pattern.get('severity', 0.0),
                pattern.get('confidence', 0.0),
                json.dumps(pattern.get('context', {}))
            ))

        self.conn.commit()
        logger.debug(f"Logged {len(pattern_ids)} patterns")
        return pattern_ids

    def close(self) -> None:
        """Close database connection"""
        if self.conn:
            self.conn.close()
            self._connected = False
            logger.info("SQLite connection closed")

    def is_connected(self) -> bool:
        """Check if database is connected"""
        return self._connected


class DBConnector:
    """
    Flexible database connector supporting multiple backends.

    Provides a unified interface for logging NLP analysis results,
    supporting PostgreSQL, SQLite, or custom backends.

    Example:
        # PostgreSQL
        connector = DBConnector(db_type='postgresql', host='localhost', database='nlp_db')

        # SQLite
        connector = DBConnector(db_type='sqlite', db_path='./analysis.db')

        # In-memory SQLite for testing
        connector = DBConnector(db_type='sqlite', db_path=':memory:')
    """

    def __init__(
        self,
        db_type: str = 'sqlite',
        db_config: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> None:
        """Initialize database connector with flexible backend support

        Args:
            db_type: Database type ('postgresql', 'sqlite', or custom class name)
            db_config: Dictionary with connection parameters or connection string
            **kwargs: Additional parameters passed to backend

        Raises:
            ValueError: If db_type is unsupported or config is invalid
        """
        self.db_type = db_type.lower()
        self.backend: Optional[BaseDBBackend] = None

        try:
            if self.db_type == 'sqlite':
                self._init_sqlite(db_config or kwargs)
            elif self.db_type == 'postgresql':
                self._init_postgresql(db_config or kwargs)
            else:
                raise ValueError(f"Unsupported database type: {self.db_type}")

            logger.info(f"Database connector initialized with {self.db_type} backend")
        except Exception as e:
            logger.error(f"Failed to initialize database connector: {e}")
            raise

    def _init_sqlite(self, config: Dict[str, Any]) -> None:
        """Initialize SQLite backend"""
        db_path = config.get('db_path', config.get('path', ':memory:'))
        self.backend = SQLiteBackend(db_path=db_path)

    def _init_postgresql(self, config: Dict[str, Any]) -> None:
        """Initialize PostgreSQL backend"""
        try:
            from .postgresql_adapter import PostgreSQLAdapter, DatabaseConfig

            if isinstance(config, str):
                # Connection string
                pg_config = DatabaseConfig.from_connection_string(config)
            elif isinstance(config, dict):
                pg_config = DatabaseConfig(
                    host=config.get('host', 'localhost'),
                    port=config.get('port', 5432),
                    database=config.get('database', 'nlp_analysis'),
                    user=config.get('user', ''),
                    password=config.get('password', ''),
                    schema=config.get('schema', 'nlp_module')
                )
            else:
                pg_config = config

            self.backend = PostgreSQLAdapter(config=pg_config)
        except ImportError:
            raise ImportError(
                "PostgreSQL support requires psycopg2. Install with: pip install psycopg2-binary"
            )
        except Exception as e:
            raise RuntimeError(f"Failed to initialize PostgreSQL backend: {e}")

    # ==========================================
    # Core Logging Methods
    # ==========================================

    def log_analysis_result(
        self,
        result: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Log complete NLP analysis result

        Args:
            result: Analysis result dictionary
            metadata: Optional metadata (source, timestamp, etc.)

        Returns:
            str: Result ID
        """
        if not self.backend:
            raise RuntimeError("Database backend not initialized")
        return self.backend.log_analysis_result(result, metadata)

    def log_feedback(self, feedback_data: Dict[str, Any]) -> str:
        """Log user feedback on analysis results

        Args:
            feedback_data: Feedback dictionary with keys:
                - result_id: Reference to analysis result
                - feedback_type: 'helpful', 'incorrect', 'needs_clarification'
                - comment: Optional feedback comment
                - user_id: Optional user identifier

        Returns:
            str: Feedback ID
        """
        if not self.backend:
            raise RuntimeError("Database backend not initialized")
        return self.backend.log_feedback(feedback_data)

    def log_profile(self, speaker_profile: Dict[str, Any]) -> str:
        """Log speaker psychological profile

        Args:
            speaker_profile: Profile data with keys:
                - speaker_id or speaker_name: Speaker identifier
                - personality_traits: Dict of traits
                - psychological_indicators: Dict of indicators
                - risk_factors: List of risk factors

        Returns:
            str: Profile ID
        """
        if not self.backend:
            raise RuntimeError("Database backend not initialized")
        return self.backend.log_profile(speaker_profile)

    def log_sentiment(self, sentiment_data: Dict[str, Any]) -> str:
        """Log sentiment analysis results

        Args:
            sentiment_data: Sentiment data with keys:
                - message_id or text: Message reference
                - sentiment_score: -1 to 1 scale
                - emotions: Dict of emotion labels
                - confidence: 0-1 confidence score

        Returns:
            str: Sentiment analysis ID
        """
        if not self.backend:
            raise RuntimeError("Database backend not initialized")
        return self.backend.log_sentiment(sentiment_data)

    def log_patterns(self, patterns: List[Dict[str, Any]]) -> List[str]:
        """Log detected behavioral patterns

        Args:
            patterns: List of pattern dictionaries with keys:
                - pattern_type: Type of pattern
                - matched_text: Text where pattern was found
                - severity: 0-1 severity score
                - confidence: 0-1 confidence score
                - context: Dict with additional context

        Returns:
            List of pattern IDs
        """
        if not self.backend:
            raise RuntimeError("Database backend not initialized")
        return self.backend.log_patterns(patterns)

    # ==========================================
    # Connection Management
    # ==========================================

    def close(self) -> None:
        """Close database connection"""
        if self.backend:
            self.backend.close()
            logger.info("Database connector closed")

    def is_connected(self) -> bool:
        """Check if database is connected

        Returns:
            bool: Connection status
        """
        return bool(self.backend and self.backend.is_connected())

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()

    def __repr__(self) -> str:
        """String representation"""
        status = "connected" if self.is_connected() else "disconnected"
        return f"DBConnector(db_type={self.db_type}, status={status})"
