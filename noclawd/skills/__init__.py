"""Skill catalog utilities for Noclawd.

Noclawd exposes the Mindchan skill system (bundled + personal skills under
``~/.mindchan/skills``) plus install/remove from the CLI.
"""

from .catalog import (
    SkillCatalog,
    install_skill,
    load_skill_catalog,
    remove_skill,
)

__all__ = [
    "SkillCatalog",
    "load_skill_catalog",
    "install_skill",
    "remove_skill",
]
