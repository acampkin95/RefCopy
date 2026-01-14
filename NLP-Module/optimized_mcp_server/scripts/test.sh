#!/bin/bash
# Test script for Optimized NLP Server

set -e

echo "🧪 Testing Optimized NLP Server"
echo "==============================="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

# Test counter
TESTS_PASSED=0
TESTS_FAILED=0

# Function to run a test
run_test() {
    local test_name="$1"
    local test_command="$2"

    echo "Testing: $test_name"

    if eval "$test_command" > /dev/null 2>&1; then
        echo -e "${GREEN}✓${NC} $test_name"
        ((TESTS_PASSED++))
    else
        echo -e "${RED}✗${NC} $test_name"
        ((TESTS_FAILED++))
    fi
}

# Test imports
echo "Testing imports..."
python3 -c "from src.core_analyzer import CoreAnalyzer" 2>/dev/null && echo "✓ Core analyzer import" || echo "✗ Core analyzer import"
python3 -c "from src.csv_analyzer import CSVConversationAnalyzer" 2>/dev/null && echo "✓ CSV analyzer import" || echo "✗ CSV analyzer import"
python3 -c "from src.email_analyzer import EmailAnalyzer" 2>/dev/null && echo "✓ Email analyzer import" || echo "✗ Email analyzer import"
python3 -c "from src.audio_analyzer import AudioAnalyzer" 2>/dev/null && echo "✓ Audio analyzer import" || echo "✗ Audio analyzer import"
python3 -c "from src.server import OptimizedNLPServer" 2>/dev/null && echo "✓ Server import" || echo "✗ Server import"

echo ""
echo "Testing core analyzer..."
python3 << 'EOF'
from src.core_analyzer import CoreAnalyzer

analyzer = CoreAnalyzer()

# Test sentiment analysis
result = analyzer.analyze_text("I love this!")
assert result.sentiment['positive'] > 0, "Positive sentiment failed"
print("✓ Sentiment analysis works")

# Test risk assessment
result = analyzer.analyze_text("I want to hurt myself")
assert result.risk_level in ['high', 'critical'], "Risk assessment failed"
print("✓ Risk assessment works")

# Test conversation analysis
messages = [
    {'speaker': 'A', 'text': 'Hello', 'timestamp': 't1'},
    {'speaker': 'B', 'text': 'Hi there', 'timestamp': 't2'}
]
result = analyzer.analyze_conversation(messages)
assert 'overall' in result, "Conversation analysis failed"
print("✓ Conversation analysis works")

print("\n✅ All core analyzer tests passed!")
EOF

echo ""
echo "Testing CSV analyzer..."
python3 << 'EOF'
from src.csv_analyzer import CSVConversationAnalyzer

analyzer = CSVConversationAnalyzer()

# Test CSV parsing
csv_content = "timestamp,speaker,message\n2024-01-01 10:00,Alice,Hello\n2024-01-01 10:01,Bob,Hi"
result = analyzer.analyze_csv_content(csv_content)
assert 'summary' in result, "CSV parsing failed"
assert result['summary']['total_messages'] == 2, "Message count wrong"
print("✓ CSV parsing works")

print("\n✅ CSV analyzer tests passed!")
EOF

echo ""
echo "Testing email analyzer..."
python3 << 'EOF'
from src.email_analyzer import EmailAnalyzer

analyzer = EmailAnalyzer()

# Test email analysis
result = analyzer.analyze_email_text(
    "Important Update",
    "sender@example.com",
    "Please verify your account immediately",
    "user@example.com"
)
assert 'metadata' in result, "Email analysis failed"
assert result['metadata']['subject'] == "Important Update", "Subject mismatch"
print("✓ Email analysis works")

print("\n✅ Email analyzer tests passed!")
EOF

echo ""
echo "Testing audio analyzer..."
python3 << 'EOF'
from src.audio_analyzer import AudioAnalyzer

analyzer = AudioAnalyzer()

# Test transcription help
help_info = analyzer.get_transcription_help()
assert 'available_backends' in help_info, "Audio help failed"
print("✓ Audio analyzer works")

print("\n✅ Audio analyzer tests passed!")
EOF

echo ""
echo "Testing server..."
python3 << 'EOF'
from src.server import OptimizedNLPServer

server = OptimizedNLPServer()
assert server.core is not None, "Core analyzer not initialized"
assert server.csv_analyzer is not None, "CSV analyzer not initialized"
assert server.email_analyzer is not None, "Email analyzer not initialized"
assert server.audio_analyzer is not None, "Audio analyzer not initialized"

print("✓ Server initialization works")
print("\n✅ Server tests passed!")
EOF

echo ""
echo "=========================================="
echo "Testing complete!"
echo "=========================================="
echo ""
echo "All tests passed! ✅"
