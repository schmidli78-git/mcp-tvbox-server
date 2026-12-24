"""Logging configuration.

The original script configures logging at module level in the
"Logging and configuration" section. This module keeps that logic
available as a dedicated import target; config.py currently performs
the configuration itself so the moved code stays verbatim.
"""

from __future__ import annotations

# Logging is configured in config.py (verbatim move). This module exists
# so that Phase 2's target structure is complete; it re-exports nothing
# to avoid duplicate handler registration.

__all__ = []