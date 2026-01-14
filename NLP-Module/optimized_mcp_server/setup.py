#!/usr/bin/env python3
"""
Setup script for Optimized NLP MCP Server
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="optimized-nlp-server",
    version="1.0.0",
    author="NLP Module Team",
    author_email="",
    description="Lightweight, portable MCP server for NLP analysis",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: Other/Proprietary License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Text Processing :: Linguistic",
    ],
    python_requires=">=3.10",
    install_requires=requirements,
    extras_require={
        "whisper": ["openai-whisper>=20231117"],
        "vosk": ["vosk>=0.3.45"],
        "dev": [
            "pytest>=8.0.0",
            "black>=24.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "optimized-nlp-server=src.server:main",
        ],
    },
    include_package_data=True,
    zip_safe=False,
)
