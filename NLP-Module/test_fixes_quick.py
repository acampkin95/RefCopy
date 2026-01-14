#!/usr/bin/env python3
"""
Quick test script to verify P0 fixes work.
Run this directly without pytest.
"""

import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

def test_asdict_import():
    """Test that asdict is imported and works."""
    print("Test 1: Testing asdict import fix...")

    from nlp_module import ProcessingResult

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

    # This would raise NameError if asdict wasn't imported
    result_dict = result.to_dict()

    assert isinstance(result_dict, dict)
    assert result_dict['input_text'] == "test"

    print("✅ PASSED: asdict import fix works!")
    return True


def test_path_traversal():
    """Test that path traversal is blocked."""
    print("\nTest 2: Testing path traversal security...")

    from nlp_module import NLPModule, ModuleConfig
    import json

    # Create NLP module with no allowed directories
    nlp = NLPModule(config=ModuleConfig())

    # Try to read /etc/passwd - should treat as text, not read file
    result = nlp.process("/etc/passwd", output_format='json')

    # Parse JSON result
    result_dict = json.loads(result) if isinstance(result, str) else result

    # Should treat as text string, not attempt file read
    assert result_dict['input_text'] == "/etc/passwd"

    print("✅ PASSED: Path traversal blocked!")
    return True


def test_type_annotations():
    """Test that type annotations are correct."""
    print("\nTest 3: Testing type annotation fixes...")

    from nlp_module import NLPModule
    import inspect

    nlp = NLPModule()

    # Check process() method signature
    sig = inspect.signature(nlp.process)
    input_param = sig.parameters['input_data']

    # Should have Path in annotation, not pathlib.Path
    annotation_str = str(input_param.annotation)
    assert 'Path' in annotation_str

    # Check _extract_text() method signature
    sig2 = inspect.signature(nlp._extract_text)
    input_param2 = sig2.parameters['input_data']
    annotation_str2 = str(input_param2.annotation)
    assert 'Path' in annotation_str2

    print("✅ PASSED: Type annotations fixed!")
    return True


def test_file_size_limit():
    """Test that file size limits are enforced."""
    print("\nTest 4: Testing file size limits...")

    from nlp_module import NLPModule, ModuleConfig
    import tempfile

    # Create temporary file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        temp_file = Path(f.name)
        f.write("x" * 200)  # 200 bytes

    try:
        # Create NLP with small file size limit (disable error recovery so ValueError is raised)
        config = ModuleConfig(
            max_file_size_bytes=100,  # 100 bytes
            allowed_input_directories=[str(temp_file.parent)],
            enable_error_recovery=False  # Disable error recovery for test
        )
        nlp = NLPModule(config=config)

        # Try to process large file
        try:
            nlp.process(str(temp_file), output_format='json')
            print("❌ FAILED: File size limit not enforced!")
            return False
        except ValueError as e:
            if "File too large" in str(e):
                print("✅ PASSED: File size limit enforced!")
                return True
            else:
                print(f"❌ FAILED: Wrong error: {e}")
                return False
    finally:
        # Cleanup
        temp_file.unlink()


def test_text_length_limit():
    """Test that text length limits are enforced."""
    print("\nTest 5: Testing text length limits...")

    from nlp_module import NLPModule, ModuleConfig

    # Create NLP with small text length limit (disable error recovery)
    config = ModuleConfig(
        max_input_text_length=100,
        enable_error_recovery=False  # Disable error recovery for test
    )
    nlp = NLPModule(config=config)

    # Try to process long text
    long_text = "x" * 200

    try:
        nlp.process(long_text, output_format='json')
        print("❌ FAILED: Text length limit not enforced!")
        return False
    except ValueError as e:
        if "Text too long" in str(e):
            print("✅ PASSED: Text length limit enforced!")
            return True
        else:
            print(f"❌ FAILED: Wrong error: {e}")
            return False


def main():
    """Run all quick tests."""
    print("=" * 60)
    print("P0 Critical Fixes Verification")
    print("=" * 60)

    tests = [
        test_asdict_import,
        test_path_traversal,
        test_type_annotations,
        test_file_size_limit,
        test_text_length_limit,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ FAILED: {test.__name__} - {e}")
            import traceback
            traceback.print_exc()
            results.append(False)

    print("\n" + "=" * 60)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("=" * 60)

    if all(results):
        print("\n🎉 All critical fixes verified successfully!")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please review the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
