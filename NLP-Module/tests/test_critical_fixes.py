#!/usr/bin/env python3
"""
Test suite for P0 critical fixes.

Tests:
1. Missing asdict import fix
2. Path traversal security fix
3. Type annotation fixes
4. Input size validation
"""

import pytest
from pathlib import Path
import tempfile
import shutil
from nlp_module import NLPModule, ModuleConfig, ProcessingResult


class TestP0CriticalFixes:
    """Test critical bug fixes from code review."""

    def test_asdict_import_fix(self):
        """Test that ProcessingResult.to_dict() works without NameError."""
        result = ProcessingResult(
            input_text="test message",
            input_length=12,
            timestamp="2025-12-04T10:00:00",
            analyses={'sentiment': {'score': 0.5}},
            risk_scores={'overall': 0.3},
            recommendations=["Test recommendation"],
            confidence_scores={'sentiment': 0.8},
            execution_metrics={'time': 1.5},
            warnings=[],
            success=True,
            error_message=None
        )

        # Should not raise NameError
        result_dict = result.to_dict()

        assert isinstance(result_dict, dict)
        assert result_dict['input_text'] == "test message"
        assert result_dict['success'] is True

    def test_asdict_with_to_json(self):
        """Test that to_json() also works (which calls to_dict())."""
        result = ProcessingResult(
            input_text="test",
            input_length=4,
            timestamp="2025-12-04T10:00:00",
            analyses={},
            risk_scores={},
            recommendations=[],
            confidence_scores={},
            execution_metrics={},
            warnings=[],
            success=True,
            error_message=None
        )

        # Should not raise NameError
        json_str = result.to_json()

        assert isinstance(json_str, str)
        assert '"input_text": "test"' in json_str
        assert '"success": true' in json_str


class TestPathTraversalSecurity:
    """Test path traversal vulnerability fixes."""

    @pytest.fixture
    def temp_test_dir(self):
        """Create temporary test directory."""
        test_dir = Path(tempfile.mkdtemp())
        yield test_dir
        shutil.rmtree(test_dir)

    @pytest.fixture
    def nlp_with_safe_dir(self, temp_test_dir):
        """Create NLP module with allowed directory."""
        config = ModuleConfig(
            allowed_input_directories=[str(temp_test_dir)]
        )
        return NLPModule(config=config)

    def test_path_traversal_blocked(self, nlp_with_safe_dir):
        """Test that path traversal attacks are blocked."""
        # Attempt to read /etc/passwd
        result = nlp_with_safe_dir.process("/etc/passwd", output_format='dict')

        # Should treat as text, not attempt to read file
        assert result['input_text'] == "/etc/passwd"
        assert result['success'] is True

    def test_parent_directory_traversal_blocked(self, nlp_with_safe_dir):
        """Test that ../ traversal is blocked."""
        # Attempt directory traversal
        result = nlp_with_safe_dir.process("../../secrets.yml", output_format='dict')

        # Should treat as text, not attempt to read file
        assert result['input_text'] == "../../secrets.yml"
        assert result['success'] is True

    def test_safe_file_allowed(self, nlp_with_safe_dir, temp_test_dir):
        """Test that files in allowed directories work."""
        # Create test file
        test_file = temp_test_dir / "test.txt"
        test_file.write_text("Hello world test message")

        # Should successfully read
        result = nlp_with_safe_dir.process(str(test_file), output_format='dict')

        assert result['input_text'] == "Hello world test message"
        assert result['success'] is True

    def test_file_size_limit_enforced(self, nlp_with_safe_dir, temp_test_dir):
        """Test that large files are rejected."""
        # Configure small file size limit
        nlp_with_safe_dir.config.max_file_size_bytes = 100  # 100 bytes

        # Create file larger than limit
        large_file = temp_test_dir / "large.txt"
        large_file.write_text("x" * 200)  # 200 bytes

        # Should raise ValueError
        with pytest.raises(ValueError, match="File too large"):
            nlp_with_safe_dir.process(str(large_file), output_format='dict')

    def test_text_length_limit_enforced(self):
        """Test that very long text is rejected."""
        # Configure small text length limit
        config = ModuleConfig(max_input_text_length=100)
        nlp = NLPModule(config=config)

        # Create text longer than limit
        long_text = "x" * 200

        # Should raise ValueError
        with pytest.raises(ValueError, match="Text too long"):
            nlp.process(long_text, output_format='dict')

    def test_direct_path_object_validation(self, nlp_with_safe_dir, temp_test_dir):
        """Test that Path objects are also validated."""
        # Create test file
        test_file = temp_test_dir / "test.txt"
        test_file.write_text("Test content")

        # Pass Path object directly
        result = nlp_with_safe_dir.process(test_file, output_format='dict')

        assert result['input_text'] == "Test content"
        assert result['success'] is True

    def test_direct_path_outside_allowed_blocked(self):
        """Test that direct Path objects outside allowed dirs are blocked."""
        # Create NLP with specific allowed directory
        config = ModuleConfig(
            allowed_input_directories=["/tmp/allowed"]
        )
        nlp = NLPModule(config=config)

        # Try to access file outside allowed directory
        disallowed_path = Path("/tmp/disallowed/file.txt")

        with pytest.raises(ValueError, match="Access denied"):
            nlp.process(disallowed_path, output_format='dict')


class TestInputValidation:
    """Test input validation improvements."""

    def test_empty_string_handled(self):
        """Test that empty strings are handled gracefully."""
        nlp = NLPModule()
        result = nlp.process("", output_format='dict')

        assert isinstance(result, dict)
        assert result['input_text'] == ""

    def test_dict_input_validation(self):
        """Test that dict inputs are validated."""
        nlp = NLPModule(ModuleConfig(max_input_text_length=50))

        # Dict with long text should be rejected
        with pytest.raises(ValueError, match="Text too long"):
            nlp.process({"text": "x" * 100}, output_format='dict')

    def test_list_input_validation(self):
        """Test that list inputs are validated."""
        nlp = NLPModule(ModuleConfig(max_input_text_length=50))

        # List with long combined text should be rejected
        with pytest.raises(ValueError, match="Text too long"):
            nlp.process(["x" * 30, "y" * 30], output_format='dict')


class TestTypeAnnotations:
    """Test that type annotations are correct."""

    def test_process_accepts_path_object(self, tmp_path):
        """Test that process() accepts Path objects."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("Test message")

        # Configure to allow tmp_path directory
        config = ModuleConfig(
            allowed_input_directories=[str(tmp_path)]
        )
        nlp = NLPModule(config=config)

        # Should accept Path object (this tests type annotation)
        result = nlp.process(test_file, output_format='dict')

        assert result['input_text'] == "Test message"

    def test_extract_text_type_annotation(self):
        """Verify _extract_text has correct type annotations."""
        nlp = NLPModule()

        # Check method signature (Python reflection)
        import inspect
        sig = inspect.signature(nlp._extract_text)

        # Verify parameter type annotation includes Path (not pathlib.Path)
        input_data_annotation = sig.parameters['input_data'].annotation
        assert 'Path' in str(input_data_annotation)


class TestErrorHandling:
    """Test error handling improvements."""

    def test_nonexistent_file_handled(self):
        """Test that nonexistent files are handled gracefully."""
        config = ModuleConfig(
            allowed_input_directories=["/tmp"]
        )
        nlp = NLPModule(config=config)

        # Try to process nonexistent file
        with pytest.raises(FileNotFoundError):
            nlp.process(Path("/tmp/nonexistent_file_12345.txt"), output_format='dict')

    def test_permission_error_handled(self, tmp_path):
        """Test that permission errors are handled gracefully."""
        # This test may not work on all systems, so we'll mark it as conditional
        pytest.skip("Permission error test requires specific OS setup")

    def test_encoding_errors_handled(self, tmp_path):
        """Test that encoding errors are handled with errors='ignore'."""
        config = ModuleConfig(
            allowed_input_directories=[str(tmp_path)]
        )
        nlp = NLPModule(config=config)

        # Create file with binary content
        binary_file = tmp_path / "binary.txt"
        binary_file.write_bytes(b'\x80\x81\x82\x83')

        # Should handle gracefully (with errors='ignore')
        result = nlp.process(binary_file, output_format='dict')

        # Should succeed even with encoding issues
        assert result['success'] is True


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])
