from __future__ import annotations

from typer.testing import CliRunner

from noclawd.cli.main import app


runner = CliRunner()


def test_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "noclawd" in result.stdout


def test_version():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "noclawd v" in result.stdout


def test_config(monkeypatch, tmp_path):
    config = tmp_path / "config.json"
    config.write_text(
        '{"model":"test-model","permission_mode":"manual","workspace":"."}'
    )
    result = runner.invoke(app, ["--config", str(config), "config"])
    assert result.exit_code == 0
    assert '"model": "test-model"' in result.stdout
    assert '"permission_mode": "manual"' in result.stdout


def test_git_diff_no_changes(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["git", "diff"])
    assert result.exit_code != 0
