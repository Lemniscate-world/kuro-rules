"""Tests kuro_whatsapp_relay — formatage payload Discord -> messages WhatsApp."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kuro_whatsapp_relay as relay  # noqa: E402


def test_format_content_and_username():
    chunks = relay.format_discord_payload(
        {"username": "Kuro", "content": "Hello WhatsApp", "embeds": []}
    )
    assert chunks == ["Hello WhatsApp"]


def test_format_embed_title_description_fields_footer():
    payload = {
        "embeds": [
            {
                "title": "Rapport hebdo",
                "url": "https://example.test/r",
                "description": "Resume de la semaine",
                "fields": [
                    {"name": "Posts", "value": "5"},
                    {"name": "", "value": "orphelin"},
                ],
                "footer": {"text": "Kuro Bot"},
            }
        ]
    }
    chunks = relay.format_discord_payload(payload)
    assert len(chunks) == 1
    text = chunks[0]
    assert "*Rapport hebdo*" in text
    assert "Resume de la semaine" in text
    assert "• Posts: 5" in text
    assert "• orphelin" in text
    assert "https://example.test/r" in text
    assert "Kuro Bot" in text


def test_format_multiple_embeds_and_username_prefix():
    payload = {
        "username": "Veille",
        "content": "Intro",
        "embeds": [{"title": "A", "description": "un"}, {"title": "B", "description": "deux"}],
    }
    chunks = relay.format_discord_payload(payload)
    assert chunks[0].startswith("[Veille]\n\nIntro")
    assert "*A*" in chunks[0] and "*B*" in chunks[0]


def test_chunk_text_splits_long_messages():
    line = "x" * 120 + "\n"
    text = line * 10  # 1210 chars
    chunks = relay.chunk_text(text, max_chars=300)
    assert len(chunks) >= 4
    assert all(len(c) <= 300 for c in chunks)
    assert "".join(chunks).replace("\n", "") == text.replace("\n", "")


def test_format_empty_payloads():
    assert relay.format_discord_payload({}) == []
    assert relay.format_discord_payload({"content": "  "}) == []
    assert relay.format_discord_payload(None) == []
    assert relay.format_discord_payload("", max_chars=100) == []
    assert relay.format_discord_payload("plain text") == ["plain text"]
