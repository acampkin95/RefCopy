"""
NLP Core Module - 40+ Specialized Analyzers

This package contains all specialized NLP analyzers including:
- Sentiment analysis
- Behavioral pattern detection
- Risk assessment
- Grooming detection
- Trauma language detection
- And many more specialized analyses

Analyzers are implemented as standalone modules that can be imported
directly or used through the pass system framework.

Example:
    >>> from nlp_core.sentiment_analyzer import SentimentAnalyzer
    >>> analyzer = SentimentAnalyzer()
    >>> result = analyzer.analyze("This is great!")
"""

__version__ = "1.0.0"
__package__ = "nlp_core"

# Lazy imports to avoid circular dependencies and improve startup time
def __getattr__(name):
    """Lazy load analyzer modules on demand"""
    if name == 'all_analyzers':
        import os
        import glob

        # Get all Python files in this directory
        current_dir = os.path.dirname(__file__)
        py_files = glob.glob(os.path.join(current_dir, '*.py'))

        # Extract module names and exclude __init__
        analyzers = [
            os.path.basename(f)[:-3]  # Remove .py extension
            for f in py_files
            if os.path.basename(f) not in ['__init__.py', 'patterns.json']
            and not os.path.basename(f).startswith('_')
        ]

        return sorted(analyzers)

    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


__all__ = [
    'all_analyzers',
]
