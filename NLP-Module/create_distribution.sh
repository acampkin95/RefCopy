#!/bin/bash
# Simple Distribution Packaging Script
# Creates distribution archives without requiring Python packaging tools

set -e

echo "═══════════════════════════════════════════════════════════"
echo "    NLP MODULE - DISTRIBUTION PACKAGING"
echo "═══════════════════════════════════════════════════════════"
echo ""

VERSION="1.0.0"
MODULE_NAME="nlp-module"
DELIVERY_DIR="./delivery"

# Create delivery directory
echo "[1/4] Creating delivery directory..."
rm -rf "$DELIVERY_DIR"
mkdir -p "$DELIVERY_DIR"
echo "✓ Created"
echo ""

# Create complete archive
echo "[2/4] Creating complete source archive..."
cd ..
tar --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.pyo' \
    --exclude='.pytest_cache' \
    --exclude='*.egg-info' \
    --exclude='build' \
    --exclude='dist' \
    --exclude='delivery' \
    --exclude='.git' \
    --exclude='.DS_Store' \
    -czf "NLP-Module/delivery/${MODULE_NAME}-complete-v${VERSION}.tar.gz" \
    NLP-Module/
cd NLP-Module
echo "✓ Created complete archive"
echo ""

# Create minimal distribution
echo "[3/4] Creating minimal distribution..."
mkdir -p "$DELIVERY_DIR/minimal"
rsync -av \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='tests/' \
    --exclude='examples/' \
    --exclude='build/' \
    --exclude='dist/' \
    --exclude='delivery/' \
    --exclude='.git' \
    --exclude='*.egg-info' \
    ./ "$DELIVERY_DIR/minimal/" > /dev/null

cd "$DELIVERY_DIR"
tar -czf "${MODULE_NAME}-minimal-v${VERSION}.tar.gz" minimal/
rm -rf minimal/
cd ..
echo "✓ Created minimal archive"
echo ""

# Create delivery manifest
echo "[4/4] Creating delivery manifest..."
cat > "$DELIVERY_DIR/DELIVERY_MANIFEST.txt" << EOF
═══════════════════════════════════════════════════════════
NLP MODULE - DELIVERY PACKAGE v${VERSION}
Generated: $(date)
═══════════════════════════════════════════════════════════

PACKAGE CONTENTS:

1. ${MODULE_NAME}-complete-v${VERSION}.tar.gz
   Complete source code with all files
   - Includes: tests, examples, documentation
   - Size: $(du -h "$DELIVERY_DIR/${MODULE_NAME}-complete-v${VERSION}.tar.gz" | cut -f1)
   - Best for: Development, full integration, testing

2. ${MODULE_NAME}-minimal-v${VERSION}.tar.gz
   Production-ready minimal distribution
   - Excludes: tests, examples (keeps documentation)
   - Size: $(du -h "$DELIVERY_DIR/${MODULE_NAME}-minimal-v${VERSION}.tar.gz" | cut -f1)
   - Best for: Production deployment

═══════════════════════════════════════════════════════════

INSTALLATION INSTRUCTIONS:

Step 1: Extract the archive
  tar -xzf ${MODULE_NAME}-complete-v${VERSION}.tar.gz
  cd NLP-Module

Step 2: Install dependencies
  pip install -r requirements.txt

Step 3: Verify installation
  python3 -c "from nlp_module import NLPModule; print('✓ Success')"

Step 4: Run examples
  python3 examples/01_quick_start.py

═══════════════════════════════════════════════════════════

ALTERNATIVE: Development Installation

  tar -xzf ${MODULE_NAME}-complete-v${VERSION}.tar.gz
  cd NLP-Module
  pip install -e .

This installs in "editable" mode for development.

═══════════════════════════════════════════════════════════

QUICK START:

from nlp_module import NLPModule

# Initialize
nlp = NLPModule(preset='quick')

# Process text
result = nlp.process_text("Your text here")

# Results
print(result.analyses)

═══════════════════════════════════════════════════════════

DOCUMENTATION FILES:

- README.md: Quick start and usage guide
- ARCHITECTURE.md: Technical architecture
- DB_AND_IO_README.md: Database and I/O documentation
- DISTRIBUTION_GUIDE.md: Distribution and integration
- CHANGELOG.md: Version history and features
- DELIVERY_CHECKLIST.md: Quality assurance checklist
- examples/README.md: Examples documentation

═══════════════════════════════════════════════════════════

EXAMPLE FILES:

- examples/01_quick_start.py: Basic usage
- examples/02_database_integration.py: Database logging
- examples/03_markdown_reports.py: Report generation
- examples/04_audio_processing.py: Audio transcription
- examples/05_advanced_usage.py: Advanced features

═══════════════════════════════════════════════════════════

TESTING:

Run the test suite:
  pytest tests/ -v

Run integration tests:
  pytest tests/test_integration.py -v

═══════════════════════════════════════════════════════════

SUPPORT:

Documentation: ./README.md
Architecture: ./ARCHITECTURE.md
Examples: ./examples/
Tests: ./tests/

For technical support, bug reports, or feature requests,
refer to the documentation or contact the development team.

═══════════════════════════════════════════════════════════

FILE CHECKSUMS:

MD5:
EOF

# Add checksums
cd "$DELIVERY_DIR"
md5 *.tar.gz 2>/dev/null >> DELIVERY_MANIFEST.txt || md5sum *.tar.gz 2>/dev/null >> DELIVERY_MANIFEST.txt || echo "N/A" >> DELIVERY_MANIFEST.txt
echo "" >> DELIVERY_MANIFEST.txt
echo "SHA256:" >> DELIVERY_MANIFEST.txt
shasum -a 256 *.tar.gz 2>/dev/null >> DELIVERY_MANIFEST.txt || sha256sum *.tar.gz 2>/dev/null >> DELIVERY_MANIFEST.txt || echo "N/A" >> DELIVERY_MANIFEST.txt

cd ..

echo "✓ Created manifest"
echo ""

# Summary
echo "═══════════════════════════════════════════════════════════"
echo "    PACKAGING COMPLETE"
echo "═══════════════════════════════════════════════════════════"
echo ""
echo "Distribution packages created in: ./delivery/"
echo ""
echo "Files:"
ls -lh "$DELIVERY_DIR" | grep -v "^total" | grep -v "^d"
echo ""
echo "Next steps:"
echo "  1. Review ./delivery/DELIVERY_MANIFEST.txt"
echo "  2. Test extraction and installation"
echo "  3. Share ./delivery/ with consulting firm"
echo ""
echo "✓ Ready for distribution!"
