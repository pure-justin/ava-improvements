"""
Ava Tool Registry - Dynamic tool loading, health tracking, and capability matching.

This replaces the basic ToolRouter with a proper registry that supports:
- Dynamic tool registration and discovery
- Plugin-based tool loading from directories
- Tool health monitoring and automatic disable/re-enable
- Capability-based matching (not just keyword substring)
- Tool dependencies and prerequisites
- Tool versioning and metadata
"""

from .tool_registry import ToolRegistry, Tool, ToolCategory, ToolHealth

__all__ = ["ToolRegistry", "Tool", "ToolCategory", "ToolHealth"]
