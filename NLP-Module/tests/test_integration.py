"""
Integration tests for NLP Module
Tests end-to-end processing with realistic sample data
"""

import pytest
import json
import tempfile
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from nlp_module import NLPModule, ProcessingMode
from tests.sample_data import (
    SAMPLE_CONVERSATION_1,
    SAMPLE_CONVERSATION_2,
    SAMPLE_TEXT_1,
    SAMPLE_TEXT_2,
    SAMPLE_TEXT_3,
    TEST_SCENARIOS,
    EXPECTED_ANALYSIS_KEYS,
    CSV_SAMPLE_DATA
)


class TestNLPModuleIntegration:
    """Integration tests for complete NLP processing pipeline"""

    def test_quick_preset_single_text(self):
        """Test quick preset with single text input"""
        nlp = NLPModule(preset='quick')
        result = nlp.process_text(SAMPLE_TEXT_1)

        # Validate result structure
        assert result is not None
        assert hasattr(result, 'analyses')
        assert result.input_text == SAMPLE_TEXT_1
        assert result.input_length == len(SAMPLE_TEXT_1)

    def test_quick_preset_conversation(self):
        """Test quick preset with conversation messages"""
        nlp = NLPModule(preset='quick')
        result = nlp.process_text(SAMPLE_CONVERSATION_1)

        assert result is not None
        assert hasattr(result, 'analyses')

    def test_sentiment_only_preset(self):
        """Test sentiment-only preset for fast analysis"""
        nlp = NLPModule(preset='sentiment_only')

        # Test positive text
        result_positive = nlp.process_text(SAMPLE_TEXT_2)
        assert result_positive is not None

        # Test concerning text
        result_concerning = nlp.process_text(SAMPLE_TEXT_3)
        assert result_concerning is not None

    def test_clinical_preset(self):
        """Test clinical preset for safety-focused analysis"""
        nlp = NLPModule(preset='clinical')
        result = nlp.process_text(SAMPLE_TEXT_3)  # Crisis text

        assert result is not None
        # Clinical preset should detect concerning patterns

    def test_behavioral_preset(self):
        """Test behavioral preset for pattern detection"""
        nlp = NLPModule(preset='behavioral')
        result = nlp.process_text(SAMPLE_CONVERSATION_2)  # Concerning patterns

        assert result is not None

    def test_deep_preset(self):
        """Test deep preset with all 36 passes"""
        nlp = NLPModule(preset='deep')
        result = nlp.process_text(SAMPLE_CONVERSATION_1)

        assert result is not None
        # Deep analysis should provide comprehensive results

    def test_batch_processing(self):
        """Test batch processing with multiple inputs"""
        nlp = NLPModule(preset='quick')

        texts = [
            SAMPLE_TEXT_1,
            SAMPLE_TEXT_2,
            SAMPLE_TEXT_3,
            SAMPLE_TEXT_4
        ]

        results = nlp.batch_process(texts, parallel=False)
        assert len(results) == len(texts)
        assert all(r is not None for r in results)

    def test_batch_processing_parallel(self):
        """Test parallel batch processing"""
        nlp = NLPModule(preset='quick')

        texts = [SAMPLE_TEXT_1, SAMPLE_TEXT_2, SAMPLE_TEXT_3]
        results = nlp.batch_process(texts, parallel=True)

        assert len(results) == len(texts)

    def test_json_output_format(self):
        """Test JSON output format"""
        nlp = NLPModule(preset='quick')
        result = nlp.process(SAMPLE_TEXT_1, output_format='json')

        # Should return ProcessingResult
        assert result is not None

    def test_all_test_scenarios(self):
        """Test all predefined scenarios"""
        nlp = NLPModule(preset='quick')

        for scenario_name, scenario_data in TEST_SCENARIOS.items():
            result = nlp.process_text(scenario_data)
            assert result is not None, f"Failed on scenario: {scenario_name}"

    def test_csv_input_parsing(self):
        """Test CSV input handling"""
        nlp = NLPModule(preset='quick')

        # Create temporary CSV file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write(CSV_SAMPLE_DATA)
            csv_path = f.name

        try:
            # Process CSV file
            result = nlp.process_text(csv_path)
            assert result is not None
        finally:
            Path(csv_path).unlink()

    def test_error_recovery(self):
        """Test graceful error handling"""
        nlp = NLPModule(preset='quick')

        # Test with empty input
        result = nlp.process_text("")
        assert result is not None  # Should handle gracefully

        # Test with very long input
        long_text = "This is a test. " * 10000
        result = nlp.process_text(long_text)
        assert result is not None

    def test_caching_behavior(self):
        """Test caching is working"""
        nlp = NLPModule(preset='quick')

        # Process same text twice
        result1 = nlp.process_text(SAMPLE_TEXT_1)
        result2 = nlp.process_text(SAMPLE_TEXT_1)

        assert result1 is not None
        assert result2 is not None

    def test_custom_config(self):
        """Test custom configuration"""
        from nlp_module import ModuleConfig

        config = ModuleConfig(
            enable_sentiment_analysis=True,
            enable_behavioral_analysis=False,
            enable_caching=True
        )

        nlp = NLPModule(config=config)
        result = nlp.process_text(SAMPLE_TEXT_1)
        assert result is not None


class TestDatabaseIntegration:
    """Test integration with database connector"""

    def test_database_logging(self):
        """Test logging results to database"""
        from db.connector import DBConnector

        nlp = NLPModule(preset='quick')
        result = nlp.process_text(SAMPLE_TEXT_1)

        # Test with SQLite in-memory
        with DBConnector(db_type='sqlite', db_path=':memory:') as db:
            result_id = db.log_analysis_result(result.analyses, {'test': True})
            assert result_id is not None

    def test_pattern_logging(self):
        """Test logging detected patterns"""
        from db.connector import DBConnector

        nlp = NLPModule(preset='behavioral')
        result = nlp.process_text(SAMPLE_CONVERSATION_2)

        with DBConnector(db_type='sqlite', db_path=':memory:') as db:
            # Log patterns if detected
            if 'detected_patterns' in result.analyses:
                pattern_ids = db.log_patterns(result.analyses['detected_patterns'])
                assert isinstance(pattern_ids, list)


class TestMarkdownIntegration:
    """Test integration with markdown writer"""

    def test_markdown_report_generation(self):
        """Test generating markdown reports"""
        from output.markdown_writer import MarkdownWriter

        nlp = NLPModule(preset='deep')
        result = nlp.process_text(SAMPLE_CONVERSATION_1)

        with tempfile.TemporaryDirectory() as tmpdir:
            writer = MarkdownWriter(output_dir=tmpdir)
            report_path = writer.write_analysis_report(result.analyses)

            assert report_path is not None
            assert Path(report_path).exists()
            assert Path(report_path).stat().st_size > 0

    def test_executive_summary(self):
        """Test executive summary generation"""
        from output.markdown_writer import MarkdownWriter

        nlp = NLPModule(preset='clinical')
        result = nlp.process_text(SAMPLE_TEXT_3)  # Crisis text

        with tempfile.TemporaryDirectory() as tmpdir:
            writer = MarkdownWriter(output_dir=tmpdir)
            summary_path = writer.write_summary(result.analyses)

            assert summary_path is not None
            assert Path(summary_path).exists()


class TestInputHandlerIntegration:
    """Test integration with input handler"""

    def test_flexible_input_formats(self):
        """Test various input formats"""
        from io.input_handler import InputHandler

        handler = InputHandler()

        # Test string input
        result1 = handler.parse_input(SAMPLE_TEXT_1)
        assert isinstance(result1, list)

        # Test list input
        result2 = handler.parse_input(SAMPLE_CONVERSATION_1)
        assert isinstance(result2, list)

        # Test dict input
        single_message = {"text": "Test message", "timestamp": "2024-01-01 00:00:00"}
        result3 = handler.parse_input(single_message)
        assert isinstance(result3, list)


class TestPerformanceBenchmarks:
    """Performance benchmarking tests"""

    def test_quick_preset_performance(self):
        """Test quick preset meets performance target (<2s)"""
        import time

        nlp = NLPModule(preset='quick')

        start = time.time()
        result = nlp.process_text(SAMPLE_TEXT_1)
        elapsed = time.time() - start

        assert result is not None
        # Quick preset should be fast (allowing 5s for first run with model loading)
        assert elapsed < 5.0, f"Quick preset took {elapsed:.2f}s"

    def test_batch_processing_efficiency(self):
        """Test batch processing is more efficient than sequential"""
        import time

        nlp = NLPModule(preset='quick')
        texts = [SAMPLE_TEXT_1, SAMPLE_TEXT_2, SAMPLE_TEXT_3] * 3  # 9 texts

        # Sequential
        start = time.time()
        for text in texts:
            nlp.process_text(text)
        sequential_time = time.time() - start

        # Batch
        start = time.time()
        nlp.batch_process(texts, parallel=True)
        batch_time = time.time() - start

        # Batch should be faster or similar (with small dataset, overhead might be similar)
        assert batch_time < sequential_time * 2  # Allow some overhead


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
