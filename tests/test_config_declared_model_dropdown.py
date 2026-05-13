"""Regression tests for config-only WebUI model picker behavior."""

from __future__ import annotations

import importlib
import json
import sys
import types
import urllib.request


def _install_fake_hermes_cli(monkeypatch):
    hermes_cli = types.ModuleType("hermes_cli")
    models = types.ModuleType("hermes_cli.models")
    auth = types.ModuleType("hermes_cli.auth")

    def _provider_model_ids(provider):  # pragma: no cover - should not run
        raise AssertionError(f"provider_model_ids({provider!r}) should not be called")

    def _list_available_providers():  # pragma: no cover - should not run
        raise AssertionError("list_available_providers() should not be called")

    def _get_auth_status(provider):  # pragma: no cover - should not run
        raise AssertionError(f"get_auth_status({provider!r}) should not be called")

    setattr(models, "provider_model_ids", _provider_model_ids)
    setattr(models, "list_available_providers", _list_available_providers)
    setattr(auth, "get_auth_status", _get_auth_status)
    setattr(hermes_cli, "models", models)
    setattr(hermes_cli, "auth", auth)
    monkeypatch.setitem(sys.modules, "hermes_cli", hermes_cli)
    monkeypatch.setitem(sys.modules, "hermes_cli.models", models)
    monkeypatch.setitem(sys.modules, "hermes_cli.auth", auth)


def test_api_models_returns_config_declared_models_without_remote_fetch(monkeypatch, tmp_path):
    monkeypatch.delenv("HERMES_WEBUI_ENABLE_REMOTE_MODEL_CATALOG", raising=False)
    monkeypatch.setenv("HERMES_WEBUI_STATE_DIR", str(tmp_path / "webui"))
    _install_fake_hermes_cli(monkeypatch)

    def _urlopen(*args, **kwargs):  # pragma: no cover - should not run
        raise AssertionError("urllib.request.urlopen should not be called")

    monkeypatch.setattr(urllib.request, "urlopen", _urlopen)

    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
model:
  provider: nexus_codex
  default: gpt-5.5
providers:
  nexus_codex:
    base_url: https://example.invalid/v1
    api_key: test-key
    api_mode: openai
    models:
      - gpt-5.5
      - gpt-5.4
  nexus_claude:
    base_url: https://example.invalid/claude
    api_key: test-key
    api_mode: anthropic
    models:
      - claude-opus-4-6
      - claude-opus-4-7
""".strip(),
        encoding="utf-8",
    )
    monkeypatch.setenv("HERMES_CONFIG_PATH", str(config_path))

    import api.config as config

    config = importlib.reload(config)
    payload = config.get_available_models()

    assert payload["active_provider"] == "nexus_codex"
    assert payload["default_model"] == "gpt-5.5"
    groups = payload["groups"]
    assert [g["provider_id"] for g in groups] == ["nexus_codex", "nexus_claude"]
    assert [[m["id"] for m in g["models"]] for g in groups] == [
        ["gpt-5.5", "gpt-5.4"],
        ["claude-opus-4-6", "claude-opus-4-7"],
    ]

    # Ensure the result is serializable in the exact shape returned by /api/models.
    json.dumps(payload)
