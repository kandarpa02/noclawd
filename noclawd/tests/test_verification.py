from __future__ import annotations

import json
import subprocess
from pathlib import Path

from noclawd.agent import verification


def test_detect_test_command_npm(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"test": "jest"}}))
    assert verification._detect_test_command(tmp_path) == "npm test"


def test_detect_test_command_npm_no_script(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {}}))
    assert verification._detect_test_command(tmp_path) == "npm test --if-present"


def test_detect_test_command_cargo(tmp_path):
    (tmp_path / "Cargo.toml").write_text("[package]")
    assert verification._detect_test_command(tmp_path) == "cargo test"


def test_detect_test_command_python(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]")
    assert verification._detect_test_command(tmp_path) == "pytest"


def test_detect_test_command_unknown(tmp_path):
    assert verification._detect_test_command(tmp_path) is None


def test_run_truncates_and_captures_output(monkeypatch, tmp_path):
    proc = subprocess.CompletedProcess(["pytest"], 0, stdout="ok" * 1000, stderr="")
    monkeypatch.setattr(verification.subprocess, "run", lambda *a, **k: proc)
    code, out = verification._run("pytest", tmp_path)
    assert code == 0
    assert len(out) <= verification._MAX_OUTPUT_CHARS + len("... [truncated]")


def test_run_timeout(monkeypatch, tmp_path):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("pytest", 120)

    monkeypatch.setattr(verification.subprocess, "run", timeout)
    code, out = verification._run("pytest", tmp_path)
    assert code == 124
    assert "timeout" in out


def test_run_os_error(monkeypatch, tmp_path):
    monkeypatch.setattr(
        verification.subprocess,
        "run",
        lambda *a, **k: (_ for _ in ()).throw(OSError("missing")),
    )
    code, out = verification._run("pytest", tmp_path)
    assert code == 125
    assert "missing" in out


def test_git_context_not_repo(tmp_path):
    ctx = verification.git_context(tmp_path)
    assert ctx["branch"] == ""
    assert ctx["status"] == ""
    assert ctx["diff_stat"] == ""


def test_verification_report_success(tmp_path):
    report = verification.VerificationReport(workspace=str(tmp_path), steps=["git: clean"])
    assert report.ok
    assert "All gates passed" in report.summary()


def test_verification_report_failure(tmp_path):
    report = verification.VerificationReport(
        workspace=str(tmp_path),
        steps=["git: clean"],
        failures=["tests failed (exit 1, pytest): bad"],
    )
    assert not report.ok
    assert "Failures:" in report.summary()


def test_run_verification_gates_pytest_no_tests(monkeypatch, tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]")
    monkeypatch.setattr(verification, "git_context", lambda ws: {
        "branch": "main", "status": "", "diff_stat": ""
    })
    monkeypatch.setattr(verification, "_run", lambda command, cwd, timeout=120: (5, ""))
    report = verification.run_verification_gates(tmp_path)
    assert report.ok
    assert any("no tests collected" in step for step in report.steps)


def test_run_verification_gates_test_failure(monkeypatch, tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]")
    monkeypatch.setattr(verification, "git_context", lambda ws: {
        "branch": "main", "status": "M x", "diff_stat": "1 file"
    })
    monkeypatch.setattr(verification, "_run", lambda command, cwd, timeout=120: (1, "assert failed"))
    report = verification.run_verification_gates(tmp_path)
    assert not report.ok
    assert report.failures
