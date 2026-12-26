"""``noclawd skills`` subcommands.

Registered onto the ``skills`` Typer app in :mod:`noclawd.cli.main`.
"""

from __future__ import annotations

from typing import Optional

import typer

from noclawd.skills import install_skill, load_skill_catalog, remove_skill


def register(app: typer.Typer) -> None:
    """Attach skill commands to ``app``."""

    @app.command("list")
    def list_cmd() -> None:
        """List available skills (bundled + personal)."""
        catalog = load_skill_catalog(None)
        if not catalog.skills:
            print("No skills available.")
            return
        print(f"{len(catalog.skills)} skill(s):")
        for s in catalog.skills:
            desc = (s.get("description") or "").strip().replace("\n", " ")
            src = s.get("source", "")
            suffix = f"  [{src}]" if src else ""
            print(f"  - {s.get('name')}:{desc[:90]}{suffix}")

    @app.command("install")
    def install_cmd(
        source: str = typer.Argument(..., help="Local dir / URL / GitHub / Git reference."),
        name: Optional[str] = typer.Option(None, "--name", help="Skill name override."),
        overwrite: bool = typer.Option(False, help="Replace an existing skill."),
    ) -> None:
        """Install a skill from a supported source."""
        result = install_skill(source, name=name, overwrite=overwrite)
        print(f"Installed {result.get('name', name or source)}")

    @app.command("remove")
    def remove_cmd(
        name: str = typer.Argument(..., help="Name of the personal skill to remove."),
    ) -> None:
        """Remove a personal skill by name."""
        ok = remove_skill(name)
        print("Removed." if ok else f"No personal skill named {name!r} found.")

    @app.command("show")
    def show_cmd(name: str = typer.Argument(..., help="Skill name.")) -> None:
        """Show a skill's full instructions."""
        from mindchan.skills import load_skill

        catalog = load_skill_catalog(None)
        entry = catalog.get(name)
        if entry is None:
            raise typer.Exit(f"Skill {name!r} not found.")
        text = load_skill(name)
        print(text)
