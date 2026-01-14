"""
Unit tests for Markdown Writer
Tests markdown report generation
"""

import pytest
from pathlib import Path

# Test imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from output.markdown_writer import MarkdownWriter


class TestMarkdownWriter:
    """Test Markdown report writer functionality"""

    def test_init_with_output_dir(self, tmp_path):
        """Test initialization with custom output directory"""
        writer = MarkdownWriter(output_dir=str(tmp_path))
        assert writer.output_dir == tmp_path
        assert tmp_path.exists()

    def test_init_creates_output_dir(self, tmp_path):
        """Test that initialization creates output directory if missing"""
        new_dir = tmp_path / "reports"
        assert not new_dir.exists()

        writer = MarkdownWriter(output_dir=str(new_dir))
        assert new_dir.exists()

    def test_custom_template(self, tmp_path):
        """Test initialization with custom template"""
        custom_template = "# Custom Report\n{summary}"
        writer = MarkdownWriter(template=custom_template, output_dir=str(tmp_path))
        assert writer.template == custom_template

    def test_write_analysis_report(self, tmp_path):
        """Test writing full analysis report"""
        writer = MarkdownWriter(output_dir=str(tmp_path))

        nlp_output = {
            'risk_assessment': {
                'risk_level': 'high',
                'overall_score': 0.85,
                'confidence': 0.9,
                'risk_factors': [
                    {'factor': 'isolation', 'severity': 0.8, 'evidence': 'Mentioned withdrawing from friends'},
                    {'factor': 'depression', 'severity': 0.7, 'evidence': 'Expressed hopelessness'}
                ]
            },
            'detected_patterns': [
                {
                    'category': 'grooming',
                    'matched_text': 'I love you so much',
                    'severity': 0.8,
                    'confidence': 0.9,
                    'supporting_evidence': ['love bombing']
                }
            ],
            'sentiment_analysis': {
                'compound': -0.3,
                'emotions': {'sadness': 0.8, 'fear': 0.6}
            },
            'psychological_profile': {
                'indicators': {'anxiety': 0.7, 'avoidance': 0.5},
                'attachment_style': 'anxious'
            },
            'recommendations': [
                {
                    'priority': 'critical',
                    'title': 'Immediate safety assessment',
                    'description': 'Patient needs urgent evaluation',
                    'rationale': 'Signs of severe distress'
                }
            ],
            'processing_metadata': {
                'processing_time_ms': 1250.5,
                'model_version': '1.0.0',
                'patterns_evaluated': 100
            }
        }

        report_path = writer.write_analysis_report(nlp_output, 'test_report.md')

        assert report_path.exists()
        assert report_path.name == 'test_report.md'

        content = report_path.read_text()
        assert 'Analysis Report' in content
        assert 'high' in content.lower() or 'HIGH' in content
        assert 'grooming' in content

    def test_write_analysis_report_auto_filename(self, tmp_path):
        """Test auto-generated filename"""
        writer = MarkdownWriter(output_dir=str(tmp_path))
        nlp_output = {
            'risk_assessment': {'risk_level': 'low', 'overall_score': 0.2}
        }

        report_path = writer.write_analysis_report(nlp_output)

        assert report_path.exists()
        assert 'analysis_report_' in report_path.name
        assert report_path.name.endswith('.md')

    def test_write_summary(self, tmp_path):
        """Test writing executive summary"""
        writer = MarkdownWriter(output_dir=str(tmp_path))

        nlp_output = {
            'risk_assessment': {
                'risk_level': 'moderate',
                'overall_score': 0.5
            },
            'detected_patterns': [
                {'category': 'manipulation', 'severity': 0.6},
                {'category': 'deception', 'severity': 0.4}
            ],
            'recommendations': [
                {'priority': 'high', 'title': 'Recommend therapy'},
                {'priority': 'medium', 'title': 'Monitor communication'}
            ]
        }

        summary_path = writer.write_summary(nlp_output)

        assert summary_path.exists()
        assert 'summary_' in summary_path.name

        content = summary_path.read_text()
        assert 'Summary' in content
        assert 'moderate' in content.lower()

    def test_write_detailed_report(self, tmp_path):
        """Test writing detailed report"""
        writer = MarkdownWriter(output_dir=str(tmp_path))

        nlp_output = {
            'risk_assessment': {
                'risk_level': 'critical',
                'overall_score': 0.95,
                'risk_factors': [
                    {'factor': 'self-harm', 'severity': 0.95},
                    {'factor': 'suicidality', 'severity': 0.9}
                ]
            },
            'detected_patterns': [
                {
                    'category': 'self-harm',
                    'matched_text': 'I want to hurt myself',
                    'severity': 0.95
                }
            ],
            'clinical_indicators': {
                'dsm5_criteria': {'depression': True, 'anxiety': True},
                'clinical_scales': {'c_ssrs_level': 3, 'bhs_score': 18}
            }
        }

        report_path = writer.write_detailed_report(nlp_output)

        assert report_path.exists()
        assert 'detailed_report_' in report_path.name

        content = report_path.read_text()
        assert 'Detailed' in content
        assert 'Risk Assessment' in content
        assert 'Clinical Indicators' in content

    def test_format_timestamp(self):
        """Test timestamp formatting"""
        timestamp = MarkdownWriter._format_timestamp()
        assert timestamp
        assert len(timestamp) > 10  # Basic length check

    def test_format_summary_with_data(self):
        """Test summary formatting with data"""
        nlp_output = {
            'risk_assessment': {
                'risk_level': 'high',
                'overall_score': 0.8
            },
            'detected_patterns': [{'category': 'grooming'}] * 5
        }

        summary = MarkdownWriter._format_summary(nlp_output)
        assert summary
        assert 'high' in summary.lower() or 'HIGH' in summary
        assert '5' in summary  # Pattern count

    def test_format_analysis_results(self):
        """Test analysis results formatting"""
        nlp_output = {
            'sentiment_analysis': {
                'compound': 0.5,
                'emotions': {'joy': 0.7, 'sadness': 0.3}
            },
            'intent_analysis': {
                'primary_intent': 'seeking_help'
            }
        }

        results = MarkdownWriter._format_analysis_results(nlp_output)
        assert results
        assert '0.50' in results or '0.5' in results
        assert 'joy' in results

    def test_format_detected_patterns(self):
        """Test pattern formatting"""
        nlp_output = {
            'detected_patterns': [
                {
                    'category': 'grooming',
                    'matched_text': 'I love you',
                    'severity': 0.9,
                    'confidence': 0.85
                },
                {
                    'category': 'manipulation',
                    'matched_text': 'You should do this',
                    'severity': 0.7,
                    'confidence': 0.8
                }
            ]
        }

        patterns = MarkdownWriter._format_detected_patterns(nlp_output)
        assert patterns
        assert 'Grooming' in patterns or 'grooming' in patterns
        assert 'Manipulation' in patterns or 'manipulation' in patterns

    def test_format_risk_assessment(self):
        """Test risk assessment formatting"""
        nlp_output = {
            'risk_assessment': {
                'risk_level': 'critical',
                'overall_score': 0.95,
                'confidence': 0.92,
                'risk_factors': [
                    {'factor': 'suicidality', 'severity': 0.95},
                    {'factor': 'isolation', 'severity': 0.8}
                ],
                'protective_factors': [
                    {'factor': 'family support', 'strength': 0.7}
                ]
            }
        }

        risk = MarkdownWriter._format_risk_assessment(nlp_output)
        assert risk
        assert 'CRITICAL' in risk
        assert '95%' in risk or '0.95' in risk
        assert 'suicidality' in risk
        assert 'family support' in risk

    def test_format_recommendations(self):
        """Test recommendations formatting"""
        nlp_output = {
            'recommendations': [
                {
                    'priority': 'critical',
                    'title': 'Immediate psychiatric evaluation',
                    'description': 'Patient shows signs of acute crisis'
                },
                {
                    'priority': 'high',
                    'title': 'Safety planning',
                    'description': 'Develop crisis intervention plan'
                }
            ]
        }

        recommendations = MarkdownWriter._format_recommendations(nlp_output)
        assert recommendations
        assert 'CRITICAL' in recommendations
        assert 'psychiatric' in recommendations
        assert 'Safety planning' in recommendations

    def test_empty_nlp_output(self, tmp_path):
        """Test handling of empty NLP output"""
        writer = MarkdownWriter(output_dir=str(tmp_path))
        nlp_output = {}

        report_path = writer.write_analysis_report(nlp_output)
        assert report_path.exists()

        content = report_path.read_text()
        assert content
        assert 'Report' in content


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
