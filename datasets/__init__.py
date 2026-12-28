"""Dataset modules — one per industry.

Each module owns its loader, schema, analysis functions and tool
registration. The server core (``core/``) never changes between
industries; only this folder grows.
"""
