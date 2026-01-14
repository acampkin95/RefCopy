"""
Tests Module - Test suite for NLP module

This package contains comprehensive tests for all NLP module components:

- test_nlp_module.py: Main module tests
- test_analyzers.py: Individual analyzer tests
- test_integration.py: Integration tests
- test_pipeline.py: Pass system tests
- test_schemas.py: Schema validation tests

Run tests with:
    pytest tests/
    pytest tests/ --cov=.

Test Coverage:
- Unit tests for each analyzer
- Integration tests for pipeline execution
- Schema validation tests
- Error handling tests
- Performance benchmarks
"""

__version__ = "1.0.0"
__package__ = "tests"

__all__ = [
    'test_nlp_module',
    'test_analyzers',
    'test_integration',
    'test_pipeline',
    'test_schemas',
]
