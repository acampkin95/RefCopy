"""
CSV Conversation Analyzer
Analyzes CSV files containing conversations, chats, or message logs
"""

import csv
import json
import io
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

from .core_analyzer import CoreAnalyzer, AnalysisResult


class CSVConversationAnalyzer:
    """
    Analyzes CSV files containing conversations
    Expected CSV columns: timestamp, speaker, message (flexible naming)
    """

    # Flexible column name mapping
    COLUMN_ALIASES = {
        'timestamp': ['timestamp', 'time', 'date', 'created_at', 'datetime'],
        'speaker': ['speaker', 'user', 'sender', 'author', 'from', 'name'],
        'message': ['message', 'text', 'content', 'body', 'msg']
    }

    def __init__(self):
        self.core = CoreAnalyzer()

    def analyze_csv_file(self, csv_path: str) -> Dict[str, Any]:
        """
        Analyze conversation from CSV file

        Args:
            csv_path: Path to CSV file

        Returns:
            Analysis results
        """
        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return self.analyze_csv_content(content)
        except Exception as e:
            return {'error': f'Failed to read CSV: {str(e)}'}

    def analyze_csv_content(self, csv_content: str) -> Dict[str, Any]:
        """
        Analyze conversation from CSV content string

        Args:
            csv_content: CSV content as string

        Returns:
            Analysis results
        """
        try:
            # Parse CSV
            messages = self._parse_csv(csv_content)

            if not messages:
                return {'error': 'No valid messages found in CSV'}

            # Analyze conversation
            return self.analyze_messages(messages)

        except Exception as e:
            return {'error': f'Failed to analyze CSV: {str(e)}'}

    def analyze_messages(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze list of message dictionaries

        Args:
            messages: List of {'timestamp': str, 'speaker': str, 'message': str}

        Returns:
            Comprehensive analysis results
        """
        # Use core analyzer for conversation analysis
        conversation_result = self.core.analyze_conversation(messages)

        # Additional CSV-specific analysis
        participants = self._extract_participants(messages)
        timeline = self._analyze_timeline(messages)
        communication_patterns = self._analyze_communication_patterns(messages)

        # Risk assessment across conversation
        risk_summary = self._summarize_risk(conversation_result)

        return {
            'summary': {
                'total_messages': len(messages),
                'participants': participants,
                'conversation_duration': timeline['duration'],
                'overall_risk_level': conversation_result['overall']['risk_level'],
                'overall_risk_score': conversation_result['overall']['risk_score']
            },
            'timeline': timeline,
            'participants': participants,
            'conversation_analysis': conversation_result,
            'risk_summary': risk_summary,
            'communication_patterns': communication_patterns,
            'high_risk_messages': self._find_high_risk_messages(messages)
        }

    def _parse_csv(self, csv_content: str) -> List[Dict[str, Any]]:
        """Parse CSV content and extract messages"""
        messages = []

        try:
            # Detect delimiter
            sample = csv_content[:1024]
            delimiter = ',' if ',' in sample else ';'

            # Parse CSV
            reader = csv.DictReader(io.StringIO(csv_content), delimiter=delimiter)

            # Map columns
            column_map = self._map_columns(reader.fieldnames or [])

            # Extract messages
            for row in reader:
                message = self._extract_message(row, column_map)
                if message:
                    messages.append(message)

        except Exception as e:
            raise ValueError(f'CSV parsing failed: {str(e)}')

        return messages

    def _map_columns(self, headers: List[str]) -> Dict[str, Optional[str]]:
        """Map CSV headers to standard column names"""
        column_map = {}

        for standard_name, aliases in self.COLUMN_ALIASES.items():
            column_map[standard_name] = None

            for header in headers:
                if header.lower() in aliases:
                    column_map[standard_name] = header
                    break

        return column_map

    def _extract_message(self, row: Dict[str, Any], column_map: Dict[str, Optional[str]]) -> Optional[Dict[str, Any]]:
        """Extract message from CSV row"""
        # Get message text
        message_col = column_map.get('message')
        if not message_col or not row.get(message_col):
            return None

        # Get speaker
        speaker = 'Unknown'
        speaker_col = column_map.get('speaker')
        if speaker_col and row.get(speaker_col):
            speaker = str(row[speaker_col]).strip()

        # Get timestamp
        timestamp = ''
        timestamp_col = column_map.get('timestamp')
        if timestamp_col and row.get(timestamp_col):
            timestamp = str(row[timestamp_col]).strip()

        return {
            'speaker': speaker,
            'text': str(row[message_col]).strip(),
            'timestamp': timestamp
        }

    def _extract_participants(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract and analyze participants"""
        speakers = {}
        speaker_message_count = {}

        for msg in messages:
            speaker = msg.get('speaker', 'Unknown')
            speaker_message_count[speaker] = speaker_message_count.get(speaker, 0) + 1

        # Calculate percentages
        total = len(messages)
        for speaker, count in speaker_message_count.items():
            speakers[speaker] = {
                'message_count': count,
                'percentage': round((count / total) * 100, 2) if total > 0 else 0
            }

        return {
            'unique_participants': len(speakers),
            'participant_list': list(speakers.keys()),
            'details': speakers
        }

    def _analyze_timeline(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze conversation timeline"""
        if not messages:
            return {'duration': 'unknown'}

        # Simple timeline - message count over time
        # For more advanced analysis, parse timestamps
        message_distribution = {}

        for msg in messages:
            # Use order as proxy for time
            idx = len(message_distribution) + 1
            message_distribution[f'message_{idx}'] = {
                'speaker': msg.get('speaker', 'Unknown'),
                'text_length': len(msg.get('text', ''))
            }

        return {
            'total_messages': len(messages),
            'distribution': message_distribution,
            'duration': 'unknown'  # Would need proper timestamp parsing
        }

    def _analyze_communication_patterns(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze communication patterns"""
        patterns = {
            'message_lengths': [],
            'avg_message_length': 0,
            'response_times': [],  # Placeholder
            'turn_taking': []
        }

        # Message length analysis
        for msg in messages:
            text = msg.get('text', '')
            patterns['message_lengths'].append(len(text))

        if patterns['message_lengths']:
            patterns['avg_message_length'] = round(
                sum(patterns['message_lengths']) / len(patterns['message_lengths']), 2
            )

        # Turn-taking analysis
        if len(messages) > 1:
            for i in range(1, len(messages)):
                current_speaker = messages[i].get('speaker', 'Unknown')
                previous_speaker = messages[i-1].get('speaker', 'Unknown')

                patterns['turn_taking'].append({
                    'message_index': i,
                    'speaker_change': current_speaker != previous_speaker
                })

        return patterns

    def _summarize_risk(self, conversation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Summarize risk across conversation"""
        messages = conversation_result.get('messages', [])

        if not messages:
            return {'summary': 'No messages analyzed'}

        # Collect risk scores
        risk_scores = [msg['analysis']['risk_score'] for msg in messages]

        # Calculate statistics
        avg_risk = sum(risk_scores) / len(risk_scores) if risk_scores else 0
        max_risk = max(risk_scores) if risk_scores else 0

        # Count messages by risk level
        risk_levels = {}
        for msg in messages:
            level = msg['analysis']['risk_level']
            risk_levels[level] = risk_levels.get(level, 0) + 1

        return {
            'average_risk_score': round(avg_risk, 3),
            'maximum_risk_score': round(max_risk, 3),
            'risk_level_distribution': risk_levels,
            'high_risk_message_count': risk_levels.get('high', 0) + risk_levels.get('critical', 0)
        }

    def _find_high_risk_messages(self, messages: List[Dict[str, Any]], threshold: float = 0.5) -> List[Dict[str, Any]]:
        """Find high-risk messages in conversation"""
        high_risk = []

        for msg in messages:
            result = self.core.analyze_text(msg.get('text', ''))
            if result.risk_score >= threshold:
                high_risk.append({
                    'speaker': msg.get('speaker', 'Unknown'),
                    'text': msg.get('text', ''),
                    'risk_score': result.risk_score,
                    'risk_level': result.risk_level,
                    'indicators': result.indicators
                })

        return high_risk
