"""
Optimized NLP Analysis MCP Server
Lightweight, portable server with CSV, email, and audio analysis
"""

import json
import sys
import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

try:
    from mcp.server.fastmcp import FastMCP, Context
    from mcp.server.session import ServerSession
    MCP_AVAILABLE = True
except ImportError:
    # Fallback for testing without MCP
    MCP_AVAILABLE = False
    print("Warning: MCP not installed. Install with: pip install mcp", file=sys.stderr)

# Import analyzers
from core_analyzer import CoreAnalyzer
from csv_analyzer import CSVConversationAnalyzer
from email_analyzer import EmailAnalyzer
from audio_analyzer import AudioAnalyzer


class OptimizedNLPServer:
    """Optimized NLP server with all analyzers"""

    def __init__(self):
        self.core = CoreAnalyzer()
        self.csv_analyzer = CSVConversationAnalyzer()
        self.email_analyzer = EmailAnalyzer()
        self.audio_analyzer = AudioAnalyzer()


# Global server instance
_server = OptimizedNLPServer()


@asynccontextmanager
async def lifespan(app: FastMCP):
    """Server lifespan management"""
    print("🚀 Optimized NLP Server starting...")
    print("✅ Core analyzer ready")
    print("✅ CSV analyzer ready")
    print("✅ Email analyzer ready")
    print("✅ Audio analyzer ready")
    yield


# Create MCP server if available
if MCP_AVAILABLE:
    mcp = FastMCP("Optimized NLP Analysis Server", lifespan=lifespan)
else:
    # Create mock MCP for testing
    class MockMCP:
        def tool(self):
            def decorator(func):
                return func
            return decorator

        def resource(self, uri):
            def decorator(func):
                return func
            return decorator

        def prompt(self):
            def decorator(func):
                return func
            return decorator

        def run(self, **kwargs):
            print(f"MCP Server would run with: {kwargs}")

    mcp = MockMCP()


# =============================================================================
# TEXT ANALYSIS TOOLS
# =============================================================================

@mcp.tool()
def analyze_text_quick(text: str) -> str:
    """
    Quick text analysis for sentiment and basic risk assessment

    Args:
        text: Text to analyze

    Returns:
        JSON with sentiment, risk level, and key indicators
    """
    try:
        result = _server.core.analyze_text(text, analysis_type='quick')
        return json.dumps(result.to_dict(), indent=2)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def analyze_text_full(text: str) -> str:
    """
    Comprehensive text analysis with all checks

    Args:
        text: Text to analyze

    Returns:
        JSON with full analysis results
    """
    try:
        result = _server.core.analyze_text(text, analysis_type='full')
        return json.dumps(result.to_dict(), indent=2)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def assess_risk(text: str) -> str:
    """
    Focused risk assessment for safety concerns

    Args:
        text: Text to assess

    Returns:
        JSON with risk score, level, and indicators
    """
    try:
        result = _server.core.analyze_text(text, analysis_type='risk_only')
        risk_data = {
            'risk_level': result.risk_level,
            'risk_score': result.risk_score,
            'indicators': result.indicators,
            'confidence': result.confidence
        }
        return json.dumps(risk_data, indent=2)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def analyze_conversation(messages: str) -> str:
    """
    Analyze conversation flow and patterns

    Args:
        messages: JSON string of messages or raw text to analyze

    Returns:
        JSON with conversation analysis
    """
    try:
        # Try to parse as JSON first
        try:
            msg_data = json.loads(messages)
            if isinstance(msg_data, list):
                result = _server.core.analyze_conversation(msg_data)
            else:
                # Single message
                result = _server.core.analyze_conversation([msg_data])
        except json.JSONDecodeError:
            # Treat as plain text
            result = _server.core.analyze_conversation([
                {'speaker': 'user', 'text': messages, 'timestamp': 'now'}
            ])

        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


# =============================================================================
# CSV ANALYSIS TOOLS
# =============================================================================

@mcp.tool()
def analyze_csv_file(csv_path: str) -> str:
    """
    Analyze conversation from CSV file

    Args:
        csv_path: Path to CSV file containing conversation

    Returns:
        JSON with conversation analysis
    """
    try:
        result = _server.csv_analyzer.analyze_csv_file(csv_path)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def analyze_csv_content(csv_content: str) -> str:
    """
    Analyze conversation from CSV content

    Args:
        csv_content: CSV content as string

    Returns:
        JSON with conversation analysis
    """
    try:
        result = _server.csv_analyzer.analyze_csv_content(csv_content)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def analyze_messages_list(messages: str) -> str:
    """
    Analyze list of messages from CSV or structured data

    Args:
        messages: JSON string of message list

    Returns:
        JSON with conversation analysis
    """
    try:
        msg_data = json.loads(messages)
        result = _server.csv_analyzer.analyze_messages(msg_data)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


# =============================================================================
# EMAIL ANALYSIS TOOLS
# =============================================================================

@mcp.tool()
def analyze_email_file(email_path: str) -> str:
    """
    Analyze email from file for safety concerns

    Args:
        email_path: Path to .eml or .msg file

    Returns:
        JSON with email analysis
    """
    try:
        result = _server.email_analyzer.analyze_email_file(email_path)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def analyze_email_content(email_content: str) -> str:
    """
    Analyze email from raw content (base64 or bytes)

    Args:
        email_content: Base64 encoded email content or raw email

    Returns:
        JSON with email analysis
    """
    try:
        import base64
        try:
            # Try to decode base64
            email_bytes = base64.b64decode(email_content)
        except Exception:
            # Not base64, treat as raw string
            email_bytes = email_content.encode('utf-8')

        result = _server.email_analyzer.analyze_email_content(email_bytes)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def analyze_email_text(subject: str, sender: str, body: str, recipient: str = "") -> str:
    """
    Analyze email from text components

    Args:
        subject: Email subject
        sender: Sender email/name
        body: Email body text
        recipient: Recipient (optional)

    Returns:
        JSON with email analysis
    """
    try:
        result = _server.email_analyzer.analyze_email_text(subject, sender, body, recipient)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


# =============================================================================
# AUDIO ANALYSIS TOOLS
# =============================================================================

@mcp.tool()
def analyze_audio_file(audio_path: str) -> str:
    """
    Analyze audio file for safety concerns

    Args:
        audio_path: Path to audio file

    Returns:
        JSON with audio analysis
    """
    try:
        result = _server.audio_analyzer.analyze_audio_file(audio_path)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def get_transcription_help() -> str:
    """
    Get help information about audio transcription options

    Returns:
        JSON with transcription help
    """
    try:
        result = _server.audio_analyzer.get_transcription_help()
        return json.dumps(result, indent=2)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


# =============================================================================
# UTILITY TOOLS
# =============================================================================

@mcp.tool()
def get_server_status() -> str:
    """
    Get server status and capabilities

    Returns:
        JSON with server information
    """
    try:
        return json.dumps({
            'server': 'Optimized NLP Analysis Server',
            'version': '1.0.0',
            'status': 'active',
            'capabilities': {
                'text_analysis': True,
                'csv_analysis': True,
                'email_analysis': True,
                'audio_analysis': True
            },
            'analyzers': {
                'core': 'Active',
                'csv': 'Active',
                'email': 'Active',
                'audio': 'Active'
            }
        }, indent=2)
    except Exception as e:
        return json.dumps({'error': str(e)}, indent=2)


@mcp.tool()
def get_available_tools() -> str:
    """
    List all available analysis tools

    Returns:
        JSON with tool list
    """
    tools = {
        'text_analysis': [
            'analyze_text_quick - Fast sentiment and basic risk check',
            'analyze_text_full - Comprehensive text analysis',
            'assess_risk - Focused safety risk assessment',
            'analyze_conversation - Analyze message flow'
        ],
        'csv_analysis': [
            'analyze_csv_file - Analyze CSV conversation file',
            'analyze_csv_content - Analyze CSV content string',
            'analyze_messages_list - Analyze message list'
        ],
        'email_analysis': [
            'analyze_email_file - Analyze .eml/.msg file',
            'analyze_email_content - Analyze raw email content',
            'analyze_email_text - Analyze email components'
        ],
        'audio_analysis': [
            'analyze_audio_file - Analyze audio for concerns',
            'get_transcription_help - Get transcription info'
        ],
        'utility': [
            'get_server_status - Server status',
            'get_available_tools - This list'
        ]
    }

    return json.dumps(tools, indent=2)


# =============================================================================
# RESOURCES
# =============================================================================

@mcp.resource("nlp://version")
def get_version() -> str:
    """Get server version information"""
    return json.dumps({
        'name': 'Optimized NLP Analysis Server',
        'version': '1.0.0',
        'description': 'Lightweight, portable NLP analysis server',
        'features': [
            'CSV conversation analysis',
            'Email safety analysis',
            'Audio transcription & analysis',
            'Text sentiment & risk assessment'
        ]
    }, indent=2)


@mcp.resource("nlp://capabilities")
def get_capabilities() -> str:
    """Get server capabilities"""
    return json.dumps({
        'text_analysis': {
            'sentiment': True,
            'risk_assessment': True,
            'manipulation_detection': True,
            'conversation_flow': True
        },
        'csv_analysis': {
            'conversation_parsing': True,
            'participant_analysis': True,
            'risk_summarization': True,
            'timeline_analysis': True
        },
        'email_analysis': {
            'phishing_detection': True,
            'scam_identification': True,
            'harassment_detection': True,
            'manipulation_tactics': True
        },
        'audio_analysis': {
            'transcription': True,
            'safety_analysis': True,
            'timeline_risk': True,
            'minimax_integration': True
        }
    }, indent=2)


# =============================================================================
# PROMPTS
# =============================================================================

@mcp.prompt()
def analyze_conversation_prompt(csv_content: str) -> str:
    """Generate prompt for analyzing conversation CSV"""
    return f"""Analyze this conversation CSV for safety concerns:

{csv_content}

Use the analyze_csv_content tool to assess:
1. Overall risk level and key indicators
2. Participant behavior patterns
3. Escalation or concerning trends
4. Specific high-risk messages

Provide a safety assessment with recommendations."""


@mcp.prompt()
def email_safety_check(email_subject: str, email_body: str) -> str:
    """Generate prompt for email safety analysis"""
    return f"""Analyze this email for safety concerns:

Subject: {email_subject}
Body: {email_body}

Use the analyze_email_text tool to check for:
1. Phishing or scam indicators
2. Manipulation tactics
3. Harassment or threats
4. Suspicious urgency or pressure

Provide a risk assessment with safety recommendations."""


@mcp.prompt()
def audio_safety_review(audio_path: str) -> str:
    """Generate prompt for audio safety analysis"""
    return f"""Analyze this audio file for safety concerns:

File: {audio_path}

Use the analyze_audio_file tool to:
1. Transcribe the audio content
2. Identify safety or risk indicators
3. Note concerning moments with timestamps
4. Provide overall safety assessment

Focus on identifying potential threats, manipulation, or concerning behavior."""


def main():
    """Main entry point"""
    if not MCP_AVAILABLE:
        print("\n❌ MCP not installed. Install with: pip install mcp")
        print("For basic testing, this will run a simple demonstration.\n")

    import argparse
    parser = argparse.ArgumentParser(description='Optimized NLP Analysis MCP Server')
    parser.add_argument('--transport', choices=['stdio', 'streamable-http'],
                       default='stdio', help='Transport method')
    parser.add_argument('--port', type=int, default=8000, help='Port for HTTP')

    args = parser.parse_args()

    if MCP_AVAILABLE:
        print(f"\n🚀 Starting Optimized NLP Server...")
        print(f"📊 Text, CSV, Email, and Audio Analysis")
        print(f"🔧 Transport: {args.transport}")
        if args.transport == 'streamable-http':
            print(f"🌐 Port: {args.port}")
        print()

        mcp.run(transport=args.transport, port=args.port)
    else:
        # Demo mode without MCP
        print("=" * 60)
        print("Optimized NLP Server - Demo Mode")
        print("=" * 60)
        print("\nAvailable analyzers:")
        print("  ✅ Core NLP (sentiment, risk)")
        print("  ✅ CSV Conversation Analysis")
        print("  ✅ Email Safety Analysis")
        print("  ✅ Audio Analysis (with MiniMax integration)")
        print("\nInstall MCP to run as full server:")
        print("  pip install mcp")
        print("=" * 60)


if __name__ == "__main__":
    main()
