#!/usr/bin/env python3
"""
Example 3: Markdown Report Generation
Demonstrates creating professional markdown reports from NLP analysis
"""

import sys
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).parent.parent))

from nlp_module import NLPModule
from output.markdown_writer import MarkdownWriter


def example_1_full_report():
    """Example 1: Generate full analysis report"""
    print("=" * 60)
    print("Example 1: Full Analysis Report")
    print("=" * 60)

    nlp = NLPModule(preset='deep')

    conversation = [
        {
            "timestamp": "2024-01-20 10:00:00",
            "speaker": "therapist",
            "text": "How have you been feeling this week?"
        },
        {
            "timestamp": "2024-01-20 10:02:00",
            "speaker": "client",
            "text": "I've been struggling a bit. Work stress is getting to me."
        },
        {
            "timestamp": "2024-01-20 10:03:30",
            "speaker": "therapist",
            "text": "I appreciate you sharing that. Can you tell me more about what's happening at work?"
        },
        {
            "timestamp": "2024-01-20 10:05:00",
            "speaker": "client",
            "text": "My manager keeps changing requirements, and I feel like I can't keep up."
        },
        {
            "timestamp": "2024-01-20 10:07:00",
            "speaker": "therapist",
            "text": "That sounds really frustrating. Let's explore some coping strategies together."
        }
    ]

    result = nlp.process_text(conversation)

    with tempfile.TemporaryDirectory() as tmpdir:
        writer = MarkdownWriter(output_dir=tmpdir)
        report_path = writer.write_analysis_report(result.analyses)

        print(f"\n✓ Full report generated")
        print(f"✓ Location: {report_path}")
        print(f"✓ File size: {Path(report_path).stat().st_size} bytes")

        # Show first few lines
        with open(report_path) as f:
            lines = f.readlines()[:15]
            print(f"\n📄 Report preview:")
            print("─" * 60)
            for line in lines:
                print(line.rstrip())
            print("─" * 60)

    print()


def example_2_executive_summary():
    """Example 2: Generate executive summary"""
    print("=" * 60)
    print("Example 2: Executive Summary")
    print("=" * 60)

    nlp = NLPModule(preset='clinical')

    text = """I've been feeling really anxious lately. Every time I think about
    the upcoming presentation, my heart starts racing and I feel like I can't breathe.
    I know it's probably not a big deal, but I can't shake this feeling."""

    result = nlp.process_text(text)

    with tempfile.TemporaryDirectory() as tmpdir:
        writer = MarkdownWriter(output_dir=tmpdir)
        summary_path = writer.write_summary(result.analyses)

        print(f"\n✓ Executive summary generated")
        print(f"✓ Location: {summary_path}")

        # Show content
        with open(summary_path) as f:
            content = f.read()
            print(f"\n📋 Summary:")
            print("─" * 60)
            print(content)
            print("─" * 60)

    print()


def example_3_detailed_report():
    """Example 3: Generate detailed report with all findings"""
    print("=" * 60)
    print("Example 3: Detailed Report")
    print("=" * 60)

    nlp = NLPModule(preset='deep')

    conversation = [
        {"timestamp": "2024-02-01 14:00:00", "speaker": "person_a",
         "text": "I got the promotion I was hoping for!"},
        {"timestamp": "2024-02-01 14:01:00", "speaker": "person_b",
         "text": "That's fantastic! I'm so happy for you!"},
        {"timestamp": "2024-02-01 14:02:00", "speaker": "person_a",
         "text": "Thanks! I couldn't have done it without your support."},
        {"timestamp": "2024-02-01 14:03:00", "speaker": "person_b",
         "text": "You earned it through your hard work!"}
    ]

    result = nlp.process_text(conversation)

    with tempfile.TemporaryDirectory() as tmpdir:
        writer = MarkdownWriter(output_dir=tmpdir)
        detailed_path = writer.write_detailed_report(result.analyses)

        print(f"\n✓ Detailed report generated")
        print(f"✓ Location: {detailed_path}")
        print(f"✓ File size: {Path(detailed_path).stat().st_size} bytes")

    print()


def example_4_custom_template():
    """Example 4: Use custom template for reports"""
    print("=" * 60)
    print("Example 4: Custom Report Template")
    print("=" * 60)

    nlp = NLPModule(preset='quick')

    text = "The project deadline is approaching and I'm feeling the pressure."
    result = nlp.process_text(text)

    # Create custom template
    custom_template = """
# Custom Analysis Report

**Generated:** {timestamp}

## Input Text
{input_text}

## Key Findings
{findings}

## Analysis Complete
    """

    with tempfile.TemporaryDirectory() as tmpdir:
        writer = MarkdownWriter(
            output_dir=tmpdir,
            template=custom_template
        )

        # Note: Custom template support depends on implementation
        report_path = writer.write_analysis_report(result.analyses)

        print(f"\n✓ Custom template report generated")
        print(f"✓ Location: {report_path}")

    print()


def example_5_batch_reports():
    """Example 5: Generate reports for batch processing"""
    print("=" * 60)
    print("Example 5: Batch Report Generation")
    print("=" * 60)

    nlp = NLPModule(preset='behavioral')

    conversations = [
        "Conversation 1: Positive interaction between colleagues",
        "Conversation 2: Conflict resolution discussion",
        "Conversation 3: Support conversation about stress"
    ]

    results = nlp.batch_process(conversations, parallel=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        writer = MarkdownWriter(output_dir=tmpdir)

        report_paths = []
        for i, result in enumerate(results, 1):
            report_path = writer.write_analysis_report(
                result.analyses,
                filename=f"batch_report_{i}.md"
            )
            report_paths.append(report_path)

        print(f"\n✓ Generated {len(report_paths)} reports")
        for i, path in enumerate(report_paths, 1):
            print(f"   {i}. {Path(path).name}")

    print()


def example_6_persistent_reports():
    """Example 6: Save reports to persistent directory"""
    print("=" * 60)
    print("Example 6: Persistent Report Storage")
    print("=" * 60)

    nlp = NLPModule(preset='clinical')

    text = "I'm having trouble sleeping and concentrating. Everything feels overwhelming."
    result = nlp.process_text(text)

    # Create reports directory
    reports_dir = Path.home() / 'nlp_reports'
    reports_dir.mkdir(exist_ok=True)

    writer = MarkdownWriter(output_dir=str(reports_dir))
    report_path = writer.write_analysis_report(result.analyses)

    print(f"\n✓ Report saved to: {report_path}")
    print(f"✓ Reports directory: {reports_dir}")
    print(f"✓ Total reports: {len(list(reports_dir.glob('*.md')))}")

    print("\nNote: Reports saved to ~/nlp_reports/")
    print()


def main():
    """Run all markdown report examples"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 8 + "NLP MODULE - MARKDOWN REPORTS" + " " * 19 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    try:
        example_1_full_report()
        example_2_executive_summary()
        example_3_detailed_report()
        example_4_custom_template()
        example_5_batch_reports()
        example_6_persistent_reports()

        print("=" * 60)
        print("✅ All markdown report examples completed!")
        print("=" * 60)
        print()

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
