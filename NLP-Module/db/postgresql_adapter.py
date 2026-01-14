"""
PostgreSQL Database Adapter for NLP Module
Provides connection pooling and high-performance database operations for NLP analysis results
"""

import logging
import os
import re
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import psycopg2
    from psycopg2 import sql
    from psycopg2.extras import Json, RealDictCursor
    from psycopg2.pool import ThreadedConnectionPool
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

logger = logging.getLogger(__name__)


@dataclass
class DatabaseConfig:
    """PostgreSQL connection configuration

    All values loaded from environment variables for security.
    """
    host: str = field(default_factory=lambda: os.environ.get('POSTGRES_HOST', 'localhost'))
    port: int = field(default_factory=lambda: int(os.environ.get('POSTGRES_PORT', '5432')))
    database: str = field(default_factory=lambda: os.environ.get('POSTGRES_DB', 'nlp_analysis'))
    user: str = field(default_factory=lambda: os.environ.get('POSTGRES_USER', ''))
    password: str = field(default_factory=lambda: os.environ.get('POSTGRES_PASSWORD', ''))
    schema: str = field(default_factory=lambda: os.environ.get('POSTGRES_SCHEMA', 'nlp_module'))
    min_connections: int = field(default_factory=lambda: int(os.environ.get('POSTGRES_MIN_CONN', '2')))
    max_connections: int = field(default_factory=lambda: int(os.environ.get('POSTGRES_MAX_CONN', '10')))

    def __post_init__(self) -> None:
        """Validate required configuration"""
        if self.user and self.password:
            # Only validate if credentials are provided
            pass
        elif self.user or self.password:
            logger.warning(
                "Incomplete database credentials: both user and password are required for authentication"
            )

    @classmethod
    def from_connection_string(cls, connection_string: str) -> 'DatabaseConfig':
        """Create config from connection string

        Args:
            connection_string: PostgreSQL connection string

        Returns:
            DatabaseConfig instance
        """
        # Parse connection string format: postgresql://user:password@host:port/database
        import re
        pattern = r'postgresql://(?:([^:@]+)(?::([^@]+))?@)?([^:/]+)(?::(\d+))?/(.+)'
        match = re.match(pattern, connection_string)

        if match:
            user, password, host, port, database = match.groups()
            return cls(
                host=host,
                port=int(port) if port else 5432,
                database=database,
                user=user or '',
                password=password or ''
            )
        else:
            raise ValueError(f"Invalid connection string format: {connection_string}")


class PostgreSQLAdapter:
    """High-performance PostgreSQL adapter with connection pooling"""

    def __init__(self, config: Optional[DatabaseConfig] = None) -> None:
        """Initialize PostgreSQL adapter with connection pool

        Args:
            config: Database configuration

        Raises:
            ImportError: If psycopg2 is not installed
            RuntimeError: If database connection fails
        """
        if not HAS_PSYCOPG2:
            raise ImportError("psycopg2 is required for PostgreSQL support. Install with: pip install psycopg2-binary")

        self.config = config or DatabaseConfig()
        self.pool: Optional[ThreadedConnectionPool] = None
        self._connected = False

        try:
            self._init_connection_pool()
            self._connected = True
            logger.info(f"PostgreSQL adapter initialized for {self.config.host}:{self.config.port}/{self.config.database}")
        except Exception as e:
            logger.error(f"Failed to initialize PostgreSQL adapter: {e}")
            raise

    def _init_connection_pool(self) -> None:
        """Initialize connection pool with validated configuration"""
        try:
            validated_schema = self._validate_schema_name(self.config.schema)

            self.pool = ThreadedConnectionPool(
                self.config.min_connections,
                self.config.max_connections,
                host=self.config.host,
                port=self.config.port,
                database=self.config.database,
                user=self.config.user or None,
                password=self.config.password or None,
                options=f'-c search_path={validated_schema},public' if validated_schema else ''
            )
            logger.debug(f"Connection pool created with {self.config.min_connections}-{self.config.max_connections} connections")
        except psycopg2.Error as e:
            logger.error(f"PostgreSQL connection failed: {e}")
            raise RuntimeError(f"Failed to connect to PostgreSQL: {e}") from e

    @staticmethod
    def _validate_schema_name(schema: str) -> str:
        """Validate schema name against strict whitelist

        Args:
            schema: Schema name to validate

        Returns:
            str: Validated schema name

        Raises:
            ValueError: If schema name is invalid
        """
        if not schema:
            return ''
        if not re.match(r'^[a-z_][a-z0-9_]*$', schema):
            raise ValueError(
                f"Invalid schema name: '{schema}'. "
                f"Must start with letter/underscore and contain only lowercase letters, numbers, underscores"
            )
        if len(schema) > 63:  # PostgreSQL identifier limit
            raise ValueError(f"Schema name too long: '{schema}' (max 63 characters)")
        return schema

    @contextmanager
    def get_connection(self):
        """Get database connection from pool

        Yields:
            psycopg2 connection
        """
        if not self._connected or not self.pool:
            raise RuntimeError("Database not connected. Call connect() first.")

        conn = None
        try:
            conn = self.pool.getconn()
            yield conn
        finally:
            if conn:
                self.pool.putconn(conn)

    def close(self) -> None:
        """Close all connections in pool"""
        if self.pool:
            self.pool.closeall()
            self._connected = False
            logger.info("Database connection pool closed")

    def is_connected(self) -> bool:
        """Check if database is connected

        Returns:
            bool: Connection status
        """
        return self._connected

    # ==========================================
    # NLP Analysis Result Logging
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
        result_id = str(uuid.uuid4())

        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO nlp_analysis_results
                    (id, result_data, metadata, created_at)
                    VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                """, (
                    result_id,
                    Json(result),
                    Json(metadata or {})
                ))
                conn.commit()
                logger.debug(f"Logged analysis result: {result_id}")

        return result_id

    def log_feedback(self, feedback_data: Dict[str, Any]) -> str:
        """Log user feedback on analysis results

        Args:
            feedback_data: Feedback dictionary containing:
                - result_id: Reference to analysis result
                - feedback_type: 'helpful', 'incorrect', 'needs_clarification'
                - comment: Optional feedback comment

        Returns:
            str: Feedback ID
        """
        feedback_id = str(uuid.uuid4())

        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO nlp_feedback
                    (id, result_id, feedback_type, comment, user_id, created_at)
                    VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                """, (
                    feedback_id,
                    feedback_data.get('result_id'),
                    feedback_data.get('feedback_type'),
                    feedback_data.get('comment'),
                    feedback_data.get('user_id')
                ))
                conn.commit()
                logger.debug(f"Logged feedback: {feedback_id}")

        return feedback_id

    def log_profile(self, speaker_profile: Dict[str, Any]) -> str:
        """Log speaker psychological profile

        Args:
            speaker_profile: Profile data containing:
                - speaker_id or speaker_name
                - personality_traits
                - psychological_indicators
                - risk_factors

        Returns:
            str: Profile ID
        """
        profile_id = str(uuid.uuid4())

        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO speaker_profiles
                    (id, speaker_identifier, profile_data, created_at, updated_at)
                    VALUES (%s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    ON CONFLICT (speaker_identifier) DO UPDATE
                    SET profile_data = EXCLUDED.profile_data, updated_at = CURRENT_TIMESTAMP
                """, (
                    profile_id,
                    speaker_profile.get('speaker_id') or speaker_profile.get('speaker_name'),
                    Json(speaker_profile)
                ))
                conn.commit()
                logger.debug(f"Logged speaker profile: {profile_id}")

        return profile_id

    def log_sentiment(self, sentiment_data: Dict[str, Any]) -> str:
        """Log sentiment analysis results

        Args:
            sentiment_data: Sentiment data containing:
                - message_id or text
                - sentiment_score (-1 to 1)
                - emotion_labels
                - confidence

        Returns:
            str: Sentiment analysis ID
        """
        sentiment_id = str(uuid.uuid4())

        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO sentiment_analysis
                    (id, message_reference, sentiment_score, emotion_data, confidence, created_at)
                    VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                """, (
                    sentiment_id,
                    sentiment_data.get('message_id') or sentiment_data.get('text', ''),
                    sentiment_data.get('sentiment_score', 0.0),
                    Json(sentiment_data.get('emotions', {})),
                    sentiment_data.get('confidence', 0.0)
                ))
                conn.commit()
                logger.debug(f"Logged sentiment analysis: {sentiment_id}")

        return sentiment_id

    def log_patterns(self, patterns: List[Dict[str, Any]]) -> List[str]:
        """Log detected behavioral patterns

        Args:
            patterns: List of pattern dictionaries containing:
                - pattern_type
                - matched_text
                - severity
                - confidence
                - context

        Returns:
            List of pattern IDs
        """
        pattern_ids = []

        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                for pattern in patterns:
                    pattern_id = str(uuid.uuid4())
                    pattern_ids.append(pattern_id)

                    cursor.execute("""
                        INSERT INTO detected_patterns
                        (id, pattern_type, matched_text, severity, confidence, context_data, created_at)
                        VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                    """, (
                        pattern_id,
                        pattern.get('pattern_type'),
                        pattern.get('matched_text'),
                        pattern.get('severity', 0.0),
                        pattern.get('confidence', 0.0),
                        Json(pattern.get('context', {}))
                    ))

                conn.commit()
                logger.debug(f"Logged {len(pattern_ids)} patterns")

        return pattern_ids

    # ==========================================
    # Data Retrieval
    # ==========================================

    def get_analysis_result(self, result_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve analysis result by ID

        Args:
            result_id: Result ID

        Returns:
            Analysis result dictionary or None
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    "SELECT * FROM nlp_analysis_results WHERE id = %s",
                    (result_id,)
                )
                row = cursor.fetchone()
                return dict(row) if row else None

    def get_speaker_profile(self, speaker_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve speaker profile

        Args:
            speaker_id: Speaker identifier

        Returns:
            Profile dictionary or None
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    "SELECT * FROM speaker_profiles WHERE speaker_identifier = %s ORDER BY updated_at DESC LIMIT 1",
                    (speaker_id,)
                )
                row = cursor.fetchone()
                return dict(row) if row else None

    def get_patterns_by_type(self, pattern_type: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get patterns by type

        Args:
            pattern_type: Type of pattern to retrieve
            limit: Maximum results

        Returns:
            List of pattern dictionaries
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    "SELECT * FROM detected_patterns WHERE pattern_type = %s ORDER BY created_at DESC LIMIT %s",
                    (pattern_type, limit)
                )
                return [dict(row) for row in cursor.fetchall()]

    # ==========================================
    # Statistics and Analytics
    # ==========================================

    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics

        Returns:
            Dict: Database statistics
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                stats = {}

                # Count records
                tables = ['nlp_analysis_results', 'nlp_feedback', 'speaker_profiles', 'detected_patterns']
                for table in tables:
                    try:
                        cursor.execute(f"SELECT COUNT(*) as count FROM {sql.Identifier(table)}")
                        result = cursor.fetchone()
                        stats[f"{table}_count"] = result['count'] if result else 0
                    except Exception as e:
                        logger.warning(f"Could not count {table}: {e}")

                return stats
