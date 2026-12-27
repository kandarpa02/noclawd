"""Noclawd configuration.

Precedence (highest first):
1. Explicit arguments
2. `.noclawd/config.json` in the working directory
3. Environment variables (MINDCHAN_BASE_URL, MINDCHAN_API_KEY, MINDCHAN_SKILLS_DIR, MINDCHAN_MCP_CONFIG_DIR, MINDCHAN_SYSTEM_PROMPT)
4. Defaults

The config file supports Claude-Code-style overrides such as:

    {
      "base_url": "https://api.openai.com/v1",
      "api_key": "sk-...",
      "model": "gpt-4o",
      "permission_mode": "auto",
      "workspace": "."
    }
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from mindchan.skills import personal_skills_dir
from mindchan.mcp import MCPManager

CONFIG_DIRNAME = ".noclawd"
CONFIG_FILENAME = "config.json"


def default_mcp_config_dir() -> Path:
    env = os.environ.get("MINDCHAN_MCP_CONFIG_DIR")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".mindchan"


def load(path: str | Path | None = None) -> "NoclawdConfig":
    """Load noclawd configuration from a JSON file or defaults."""
    return NoclawdConfig.load(path)


@dataclass
class NoclawdConfig:
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    workspace: str = "."
    session_id: str = "default"
    permission_mode: str = "auto"  # "auto" or "manual"
    medium_risk: str = "auto"  # "auto" | "manual"
    storage_path: Path = Path(f"{CONFIG_DIRNAME}/storage.sqlite3")
    skills_dir: Path | None = None  # None => mindchan default
    mcp_config_dir: Path | None = None  # None => default_mcp_config_dir()
    extra_instructions: str | None = None
    verbose: bool = False
    max_turns: int | None = None
    # Context compaction: max estimated context tokens before the SDK folds
    # older items into a summary. None => the SDK default (100_000) or the
    # MINDCHAN_CONTEXT_COMPACTION_THRESHOLD_TOKENS environment variable.
    compact_threshold: int | None = None
    # Custom system prompt text. None => the default noclawd instructions
    # are used unchanged. A non-empty string is used as the system prompt;
    # whether it replaces or is appended to the defaults is decided by
    # ``system_prompt_append``.
    system_prompt: str | None = None
    # When True and ``system_prompt`` is set, the custom text is appended to
    # (layered on top of) the default instructions. When False (default),
    # the custom text fully replaces the defaults.
    system_prompt_append: bool = False

    def __post_init__(self) -> None:
        if self.mcp_config_dir is None:
            self.mcp_config_dir = default_mcp_config_dir()
        else:
            self.mcp_config_dir = Path(self.mcp_config_dir).expanduser()
        if self.skills_dir is not None:
            self.skills_dir = Path(self.skills_dir).expanduser()
        if self.storage_path is not None:
            self.storage_path = Path(self.storage_path).expanduser()
        self.workspace = str(Path(self.workspace).expanduser())
        if self.base_url is None:
            self.base_url = os.getenv("MINDCHAN_BASE_URL")
        if self.api_key is None:
            self.api_key = os.getenv("MINDCHAN_API_KEY")
        if self.system_prompt is None:
            self.system_prompt = os.getenv("MINDCHAN_SYSTEM_PROMPT")
        if self.system_prompt is None:
            self.system_prompt = os.getenv("MINDCHAN_SYSTEM_PROMPT")

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path | None = None) -> "NoclawdConfig":
        cfg = cls()
        candidates: list[Path] = []
        if path is not None:
            candidates.append(Path(path).expanduser())
        else:
            candidates.append(Path.cwd() / CONFIG_DIRNAME / CONFIG_FILENAME)

        for candidate in candidates:
            if candidate.is_file():
                payload = json.loads(candidate.read_text(encoding="utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError(f"{candidate} must contain a JSON object")
                known = {
                    field.name: field
                    for field in __import__("dataclasses").fields(cls)
                }
                for key, value in payload.items():
                    if key in known:
                        setattr(cfg, key, value)
                break

        if cfg.skills_dir is not None:
            cfg.skills_dir = Path(cfg.skills_dir).expanduser()
        if cfg.storage_path is not None:
            cfg.storage_path = Path(cfg.storage_path).expanduser()
        if cfg.mcp_config_dir is not None:
            cfg.mcp_config_dir = Path(cfg.mcp_config_dir).expanduser()
        return cfg

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def skills_root(self) -> Path:
        return self.skills_dir or personal_skills_dir()

    def mcp_manager(self) -> MCPManager:
        return MCPManager(config_dir=str(self.mcp_config_dir))
