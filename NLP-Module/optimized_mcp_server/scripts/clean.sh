#!/bin/bash
# Clean build artifacts and cache

echo "Cleaning Optimized NLP Server build artifacts..."

# Remove build artifacts
rm -rf build/
rm -rf dist/
rm -rf *.egg-info/
rm -rf src.egg-info/

# Remove cache directories
rm -rf __pycache__/
rm -rf src/__pycache__/
rm -rf src/*/__pycache__/

# Remove cache files
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete
find . -type f -name "*.pyo" -delete
find . -type f -name "*.pyd" -delete

# Remove pytest cache
rm -rf .pytest_cache/

# Remove coverage reports
rm -rf htmlcov/
rm -rf .coverage
rm -rf .coverage.*

# Remove mypy cache
rm -rf .mypy_cache/

# Remove ruff cache
rm -rf .ruff_cache/

# Remove temporary files
find . -type f -name ".DS_Store" -delete
find . -type f -name "Thumbs.db" -delete

echo "✅ Clean complete!"
