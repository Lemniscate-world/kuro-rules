"""Tests kuro_bot — fail-closed R111 (allowlists obligatoires)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import kuro_bot as kb  # noqa: E402


def test_is_message_allowed_fail_closed():
    assert kb.is_message_allowed("1", "2", {"1"}, {"2"}) is True
    assert kb.is_message_allowed("1", "2", set(), {"2"}) is False
    assert kb.is_message_allowed("1", "2", {"1"}, set()) is False
    assert kb.is_message_allowed("1", "2", {"9"}, {"2"}) is False
    assert kb.is_message_allowed("1", "2", {"1"}, {"9"}) is False


def test_run_bot_refuse_sans_allowlists(monkeypatch, capsys):
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "fake-token")
    monkeypatch.setattr(kb, "ALLOWED_CHANNELS", set())
    monkeypatch.setattr(kb, "ALLOWED_USERS", {"123"})
    assert kb.run_bot() == 2
    assert "ALLOWED_CHANNEL_IDS" in capsys.readouterr().out
    monkeypatch.setattr(kb, "ALLOWED_CHANNELS", {"456"})
    monkeypatch.setattr(kb, "ALLOWED_USERS", set())
    assert kb.run_bot() == 2
