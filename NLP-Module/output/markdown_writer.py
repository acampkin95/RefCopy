"""
Markdown Report Generator for NLP Analysis Results
Generates professional markdown reports from unified NLP output
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class MarkdownWriter:
    """
    Flexible markdown report generator for NLP analysis results.

    Generates comprehensive markdown reports from unified NLP output,
    supporting customizable templates and formatting.

    Example:
        writer = MarkdownWriter(output_dir='./reports')
        report_path = writer.write_analysis_report(nlp_output, 'analysis.md')
    """

    DEFAULT_TEMPLATE = """# NLP Analysis Report

Generated: {timestamp}

## Executive Summary

{summary}

## Analysis Results

{results}

## Patterns Detected

{patterns}

## Risk Assessment

{risk}

## Recommendations

{recommendations}

## Appendix

### Processing Metadata
{metadata}

### Full Raw Data
```json
{raw_data}
```
"""

    def __init__(
        self,
        template: Optional[str] = None,
        output_dir: str = './output'
    ) -> None:
        """Initialize markdown writer

        Args:
            template: Optional custom template with placeholders
            output_dir: Output directory for markdown files
        """
        self.template = template or self.DEFAULT_TEMPLATE
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"MarkdownWriter initialized with output_dir: {self.output_dir}")

    def write_analysis_report(
        self,
        nlp_output: Dict[str, Any],
        filename: Optional[str] = None
    ) -> Path:
        """Write comprehensive analysis report

        Args:
            nlp_output: UnifiedNLPOutput dictionary
            filename: Output filename (auto-generated if None)

        Returns:
            Path to written file
        """
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"analysis_report_{timestamp}.md"

        output_path = self.output_dir / filename

        # Generate report content
        report_content = self._generate_full_report(nlp_output)

        # Write to file
        output_path.write_text(report_content, encoding='utf-8')
        logger.info(f"Wrote analysis report to {output_path}")

        return output_path

    def write_summary(self, nlp_output: Dict[str, Any]) -> Path:
        """Write executive summary (1-2 pages)

        Args:
            nlp_output: UnifiedNLPOutput dictionary

        Returns:
            Path to written file
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"summary_{timestamp}.md"
        output_path = self.output_dir / filename

        # Generate summary
        summary_content = self._generate_summary(nlp_output)

        output_path.write_text(summary_content, encoding='utf-8')
        logger.info(f"Wrote summary to {output_path}")

        return output_path

    def write_detailed_report(self, nlp_output: Dict[str, Any]) -> Path:
        """Write detailed report with all findings

        Args:
            nlp_output: UnifiedNLPOutput dictionary

        Returns:
            Path to written file
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"detailed_report_{timestamp}.md"
        output_path = self.output_dir / filename

        # Generate detailed report
        detailed_content = self._generate_detailed_report(nlp_output)

        output_path.write_text(detailed_content, encoding='utf-8')
        logger.info(f"Wrote detailed report to {output_path}")

        return output_path

    # ==========================================
    # Report Generation Methods
    # ==========================================

    def _generate_full_report(self, nlp_output: Dict[str, Any]) -> str:
        """Generate full report using template"""
        return self.template.format(
            timestamp=self._format_timestamp(),
            summary=self._format_summary(nlp_output),
            results=self._format_analysis_results(nlp_output),
            patterns=self._format_detected_patterns(nlp_output),
            risk=self._format_risk_assessment(nlp_output),
            recommendations=self._format_recommendations(nlp_output),
            metadata=self._format_metadata(nlp_output),
            raw_data=self._format_raw_data(nlp_output)
        )

    def _generate_summary(self, nlp_output: Dict[str, Any]) -> str:
        """Generate executive summary"""
        lines = [
            "# NLP Analysis Summary",
            "",
            f"Generated: {self._format_timestamp()}",
            "",
            "## Key Findings",
            ""
        ]

        # Add risk assessment summary
        risk = nlp_output.get('risk_assessment', {})
        if risk:
            lines.append(f"**Overall Risk Level**: {risk.get('risk_level', 'unknown').upper()}")
            lines.append(f"**Risk Score**: {risk.get('overall_score', 0.0):.2%}")
            lines.append("")

        # Add detected patterns summary
        patterns = nlp_output.get('detected_patterns', [])
        if patterns:
            lines.append(f"**Patterns Detected**: {len(patterns)}")
            high_severity = [p for p in patterns if p.get('severity', 0) > 0.7]
            if high_severity:
                lines.append(f"**High-Severity Patterns**: {len(high_severity)}")
            lines.append("")

        # Add psychological profile summary
        profile = nlp_output.get('psychological_profile', {})
        if profile:
            lines.append("## Psychological Profile Summary")
            indicators = profile.get('indicators', {})
            if indicators:
                for key, value in list(indicators.items())[:5]:  # Top 5
                    lines.append(f"- {key}: {value}")
            lines.append("")

        lines.append("## Recommendations")
        recommendations = nlp_output.get('recommendations', [])
        if recommendations:
            for rec in recommendations[:5]:  # Top 5
                priority = rec.get('priority', 'medium').upper()
                lines.append(f"- [{priority}] {rec.get('title', 'Unnamed recommendation')}")
        else:
            lines.append("- No specific recommendations at this time")

        return "\n".join(lines)

    def _generate_detailed_report(self, nlp_output: Dict[str, Any]) -> str:
        """Generate detailed report with comprehensive findings"""
        lines = [
            "# Detailed NLP Analysis Report",
            "",
            f"Generated: {self._format_timestamp()}",
            ""
        ]

        # Risk Assessment
        lines.append("## Risk Assessment")
        lines.extend(self._format_risk_assessment(nlp_output).split('\n'))
        lines.append("")

        # Detailed Pattern Analysis
        lines.append("## Detected Patterns (Detailed)")
        lines.extend(self._format_pattern_details(nlp_output).split('\n'))
        lines.append("")

        # Psychological Analysis
        lines.append("## Psychological Profile Analysis")
        lines.extend(self._format_psychological_analysis(nlp_output).split('\n'))
        lines.append("")

        # Clinical Indicators
        lines.append("## Clinical Indicators")
        lines.extend(self._format_clinical_indicators(nlp_output).split('\n'))
        lines.append("")

        # Recommendations with Evidence
        lines.append("## Recommendations with Evidence")
        lines.extend(self._format_detailed_recommendations(nlp_output).split('\n'))

        return "\n".join(lines)

    # ==========================================
    # Formatting Helpers
    # ==========================================

    @staticmethod
    def _format_timestamp() -> str:
        """Format current timestamp"""
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    @staticmethod
    def _format_summary(nlp_output: Dict[str, Any]) -> str:
        """Format summary section"""
        lines = []

        risk = nlp_output.get('risk_assessment', {})
        if risk:
            lines.append(f"Overall Risk Level: **{risk.get('risk_level', 'unknown').upper()}**")
            lines.append(f"Risk Score: {risk.get('overall_score', 0.0):.1%}")

        patterns = nlp_output.get('detected_patterns', [])
        if patterns:
            lines.append(f"Patterns Detected: {len(patterns)}")

        return "\n".join(lines) if lines else "No summary data available"

    @staticmethod
    def _format_analysis_results(nlp_output: Dict[str, Any]) -> str:
        """Format analysis results section"""
        lines = []

        # Sentiment
        sentiment = nlp_output.get('sentiment_analysis', {})
        if sentiment:
            score = sentiment.get('compound', 0)
            lines.append(f"**Sentiment Score**: {score:.2f}")
            if sentiment.get('emotions'):
                lines.append("**Emotions Detected**:")
                for emotion, intensity in sentiment.get('emotions', {}).items():
                    lines.append(f"  - {emotion}: {intensity:.1%}")

        # Intent
        intent = nlp_output.get('intent_analysis', {})
        if intent:
            lines.append(f"**Primary Intent**: {intent.get('primary_intent', 'unknown')}")

        return "\n".join(lines) if lines else "No analysis results available"

    @staticmethod
    def _format_detected_patterns(nlp_output: Dict[str, Any]) -> str:
        """Format detected patterns section"""
        patterns = nlp_output.get('detected_patterns', [])

        if not patterns:
            return "No patterns detected"

        lines = []
        # Group by category
        by_category = {}
        for pattern in patterns:
            category = pattern.get('category', 'uncategorized')
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(pattern)

        for category, patterns_in_cat in by_category.items():
            lines.append(f"### {category.title()}")
            lines.append(f"Count: {len(patterns_in_cat)}")

            for pattern in patterns_in_cat[:3]:  # Show top 3 per category
                matched = pattern.get('matched_text', 'N/A')
                severity = pattern.get('severity', 0)
                confidence = pattern.get('confidence', 0)
                lines.append(f"- \"{matched}\" (Severity: {severity:.0%}, Confidence: {confidence:.0%})")

            if len(patterns_in_cat) > 3:
                lines.append(f"- ... and {len(patterns_in_cat) - 3} more")
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def _format_risk_assessment(nlp_output: Dict[str, Any]) -> str:
        """Format risk assessment section"""
        risk = nlp_output.get('risk_assessment', {})

        if not risk:
            return "No risk assessment available"

        lines = [
            f"**Risk Level**: {risk.get('risk_level', 'unknown').upper()}",
            f"**Overall Score**: {risk.get('overall_score', 0):.1%}",
            f"**Confidence**: {risk.get('confidence', 0):.1%}",
        ]

        if risk.get('risk_factors'):
            lines.append("\n**Risk Factors**:")
            for factor in risk.get('risk_factors', [])[:5]:
                factor_name = factor.get('factor', 'Unknown')
                severity = factor.get('severity', 0)
                lines.append(f"  - {factor_name}: {severity:.0%}")

        if risk.get('protective_factors'):
            lines.append("\n**Protective Factors**:")
            for factor in risk.get('protective_factors', [])[:5]:
                factor_name = factor.get('factor', 'Unknown')
                strength = factor.get('strength', 0)
                lines.append(f"  - {factor_name}: {strength:.0%}")

        return "\n".join(lines)

    @staticmethod
    def _format_recommendations(nlp_output: Dict[str, Any]) -> str:
        """Format recommendations section"""
        recommendations = nlp_output.get('recommendations', [])

        if not recommendations:
            return "No recommendations at this time"

        lines = []
        for i, rec in enumerate(recommendations[:5], 1):
            priority = rec.get('priority', 'medium').upper()
            title = rec.get('title', 'Unnamed')
            description = rec.get('description', '')

            lines.append(f"{i}. **[{priority}] {title}**")
            if description:
                lines.append(f"   {description}")

        return "\n".join(lines)

    @staticmethod
    def _format_metadata(nlp_output: Dict[str, Any]) -> str:
        """Format processing metadata"""
        metadata = nlp_output.get('processing_metadata', {})

        if not metadata:
            return "No metadata available"

        lines = [
            f"- Processing Time: {metadata.get('processing_time_ms', 0):.0f} ms",
            f"- Model Version: {metadata.get('model_version', 'unknown')}",
            f"- Patterns Evaluated: {metadata.get('patterns_evaluated', 0)}",
            f"- Messages Analyzed: {metadata.get('messages_analyzed', 0)}",
        ]

        return "\n".join(lines)

    @staticmethod
    def _format_raw_data(nlp_output: Dict[str, Any]) -> str:
        """Format raw data as JSON"""
        try:
            return json.dumps(nlp_output, indent=2, default=str)
        except Exception:
            return str(nlp_output)

    @staticmethod
    def _format_pattern_details(nlp_output: Dict[str, Any]) -> str:
        """Format detailed pattern information"""
        patterns = nlp_output.get('detected_patterns', [])

        if not patterns:
            return "No patterns detected"

        lines = []
        for i, pattern in enumerate(patterns, 1):
            lines.append(f"### Pattern {i}")
            lines.append(f"- **Category**: {pattern.get('category', 'unknown')}")
            lines.append(f"- **Matched Text**: {pattern.get('matched_text', 'N/A')}")
            lines.append(f"- **Severity**: {pattern.get('severity', 0):.1%}")
            lines.append(f"- **Confidence**: {pattern.get('confidence', 0):.1%}")
            if pattern.get('supporting_evidence'):
                lines.append(f"- **Evidence**: {', '.join(pattern['supporting_evidence'][:3])}")
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def _format_psychological_analysis(nlp_output: Dict[str, Any]) -> str:
        """Format psychological profile analysis"""
        profile = nlp_output.get('psychological_profile', {})

        if not profile:
            return "No psychological profile available"

        lines = []

        indicators = profile.get('indicators', {})
        if indicators:
            lines.append("**Psychological Indicators**:")
            for key, value in indicators.items():
                lines.append(f"- {key}: {value}")

        attachment = profile.get('attachment_style', 'unknown')
        lines.append(f"\n**Attachment Style**: {attachment}")

        return "\n".join(lines)

    @staticmethod
    def _format_clinical_indicators(nlp_output: Dict[str, Any]) -> str:
        """Format clinical indicators"""
        clinical = nlp_output.get('clinical_indicators', {})

        if not clinical:
            return "No clinical indicators available"

        lines = []

        dsm5 = clinical.get('dsm5_criteria', {})
        if dsm5:
            lines.append("**DSM-5 Criteria**:")
            for criterion, met in dsm5.items():
                status = "Met" if met else "Not met"
                lines.append(f"- {criterion}: {status}")

        scales = clinical.get('clinical_scales', {})
        if scales:
            lines.append("\n**Clinical Scales**:")
            for scale, score in scales.items():
                if score is not None:
                    lines.append(f"- {scale}: {score}")

        return "\n".join(lines)

    @staticmethod
    def _format_detailed_recommendations(nlp_output: Dict[str, Any]) -> str:
        """Format detailed recommendations with evidence"""
        recommendations = nlp_output.get('recommendations', [])

        if not recommendations:
            return "No recommendations available"

        lines = []
        for i, rec in enumerate(recommendations, 1):
            lines.append(f"### Recommendation {i}")
            lines.append(f"**Priority**: {rec.get('priority', 'medium').upper()}")
            lines.append(f"**Title**: {rec.get('title', 'Unnamed')}")
            lines.append(f"**Description**: {rec.get('description', '')}")

            if rec.get('rationale'):
                lines.append(f"**Rationale**: {rec['rationale']}")

            if rec.get('actionable_steps'):
                lines.append("**Action Steps**:")
                for step in rec['actionable_steps']:
                    lines.append(f"  - {step}")

            lines.append("")

        return "\n".join(lines)
