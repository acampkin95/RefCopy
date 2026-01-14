"""
Input Handler for NLP Pipeline
Parses and normalizes various input formats for NLP analysis
"""

import csv
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

logger = logging.getLogger(__name__)


class InputHandler:
    """
    Flexible input parser supporting multiple formats.

    Normalizes various input formats to a standard message structure:
    - Single text string
    - Dictionary with message data
    - List of messages/dictionaries
    - CSV file path
    - JSON file path
    - Pandas DataFrame

    Example:
        handler = InputHandler()

        # Parse text
        messages = handler.parse_input("Hello, how are you?")

        # Parse CSV file
        messages = handler.parse_input("messages.csv")

        # Parse JSON list
        messages = handler.parse_input([
            {"sender": "Alice", "text": "Hi", "timestamp": "2023-01-01 10:00:00"},
            {"sender": "Bob", "text": "Hello", "timestamp": "2023-01-01 10:05:00"}
        ])
    """

    def __init__(self, auto_detect: bool = True) -> None:
        """Initialize input handler

        Args:
            auto_detect: Automatically detect input format
        """
        self.auto_detect = auto_detect
        self.last_parsed = None

    def parse_input(
        self,
        input_data: Any,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Parse flexible input formats

        Args:
            input_data: Input in various formats
            **kwargs: Additional format-specific parameters

        Returns:
            Normalized list of message objects

        Raises:
            ValueError: If input format is not supported
        """
        if input_data is None:
            raise ValueError("Input data cannot be None")

        # Detect and parse based on type
        if isinstance(input_data, str):
            # Could be text, file path, or JSON string
            return self._parse_string_input(input_data, **kwargs)
        elif isinstance(input_data, dict):
            # Single message or multi-field format
            return self._parse_dict_input(input_data)
        elif isinstance(input_data, list):
            # List of messages
            return self._parse_list_input(input_data)
        elif HAS_PANDAS and isinstance(input_data, pd.DataFrame):
            return self._parse_dataframe_input(input_data)
        else:
            raise ValueError(f"Unsupported input type: {type(input_data)}")

    def _parse_string_input(
        self,
        input_str: str,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Parse string input (text, file path, or JSON)"""
        input_str = input_str.strip()

        # Try to detect JSON
        if input_str.startswith('[') or input_str.startswith('{'):
            try:
                data = json.loads(input_str)
                if isinstance(data, list):
                    return self._parse_list_input(data)
                elif isinstance(data, dict):
                    return self._parse_dict_input(data)
            except json.JSONDecodeError:
                pass

        # Try to detect file path
        path = Path(input_str)
        if path.exists() and path.is_file():
            return self._parse_file(path, **kwargs)

        # Treat as plain text message
        return [self._normalize_message({
            'text': input_str,
            'message_type': 'text'
        })]

    def _parse_dict_input(self, input_dict: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse dictionary input"""
        # Check if it's a single message or a container with messages
        if 'messages' in input_dict:
            # Container format
            messages = input_dict['messages']
            if isinstance(messages, list):
                return self._parse_list_input(messages)

        if 'text' in input_dict or 'message' in input_dict or 'content' in input_dict:
            # Single message format
            return [self._normalize_message(input_dict)]

        # Unknown format, treat as single message
        return [self._normalize_message(input_dict)]

    def _parse_list_input(self, input_list: List[Any]) -> List[Dict[str, Any]]:
        """Parse list input"""
        if not input_list:
            raise ValueError("Input list is empty")

        messages = []
        for item in input_list:
            if isinstance(item, dict):
                messages.append(self._normalize_message(item))
            elif isinstance(item, str):
                messages.append(self._normalize_message({'text': item}))
            else:
                logger.warning(f"Skipping unsupported item type: {type(item)}")

        return messages

    def _parse_file(self, file_path: Path, **kwargs) -> List[Dict[str, Any]]:
        """Parse file based on extension"""
        suffix = file_path.suffix.lower()

        if suffix == '.csv':
            return self._parse_csv_file(file_path, **kwargs)
        elif suffix == '.json':
            return self._parse_json_file(file_path)
        elif suffix in ['.xlsx', '.xls']:
            if not HAS_PANDAS:
                raise ImportError("Pandas is required for Excel file support. Install with: pip install openpyxl")
            return self._parse_excel_file(file_path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def _parse_csv_file(self, file_path: Path, **kwargs) -> List[Dict[str, Any]]:
        """Parse CSV file"""
        messages = []

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    messages.append(self._normalize_message(row))

            logger.info(f"Parsed {len(messages)} messages from CSV: {file_path}")
            return messages

        except Exception as e:
            raise ValueError(f"Failed to parse CSV file {file_path}: {e}")

    def _parse_json_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Parse JSON file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if isinstance(data, list):
                messages = self._parse_list_input(data)
            elif isinstance(data, dict):
                messages = self._parse_dict_input(data)
            else:
                raise ValueError(f"Unexpected JSON root type: {type(data)}")

            logger.info(f"Parsed {len(messages)} messages from JSON: {file_path}")
            return messages

        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {file_path}: {e}")
        except Exception as e:
            raise ValueError(f"Failed to parse JSON file {file_path}: {e}")

    def _parse_excel_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Parse Excel file"""
        if not HAS_PANDAS:
            raise ImportError("Pandas required for Excel support")

        try:
            df = pd.read_excel(file_path)
            messages = self._parse_dataframe_input(df)
            logger.info(f"Parsed {len(messages)} messages from Excel: {file_path}")
            return messages

        except Exception as e:
            raise ValueError(f"Failed to parse Excel file {file_path}: {e}")

    def _parse_dataframe_input(self, df: 'pd.DataFrame') -> List[Dict[str, Any]]:
        """Parse Pandas DataFrame"""
        if df.empty:
            raise ValueError("DataFrame is empty")

        messages = []
        for _, row in df.iterrows():
            msg_dict = row.to_dict()
            # Handle NaN values
            msg_dict = {k: v for k, v in msg_dict.items() if pd.notna(v)}
            messages.append(self._normalize_message(msg_dict))

        logger.info(f"Parsed {len(messages)} messages from DataFrame")
        return messages

    @staticmethod
    def _normalize_message(msg_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize message to standard format

        Args:
            msg_dict: Raw message dictionary

        Returns:
            Normalized message dictionary
        """
        normalized = {}

        # Map common field names
        text_fields = ['text', 'message', 'content', 'body', 'msg', 'message_text']
        sender_fields = ['sender', 'sender_name', 'from', 'author', 'speaker', 'person']
        timestamp_fields = ['timestamp', 'datetime', 'date', 'time', 'ts', 'created_at']
        recipient_fields = ['recipient', 'recipients', 'to', 'receiver']

        # Extract text
        for field in text_fields:
            if field in msg_dict and msg_dict[field]:
                normalized['text'] = str(msg_dict[field])
                break

        # Extract sender
        for field in sender_fields:
            if field in msg_dict and msg_dict[field]:
                normalized['sender'] = str(msg_dict[field])
                break

        # Extract timestamp
        for field in timestamp_fields:
            if field in msg_dict and msg_dict[field]:
                normalized['timestamp'] = msg_dict[field]
                break

        # Extract recipients
        for field in recipient_fields:
            if field in msg_dict and msg_dict[field]:
                recipients = msg_dict[field]
                if isinstance(recipients, str):
                    normalized['recipients'] = recipients.split(',')
                elif isinstance(recipients, list):
                    normalized['recipients'] = recipients
                break

        # Add other fields as metadata
        for key, value in msg_dict.items():
            if key not in normalized and value:
                # Map key name to more standard format
                key_lower = key.lower()
                if key_lower not in ['text', 'message', 'content', 'sender', 'timestamp']:
                    normalized[key_lower] = value

        # Ensure text field exists
        if 'text' not in normalized:
            normalized['text'] = ''

        return normalized

    def get_last_parsed(self) -> Optional[List[Dict[str, Any]]]:
        """Get last parsed input"""
        return self.last_parsed

    # ==========================================
    # Validation Helpers
    # ==========================================

    @staticmethod
    def validate_messages(messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate parsed messages

        Args:
            messages: List of message dictionaries

        Returns:
            Validation result dictionary
        """
        result = {
            'valid': True,
            'total_messages': len(messages),
            'messages_with_text': 0,
            'messages_with_sender': 0,
            'messages_with_timestamp': 0,
            'empty_text_count': 0,
            'warnings': []
        }

        for msg in messages:
            if msg.get('text'):
                result['messages_with_text'] += 1
            else:
                result['empty_text_count'] += 1
                result['valid'] = False
                result['warnings'].append("Message with empty text found")

            if msg.get('sender'):
                result['messages_with_sender'] += 1

            if msg.get('timestamp'):
                result['messages_with_timestamp'] += 1

        # Check coverage
        if result['messages_with_text'] == 0:
            result['warnings'].append("No messages with text content")
            result['valid'] = False

        return result
