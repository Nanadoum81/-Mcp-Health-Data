"""Reusable MCP server core.

This package is industry-agnostic: it holds the MCP plumbing helpers and
the guarded-tool pattern that every dataset server in this series reuses.
Dataset-specific code lives under ``datasets/`` — a new industry means a
new dataset module, not a rewrite of the core.
"""
