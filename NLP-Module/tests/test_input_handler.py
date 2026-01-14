"""
Unit tests for Input Handler
Tests all input format parsing
"""

import json
import pytest
from pathlib import Path

# Test imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from io.input_handler import InputHandler


class TestInputHandler:
    """Test input parsing functionality"""

    def test_init(self):
        """Test input handler initialization"""
        handler = InputHandler()
        assert handler.auto_detect
        assert handler.last_parsed is None

    def test_parse_text_input(self):
        """Test parsing plain text input"""
        handler = InputHandler()
        text = "Hello, this is a test message"

        messages = handler.parse_input(text)

        assert len(messages) == 1
        assert messages[0]['text'] == text
        assert 'sender' not in messages[0] or not messages[0].get('sender')

    def test_parse_json_string(self):
        """Test parsing JSON string input"""
        handler = InputHandler()
        json_str = json.dumps([
            {'text': 'Message 1', 'sender': 'Alice'},
            {'text': 'Message 2', 'sender': 'Bob'}
        ])

        messages = handler.parse_input(json_str)

        assert len(messages) == 2
        assert messages[0]['text'] == 'Message 1'
        assert messages[0]['sender'] == 'Alice'
        assert messages[1]['text'] == 'Message 2'

    def test_parse_dict_with_text(self):
        """Test parsing single message dict"""
        handler = InputHandler()
        msg_dict = {
            'text': 'Hello',
            'sender': 'Alice',
            'timestamp': '2023-01-01 10:00:00'
        }

        messages = handler.parse_input(msg_dict)

        assert len(messages) == 1
        assert messages[0]['text'] == 'Hello'
        assert messages[0]['sender'] == 'Alice'
        assert messages[0]['timestamp'] == '2023-01-01 10:00:00'

    def test_parse_dict_with_messages_list(self):
        """Test parsing dict with messages key"""
        handler = InputHandler()
        msg_dict = {
            'messages': [
                {'text': 'Msg 1', 'sender': 'Alice'},
                {'text': 'Msg 2', 'sender': 'Bob'}
            ]
        }

        messages = handler.parse_input(msg_dict)

        assert len(messages) == 2
        assert messages[0]['text'] == 'Msg 1'

    def test_parse_list_of_dicts(self):
        """Test parsing list of message dicts"""
        handler = InputHandler()
        msg_list = [
            {'text': 'Hello', 'sender': 'Alice'},
            {'text': 'Hi there', 'sender': 'Bob'}
        ]

        messages = handler.parse_input(msg_list)

        assert len(messages) == 2
        assert messages[0]['sender'] == 'Alice'
        assert messages[1]['sender'] == 'Bob'

    def test_parse_list_of_strings(self):
        """Test parsing list of text strings"""
        handler = InputHandler()
        msg_list = ['First message', 'Second message', 'Third message']

        messages = handler.parse_input(msg_list)

        assert len(messages) == 3
        assert messages[0]['text'] == 'First message'
        assert messages[1]['text'] == 'Second message'

    def test_parse_csv_file(self, tmp_path):
        """Test parsing CSV file"""
        handler = InputHandler()

        # Create test CSV
        csv_file = tmp_path / "messages.csv"
        csv_content = """Date,Time,Sender,Text
2023-01-01,10:00:00,Alice,Hello there
2023-01-01,10:05:00,Bob,Hi Alice"""

        csv_file.write_text(csv_content)

        messages = handler.parse_input(str(csv_file))

        assert len(messages) == 2
        assert messages[0]['text'] == 'Hello there'
        assert messages[0]['sender'] == 'Alice'

    def test_parse_json_file(self, tmp_path):
        """Test parsing JSON file"""
        handler = InputHandler()

        # Create test JSON
        json_file = tmp_path / "messages.json"
        json_data = [
            {'text': 'Message 1', 'sender': 'Alice'},
            {'text': 'Message 2', 'sender': 'Bob'}
        ]
        json_file.write_text(json.dumps(json_data))

        messages = handler.parse_input(str(json_file))

        assert len(messages) == 2
        assert messages[0]['text'] == 'Message 1'

    def test_normalize_message_text_fields(self):
        """Test message normalization with various text field names"""
        handler = InputHandler()

        # Test different text field names
        test_cases = [
            {'text': 'Test message'},
            {'message': 'Test message'},
            {'content': 'Test message'},
            {'body': 'Test message'},
            {'message_text': 'Test message'}
        ]

        for test_msg in test_cases:
            normalized = InputHandler._normalize_message(test_msg)
            assert normalized['text'] == 'Test message'

    def test_normalize_message_sender_fields(self):
        """Test message normalization with various sender field names"""
        # Test different sender field names
        test_cases = [
            {'text': 'Msg', 'sender': 'Alice'},
            {'text': 'Msg', 'sender_name': 'Alice'},
            {'text': 'Msg', 'from': 'Alice'},
            {'text': 'Msg', 'author': 'Alice'},
            {'text': 'Msg', 'speaker': 'Alice'}
        ]

        for test_msg in test_cases:
            normalized = InputHandler._normalize_message(test_msg)
            assert normalized['sender'] == 'Alice'

    def test_normalize_message_recipients(self):
        """Test recipient field parsing"""
        test_cases = [
            {'text': 'Msg', 'recipients': 'Alice,Bob,Charlie'},
            {'text': 'Msg', 'to': 'Alice, Bob, Charlie'},
            {'text': 'Msg', 'recipients': ['Alice', 'Bob']}
        ]

        for test_msg in test_cases:
            normalized = InputHandler._normalize_message(test_msg)
            assert normalized['recipients']
            assert len(normalized['recipients']) > 0

    def test_normalize_message_empty_text(self):
        """Test message normalization with empty text"""
        normalized = InputHandler._normalize_message({})
        assert 'text' in normalized
        assert normalized['text'] == ''

    def test_validate_messages(self):
        """Test message validation"""
        messages = [
            {'text': 'Message 1', 'sender': 'Alice'},
            {'text': 'Message 2', 'sender': 'Bob'},
            {'text': '', 'sender': 'Charlie'}  # Empty text
        ]

        result = InputHandler.validate_messages(messages)

        assert result['total_messages'] == 3
        assert result['messages_with_text'] == 2
        assert result['messages_with_sender'] == 3
        assert result['empty_text_count'] == 1
        assert not result['valid']  # Invalid due to empty message

    def test_validate_messages_all_valid(self):
        """Test validation of all-valid messages"""
        messages = [
            {'text': 'Message 1', 'sender': 'Alice', 'timestamp': '2023-01-01 10:00:00'},
            {'text': 'Message 2', 'sender': 'Bob', 'timestamp': '2023-01-01 10:05:00'}
        ]

        result = InputHandler.validate_messages(messages)

        assert result['total_messages'] == 2
        assert result['messages_with_text'] == 2
        assert result['messages_with_sender'] == 2
        assert result['messages_with_timestamp'] == 2
        assert result['valid']

    def test_error_empty_input(self):
        """Test error handling for empty input"""
        handler = InputHandler()

        with pytest.raises(ValueError, match="Input.*empty"):
            handler.parse_input([])

    def test_error_none_input(self):
        """Test error handling for None input"""
        handler = InputHandler()

        with pytest.raises(ValueError, match="Input data cannot be None"):
            handler.parse_input(None)

    def test_error_unsupported_type(self):
        """Test error handling for unsupported type"""
        handler = InputHandler()

        with pytest.raises(ValueError, match="Unsupported input type"):
            handler.parse_input(12345)  # Integer is unsupported

    def test_error_missing_file(self):
        """Test error handling for missing file"""
        handler = InputHandler()

        with pytest.raises(ValueError, match="Failed to parse"):
            handler.parse_input("/nonexistent/path/file.csv")

    def test_mixed_message_list(self):
        """Test parsing list with mixed dict and string items"""
        handler = InputHandler()
        msg_list = [
            {'text': 'Dict message', 'sender': 'Alice'},
            'String message'
        ]

        messages = handler.parse_input(msg_list)

        assert len(messages) == 2
        assert messages[0]['text'] == 'Dict message'
        assert messages[1]['text'] == 'String message'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
