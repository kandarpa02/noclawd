"""Terminal output helpers.

Centralizes how the CLI prints final results so one-shot commands stay
consistent and testable (``final`` returns the text instead of printing
when ``do_print=False``).
"""

from __future__ import annotations

import sys


def final(text: str, *, do_print: bool = True) -> str:
    """Print (and return) the agent's final output text.

    Strips a single trailing newline for clean terminal output.
    """
    out = (text or "").rstrip("\n")
    if do_print:
        sys.stdout.write(out + "\n")
    return out
