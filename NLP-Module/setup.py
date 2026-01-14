#!/usr/bin/env python3
"""
Setup script for NLP Module

Enables installation via: pip install .
Or: pip install -e .  (for development)

Also supports: python setup.py sdist bdist_wheel (for distribution)
"""

from setuptools import setup, find_packages
import pathlib

# Read README
readme_file = pathlib.Path(__file__).parent / "README.md"
long_description = readme_file.read_text() if readme_file.exists() else ""

# Core dependencies (minimum required)
install_requires = [
    # All core dependencies are from stdlib (no external requirements)
]

# Optional dependency groups
extras_require = {
    "database": [
        "psycopg2-binary>=2.9.0",
        "asyncpg>=0.27.0",
        "redis>=5.0.0",
        "sqlalchemy>=2.0.0",
    ],
    "nlp": [
        "vaderSentiment>=3.3.2",
        "textblob>=0.17.0",
        "nltk>=3.8.0",
        "spacy>=3.5.0",
        "scikit-learn>=1.3.0",
        "numpy>=1.24.0",
        "scipy>=1.10.0",
    ],
    "dev": [
        "pytest>=7.0.0",
        "pytest-cov>=4.0.0",
        "black>=23.0.0",
        "mypy>=1.0.0",
        "ruff>=0.1.0",
        "flake8>=6.0.0",
        "pylint>=2.17.0",
        "bandit>=1.7.0",
    ],
    "docs": [
        "sphinx>=6.0.0",
        "sphinx-rtd-theme>=1.2.0",
    ],
}

# Development extras
extras_require["all"] = sum(extras_require.values(), [])

setup(
    name="nlp-module",
    version="1.0.0",
    description="Flexible, production-ready NLP processing module",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="NLP Module Architecture",
    author_email="support@example.com",
    url="https://github.com/example/nlp-module",
    license="Proprietary",
    python_requires=">=3.8",
    install_requires=install_requires,
    extras_require=extras_require,
    packages=find_packages(),
    package_data={
        "nlp_core": ["*.json"],  # Include patterns.json
        "schemas": ["*.json"],  # Include schema definitions
    },
    include_package_data=True,
    entry_points={
        "console_scripts": [
            "nlp-module=nlp_module:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: Other/Proprietary License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Text Processing :: Linguistic",
    ],
    keywords="nlp text-analysis behavioral-analysis risk-assessment",
    project_urls={
        "Bug Reports": "https://github.com/example/nlp-module/issues",
        "Documentation": "https://github.com/example/nlp-module/wiki",
        "Source Code": "https://github.com/example/nlp-module",
    },
)
