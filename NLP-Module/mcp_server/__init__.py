"""
NLP Module MCP Server

A Model Context Protocol server exposing the NLP module's analysis capabilities
as tools for LLM integration.
"""

from .server import mcp, main

__all__ = ["mcp", "main"]
__version__ = "1.0.0"
