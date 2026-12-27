from __future__ import annotations

import asyncio

from noclawd.agent.config import NoclawdConfig
from noclawd.cli import runtime


def test_build_runtime_applies_overrides(monkeypatch):
    captured = {}

    class Client:
        pass

    def fake_build_client(cfg, interactive_approvals=True):
        captured["cfg"] = cfg
        captured["interactive"] = interactive_approvals
        return Client()

    monkeypatch.setattr(runtime, "build_client", fake_build_client)
    cfg = NoclawdConfig(model="old", permission_mode="auto")
    out = runtime.build_runtime(
        cfg,
        model="new",
        permission_mode="manual",
        system_prompt="custom",
        system_prompt_append=True,
    )
    assert out.model == "new"
    assert out.config.permission_mode == "manual"
    assert out.config.system_prompt == "custom"
    assert out.config.system_prompt_append is True
    assert captured["interactive"] is True


def test_runtime_aclose_calls_client_once():
    class Client:
        def __init__(self):
            self.closed = 0

        async def aclose(self):
            self.closed += 1

    client = Client()
    rt = runtime.Runtime(NoclawdConfig(), client, "model")
    asyncio.run(rt.aclose())
    assert client.closed == 1
