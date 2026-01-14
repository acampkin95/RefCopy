"""
NLP Module MCP Server

Exposes the NLP module's 36-pass analysis pipeline and specialized analyzers
as MCP tools for LLM integration.
"""

from __future__ import annotations

import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

# Add parent directory to path for NLP module imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.session import ServerSession

# Import NLP Module components
from nlp_module import NLPModule, ModuleConfig, ProcessingMode


@dataclass
class NLPContext:
    """Application context holding the initialized NLP module."""

    nlp: NLPModule
    config: ModuleConfig


@asynccontextmanager
async def nlp_lifespan(server: FastMCP) -> AsyncIterator[NLPContext]:
    """Initialize NLP module on server startup."""
    config = ModuleConfig(
        enable_sentiment_analysis=True,
        enable_behavioral_analysis=True,
        enable_grooming_detection=True,
        enable_risk_assessment=True,
        include_confidence_scores=True,
        include_explanations=True,
        enable_caching=True,
        enable_error_recovery=True,
    )
    nlp = NLPModule(config=config, enable_logging=False)
    try:
        yield NLPContext(nlp=nlp, config=config)
    finally:
        pass  # Cleanup if needed


# Create MCP server with lifespan management
mcp = FastMCP(
    "NLP Analysis Server",
    lifespan=nlp_lifespan,
)


# =============================================================================
# CORE ANALYSIS TOOLS
# =============================================================================

@mcp.tool()
def analyze_text(
    text: str,
    preset: str = "quick",
    output_format: str = "json",
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Analyze text using the NLP pipeline.

    Args:
        text: The text to analyze
        preset: Analysis preset - one of: quick, deep, clinical, behavioral,
                linguistic, risk_only, trauma_focused, sentiment_only
        output_format: Output format - json or markdown

    Returns:
        Analysis results as JSON string

    Presets:
        - quick: Fast analysis (1-2s) - sentiment, behavioral, intent, risk screening
        - deep: Comprehensive 36-pass analysis (5-15s)
        - clinical: Clinical safety-focused analysis (3-5s)
        - behavioral: Behavioral patterns emphasis (2-3s)
        - linguistic: Linguistic analysis emphasis (3-4s)
        - risk_only: Risk assessment only (2s)
        - trauma_focused: Trauma indicators emphasis (2-3s)
        - sentiment_only: Just sentiment & emotion (<1s)
    """
    nlp = ctx.request_context.lifespan_context.nlp

    mode = ProcessingMode.JSON if output_format == "json" else ProcessingMode.MARKDOWN

    # Apply preset configuration
    preset_config = _get_preset_config(preset)

    result = nlp.process(text, output_format=mode)

    if isinstance(result, str):
        return result
    return json.dumps(result.to_dict() if hasattr(result, 'to_dict') else result, indent=2)


@mcp.tool()
def analyze_batch(
    texts: list[str],
    preset: str = "quick",
    parallel: bool = True,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Analyze multiple texts in batch.

    Args:
        texts: List of texts to analyze
        preset: Analysis preset (quick, deep, clinical, behavioral, linguistic)
        parallel: Whether to process in parallel for speed

    Returns:
        JSON array of analysis results
    """
    nlp = ctx.request_context.lifespan_context.nlp

    results = nlp.batch_process(texts, parallel=parallel)

    output = []
    for r in results:
        if hasattr(r, 'to_dict'):
            output.append(r.to_dict())
        else:
            output.append(r)

    return json.dumps(output, indent=2)


# =============================================================================
# SPECIALIZED ANALYZER TOOLS
# =============================================================================

@mcp.tool()
def detect_grooming_patterns(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect grooming patterns in text.

    Analyzes text for the 11-stage grooming progression model including:
    - Target selection indicators
    - Trust building language
    - Isolation tactics
    - Desensitization attempts
    - Boundary testing
    - Secrecy enforcement

    Args:
        text: Text to analyze for grooming patterns

    Returns:
        JSON with grooming indicators, stage detection, and risk level
    """
    from nlp_core.grooming_detector import GroomingDetector

    detector = GroomingDetector()
    result = detector.analyze_message(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_manipulation(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect manipulation tactics in text.

    Identifies 8 manipulation patterns including:
    - Gaslighting
    - Guilt tripping
    - Love bombing
    - Silent treatment indicators
    - DARVO patterns (Deny, Attack, Reverse Victim and Offender)
    - Emotional blackmail
    - Triangulation
    - Moving goalposts

    Args:
        text: Text to analyze for manipulation tactics

    Returns:
        JSON with manipulation indicators and confidence scores
    """
    from nlp_core.manipulation_detector import ManipulationDetector

    detector = ManipulationDetector()
    result = detector.analyze_message(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_trauma_language(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect trauma-related language patterns.

    Analyzes text for PTSD and trauma indicators including:
    - Dissociative language patterns
    - Hypervigilance markers
    - Avoidance language
    - Re-experiencing indicators
    - Emotional numbing signs
    - Trauma-related cognitive distortions

    Args:
        text: Text to analyze for trauma language

    Returns:
        JSON with trauma indicators and clinical recommendations
    """
    from nlp_core.trauma_language_detector import TraumaLanguageDetector

    detector = TraumaLanguageDetector()
    result = detector.analyze(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def analyze_sentiment(
    text: str,
    detailed: bool = True,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Perform sentiment analysis on text.

    Uses VADER + TextBlob for comprehensive sentiment scoring including:
    - Positive/negative/neutral scores
    - Compound sentiment score
    - Emotional valence
    - Subjectivity measure

    Args:
        text: Text to analyze
        detailed: Include detailed emotion breakdown

    Returns:
        JSON with sentiment scores and emotional indicators
    """
    from nlp_core.sentiment_analyzer import SentimentAnalyzer

    analyzer = SentimentAnalyzer()
    result = analyzer.analyze_text(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def assess_risk(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Perform comprehensive risk assessment.

    Evaluates text across multiple risk dimensions:
    - Self-harm indicators
    - Violence risk
    - Crisis indicators
    - Relationship safety
    - Exploitation vulnerability

    Returns a unified 5-level risk score (low, moderate, high, critical, unknown)
    with confidence levels and recommended actions.

    Args:
        text: Text to assess for risk

    Returns:
        JSON with risk levels, scores, and recommendations
    """
    # Risk scoring requires running multiple analyzers first
    # Use the main NLP module for comprehensive risk assessment
    nlp = ctx.request_context.lifespan_context.nlp
    result = nlp.process(text, output_format=ProcessingMode.JSON)

    # Extract risk-related data from the result
    if hasattr(result, 'risk_scores'):
        return json.dumps({
            "risk_scores": result.risk_scores,
            "recommendations": result.recommendations,
            "confidence_scores": result.confidence_scores,
        }, indent=2, default=str)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_deception(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect linguistic deception markers.

    Analyzes text for deception indicators including:
    - Distancing language
    - Qualifying statements
    - Lack of sensory details
    - Inconsistent pronouns
    - Negative emotional leakage
    - Cognitive load markers

    Args:
        text: Text to analyze for deception

    Returns:
        JSON with deception indicators and confidence scores
    """
    from nlp_core.deception_analyzer import DeceptionAnalyzer

    analyzer = DeceptionAnalyzer()
    result = analyzer.analyze_message(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_cognitive_distortions(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect cognitive distortions in text.

    Identifies 15+ cognitive distortion patterns including:
    - All-or-nothing thinking
    - Catastrophizing
    - Mind reading
    - Fortune telling
    - Emotional reasoning
    - Should statements
    - Labeling
    - Personalization
    - Mental filtering
    - Disqualifying the positive

    Args:
        text: Text to analyze for cognitive distortions

    Returns:
        JSON with detected distortions and therapeutic recommendations
    """
    from nlp_core.cognitive_distortion_detector import CognitiveDistortionDetector

    detector = CognitiveDistortionDetector()
    # Wrap text as message list since detector expects conversation format
    messages = _wrap_as_message(text)
    result = detector.detect_distortions(messages)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def analyze_attachment_style(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Analyze attachment style patterns in text.

    Identifies attachment patterns:
    - Secure attachment indicators
    - Anxious attachment patterns
    - Avoidant attachment patterns
    - Disorganized attachment markers

    Args:
        text: Text to analyze for attachment patterns

    Returns:
        JSON with attachment style indicators and scores
    """
    from nlp_core.attachment_style_analyzer import AttachmentStyleAnalyzer

    analyzer = AttachmentStyleAnalyzer()
    result = analyzer.analyze(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def classify_intent(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Classify the intent behind text.

    Identifies message intent categories:
    - Information seeking
    - Support seeking
    - Venting/expressing emotions
    - Confrontation
    - Manipulation attempt
    - Crisis/emergency

    Args:
        text: Text to classify

    Returns:
        JSON with intent classification and confidence scores
    """
    from nlp_core.intent_classifier import IntentClassifier

    classifier = IntentClassifier()
    result = classifier.classify_intent(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_coercion(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect coercion tactics in text.

    Identifies coercive control patterns including:
    - Threats (explicit and implied)
    - Intimidation language
    - Economic abuse indicators
    - Isolation tactics
    - Minimizing/denying harm
    - Blame shifting

    Args:
        text: Text to analyze for coercion

    Returns:
        JSON with coercion indicators and severity assessment
    """
    from nlp_core.coercion_tactics_analyzer import CoercionTacticsAnalyzer

    analyzer = CoercionTacticsAnalyzer()
    # Wrap text as message list since analyzer expects conversation format
    messages = _wrap_as_message(text)
    result = analyzer.analyze_conversation(messages)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def analyze_crisis_indicators(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect crisis and emergency indicators.

    Identifies urgent mental health concerns:
    - Suicidal ideation markers
    - Self-harm indicators
    - Imminent danger signs
    - Severe distress markers
    - Psychotic symptoms

    IMPORTANT: This is a screening tool, not a diagnostic instrument.
    Always involve qualified professionals for crisis response.

    Args:
        text: Text to screen for crisis indicators

    Returns:
        JSON with crisis indicators and recommended actions
    """
    from nlp_core.crisis_detection_service import CrisisDetectionService

    service = CrisisDetectionService()
    result = service.detect_crisis_indicators(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_love_bombing(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect love bombing patterns.

    Identifies excessive flattery and affection bombing:
    - Premature intimacy declarations
    - Excessive compliments
    - Future faking
    - Idealization language
    - Boundary rushing

    Args:
        text: Text to analyze for love bombing

    Returns:
        JSON with love bombing indicators and risk assessment
    """
    from nlp_core.love_bombing_detector import LoveBombingDetector

    detector = LoveBombingDetector()
    result = detector.analyze_love_bombing(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def analyze_power_dynamics(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Analyze power dynamics in text.

    Identifies power relationship patterns:
    - Dominant/submissive language
    - Authority assertions
    - Compliance indicators
    - Resistance markers
    - Power imbalance signs

    Args:
        text: Text to analyze for power dynamics

    Returns:
        JSON with power dynamics indicators
    """
    from nlp_core.power_dynamics_analyzer import PowerDynamicsAnalyzer

    analyzer = PowerDynamicsAnalyzer()
    # Wrap text as message list since analyzer expects conversation format
    messages = _wrap_as_message(text)
    result = analyzer.analyze(messages)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def detect_ai_generated(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Detect if text is AI-generated vs human-written.

    Analyzes linguistic patterns to determine origin:
    - Perplexity scores
    - Burstiness patterns
    - Vocabulary diversity
    - Syntactic patterns

    Args:
        text: Text to analyze

    Returns:
        JSON with AI detection probability and indicators
    """
    from nlp_core.ai_detector import AIDetector

    detector = AIDetector()
    result = detector.detect_ai_content(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


@mcp.tool()
def analyze_linguistic_complexity(
    text: str,
    ctx: Context[ServerSession, NLPContext] = None,
) -> str:
    """
    Analyze linguistic complexity of text.

    Measures:
    - Readability scores (Flesch-Kincaid, etc.)
    - Sentence complexity
    - Vocabulary sophistication
    - Syntactic depth

    Args:
        text: Text to analyze

    Returns:
        JSON with complexity metrics
    """
    from nlp_core.linguistic_complexity_analyzer import LinguisticComplexityAnalyzer

    analyzer = LinguisticComplexityAnalyzer()
    result = analyzer.analyze(text)

    return json.dumps(_to_dict(result), indent=2, default=str)


# =============================================================================
# CONFIGURATION TOOLS
# =============================================================================

@mcp.tool()
def get_available_presets() -> str:
    """
    Get list of available analysis presets.

    Returns:
        JSON with preset names, descriptions, and included passes
    """
    from config.presets import PRESETS

    preset_info = {}
    for name, config in PRESETS.items():
        preset_info[name] = {
            "description": config.get("description", ""),
            "passes": config.get("passes", []),
            "estimated_time": config.get("estimated_time", "unknown"),
        }

    return json.dumps(preset_info, indent=2)


@mcp.tool()
def get_analyzer_list() -> str:
    """
    Get list of available analyzers.

    Returns:
        JSON with analyzer names and descriptions
    """
    analyzers = {
        "sentiment_analyzer": "Sentiment and emotion analysis",
        "grooming_detector": "11-stage grooming pattern detection",
        "manipulation_detector": "8 manipulation tactic identification",
        "trauma_language_detector": "PTSD and trauma indicator detection",
        "deception_analyzer": "Linguistic deception marker analysis",
        "cognitive_distortion_detector": "15+ cognitive distortion patterns",
        "attachment_style_analyzer": "Attachment style pattern analysis",
        "risk_scorer": "Comprehensive risk assessment",
        "intent_classifier": "Message intent classification",
        "coercion_tactics_analyzer": "Coercive control pattern detection",
        "crisis_detection_service": "Crisis and emergency indicator screening",
        "love_bombing_detector": "Love bombing pattern detection",
        "power_dynamics_analyzer": "Power relationship pattern analysis",
        "ai_detector": "AI-generated text detection",
        "linguistic_complexity_analyzer": "Text complexity metrics",
        "emotional_regulation_tracker": "Emotional control assessment",
        "stress_indicator_analyzer": "Stress marker detection",
        "conflict_resolution_analyzer": "Conflict pattern analysis",
        "boundary_violation_tracker": "Personal boundary transgression detection",
        "substance_reference_detector": "Drug/alcohol reference detection",
    }

    return json.dumps(analyzers, indent=2)


# =============================================================================
# RESOURCES
# =============================================================================

@mcp.resource("nlp://config")
def get_current_config(ctx: Context[ServerSession, NLPContext] = None) -> str:
    """Get current NLP module configuration."""
    config = ctx.request_context.lifespan_context.config

    config_dict = {
        "enable_sentiment_analysis": config.enable_sentiment_analysis,
        "enable_behavioral_analysis": config.enable_behavioral_analysis,
        "enable_grooming_detection": config.enable_grooming_detection,
        "enable_risk_assessment": config.enable_risk_assessment,
        "include_confidence_scores": config.include_confidence_scores,
        "include_explanations": config.include_explanations,
        "enable_caching": config.enable_caching,
        "enable_error_recovery": config.enable_error_recovery,
    }

    return json.dumps(config_dict, indent=2)


@mcp.resource("nlp://version")
def get_version() -> str:
    """Get NLP module version information."""
    return json.dumps({
        "module_version": "2.0.0",
        "mcp_server_version": "1.0.0",
        "pipeline_passes": 36,
        "analyzers": 45,
    })


@mcp.resource("nlp://risk-taxonomy")
def get_risk_taxonomy() -> str:
    """Get the unified risk taxonomy definitions."""
    taxonomy = {
        "levels": {
            "low": {
                "score_range": "0.0-0.2",
                "description": "Minimal concern, routine monitoring",
                "action": "No immediate intervention needed",
            },
            "moderate": {
                "score_range": "0.2-0.4",
                "description": "Some concerning indicators present",
                "action": "Increased monitoring recommended",
            },
            "high": {
                "score_range": "0.4-0.7",
                "description": "Significant risk indicators",
                "action": "Professional consultation advised",
            },
            "critical": {
                "score_range": "0.7-1.0",
                "description": "Immediate safety concerns",
                "action": "Urgent intervention required",
            },
            "unknown": {
                "score_range": "N/A",
                "description": "Insufficient data for assessment",
                "action": "Gather more information",
            },
        }
    }

    return json.dumps(taxonomy, indent=2)


# =============================================================================
# PROMPTS
# =============================================================================

@mcp.prompt()
def analyze_conversation(messages: str) -> str:
    """Generate a prompt for analyzing a conversation for safety concerns."""
    return f"""Analyze the following conversation for potential safety concerns,
manipulation patterns, and relationship dynamics. Use the NLP analysis tools
to detect:

1. Grooming patterns (detect_grooming_patterns)
2. Manipulation tactics (detect_manipulation)
3. Power dynamics (analyze_power_dynamics)
4. Risk assessment (assess_risk)

Conversation to analyze:
{messages}

Provide a comprehensive safety assessment with specific recommendations."""


@mcp.prompt()
def clinical_assessment(text: str) -> str:
    """Generate a prompt for clinical mental health assessment."""
    return f"""Perform a clinical assessment of the following text using
NLP analysis tools:

1. Cognitive distortions (detect_cognitive_distortions)
2. Trauma indicators (detect_trauma_language)
3. Attachment patterns (analyze_attachment_style)
4. Crisis indicators (analyze_crisis_indicators)

Text to assess:
{text}

Provide clinical observations and recommendations. Note that this is a
screening tool and should not replace professional diagnosis."""


@mcp.prompt()
def risk_triage(text: str) -> str:
    """Generate a prompt for risk triage assessment."""
    return f"""Perform rapid risk triage on the following text:

1. First, assess overall risk (assess_risk)
2. Check for crisis indicators (analyze_crisis_indicators)
3. Detect any coercion (detect_coercion)

Text to triage:
{text}

Provide immediate risk level and recommended actions."""


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _to_dict(obj: Any) -> dict[str, Any]:
    """Convert dataclass or object to dictionary."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, 'to_dict'):
        return obj.to_dict()
    if hasattr(obj, '__dict__'):
        return {k: _to_dict(v) if hasattr(v, '__dict__') else v
                for k, v in obj.__dict__.items() if not k.startswith('_')}
    return obj


def _wrap_as_message(text: str, speaker: str = "user") -> list[dict[str, Any]]:
    """Wrap text as a message list for analyzers that expect conversation format."""
    return [{"text": text, "speaker": speaker, "timestamp": "now"}]


def _get_preset_config(preset: str) -> dict[str, Any]:
    """Get configuration for a preset."""
    try:
        from config.presets import PRESETS
        return PRESETS.get(preset, PRESETS.get("quick", {}))
    except ImportError:
        return {}


def main():
    """Run the MCP server."""
    import argparse

    parser = argparse.ArgumentParser(description="NLP Analysis MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="Transport method (default: stdio)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for HTTP transport (default: 8000)",
    )

    args = parser.parse_args()

    if args.transport == "streamable-http":
        mcp.run(transport="streamable-http", port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
