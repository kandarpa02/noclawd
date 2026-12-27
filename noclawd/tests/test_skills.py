from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

import noclawd.skills.catalog as catalog_module
from noclawd.agent.errors import NoclawdAgentError
from noclawd.skills.catalog import (
    SkillCatalog,
    install_skill,
    load_skill_catalog,
    remove_skill,
)


def test_skill_catalog_names_and_get():
    catalog = SkillCatalog(skills=[{"name": "alpha", "description": "A skill"}])
    assert catalog.names == ["alpha"]
    assert catalog.get("alpha")["description"] == "A skill"
    assert catalog.get("missing") is None


def test_skill_catalog_prompt_block():
    catalog = SkillCatalog(skills=[
        {"name": "alpha", "description": "A\nskill"},
        {"name": "beta", "description": ""},
    ])
    block = catalog.to_prompt_block()
    assert "## Available Skills" in block
    assert "- **alpha**: A skill" in block
    assert "- **beta**" in block


def test_load_skill_catalog(monkeypatch, tmp_path):
    class Catalog:
        def __init__(self, personal_dir=None):
            self.personal_dir = personal_dir

        def entries(self):
            return [SimpleNamespace(as_dict=lambda: {"name": "alpha"})]

    monkeypatch.setattr(catalog_module, "MindchanSkillCatalog", Catalog)
    monkeypatch.setattr(catalog_module, "personal_skills_dir", lambda: tmp_path / "personal")
    catalog = load_skill_catalog()
    assert catalog.names == ["alpha"]
    assert catalog.root == tmp_path / "personal"


def test_install_skill_delegates(monkeypatch):
    class Manager:
        def install(self, source, *, name=None, overwrite=False):
            return {"name": name or "alpha", "source": source, "overwrite": overwrite}

    monkeypatch.setattr(catalog_module, "SkillManager", Manager)
    result = install_skill("/tmp/skill", name="alpha", overwrite=True)
    assert result["name"] == "alpha"
    assert result["overwrite"] is True


def test_install_skill_wraps_errors(monkeypatch):
    class Manager:
        def install(self, *args, **kwargs):
            raise RuntimeError("bad source")

    monkeypatch.setattr(catalog_module, "SkillManager", Manager)
    with pytest.raises(NoclawdAgentError, match="skill install failed"):
        install_skill("bad")


def test_remove_skill_delegates(monkeypatch):
    class Manager:
        def remove(self, name):
            return name == "alpha"

    monkeypatch.setattr(catalog_module, "SkillManager", Manager)
    assert remove_skill("alpha") is True
    assert remove_skill("missing") is False
