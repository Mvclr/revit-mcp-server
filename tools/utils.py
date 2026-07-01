# -*- coding: utf-8 -*-
"""Utility functions for MCP tools."""

from .rendering import render_response


def format_response(response, render_mode="markdown", include_json="auto"):
    """Format API responses consistently for MCP tool return values."""
    return render_response(
        response,
        include_json=include_json,
        render_mode=render_mode,
    )
