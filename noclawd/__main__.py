"""Noclawd CLI entry point (python -m noclawd).

Delegates to the Typer application defined in :mod:`noclawd.cli.main`,
so ``python -m noclawd ...`` and the installed ``noclawd`` console script
behave identically.
"""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    from .cli.main import app

    return app(args=argv, standalone_mode=False) if argv is not None else app()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
