"""Skill catalog: list, load, and install skills via the Mindchan SDK.

All operations are delegated to ``mindchan.skills`` so behavior stays in
lock-step with the SDK.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mindchan.skills import (
    SkillManager,
    SkillCatalog as MindchanSkillCatalog,
    personal_skills_dir,
)
from noclawd.agent.errors import NoclawdAgentError


@dataclass
class SkillCatalog:
    """Snapshot of available skills."""

    skills: list[dict[str, Any]] = field(default_factory=list)
    root: Path = field(default_factory=personal_skills_dir)

    @property
    def names(self) -> list[str]:
        return [s.get("name", "") for s in self.skills]

    def get(self, name: str) -> dict[str, Any] | None:
        for s in self.skills:
            if s.get("name") == name:
                return s
        return None

    def to_prompt_block(self) -> str:
        """Render skills as a compact markdown catalog for system prompts."""
        if not self.skills:
            return ""
        lines = ["## Available Skills"]
        for s in self.skills:
            name = s.get("name", "?")
            desc = s.get("description", "").strip().replace("\n", " ")
            lines.append(f"- **{name}**: {desc}" if desc else f"- **{name}**")
        return "\n".join(lines)


def load_skill_catalog(config: Any | None = None) -> SkillCatalog:
    """Load the current skill catalog.

    Parameters
    ----------
    config:
        Optional ``NoclawdConfig``. If given and it points at a custom
        ``skills_dir``, that directory becomes the catalog root; otherwise
        the personal skills directory is used.
    """
    root = personal_skills_dir()
    if config is not None:
        skills_dir = getattr(config, "skills_dir", None)
        if skills_dir:
            root = Path(skills_dir)
    raw_catalog = MindchanSkillCatalog(personal_dir=root)
    raw = [entry.as_dict() for entry in raw_catalog.entries()]
    return SkillCatalog(skills=raw, root=root)


def install_skill(
    source: str,
    *,
    name: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Install a skill from a local dir / URL / GitHub / Git reference."""
    manager = SkillManager()
    try:
        result = manager.install(source, name=name, overwrite=overwrite)
        return result if isinstance(result, dict) else {"result": result}
    except Exception as exc:  # noqa: BLE001
        raise NoclawdAgentError(f"skill install failed: {exc}") from exc


def remove_skill(name: str) -> bool:
    """Remove a personal skill by name."""
    manager = SkillManager()
    return bool(manager.remove(name))
