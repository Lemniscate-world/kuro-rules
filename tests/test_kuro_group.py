"""Tests kuro_group — extraction messages, ingestion pending sqlite, signaux (hermétique)."""

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import kuro_group as kg  # noqa: E402

TARGET = "120363427300301948@g.us"


def _wa_msg(mid="ABC", text="Bonjour le groupe", jid=TARGET, from_me=False, ts=1767200000):
    return {
        "key": {"remoteJid": jid, "id": mid, "fromMe": from_me},
        "pushName": "Alice",
        "messageTimestamp": ts,
        "message": {"conversation": text},
    }


def test_extract_message_text_types():
    assert kg.extract_message_text({"conversation": " salut "}) == "salut"
    assert kg.extract_message_text({"extendedTextMessage": {"text": "long"}}) == "long"
    assert kg.extract_message_text({"imageMessage": {"caption": "legende"}}) == "legende"
    assert kg.extract_message_text({}) == ""
    assert kg.extract_message_text("pas un dict") == ""


def test_normalize_wa_message_filtre_cible_et_fromme():
    item = kg.normalize_wa_message(_wa_msg(), TARGET)
    assert item["id"] == "ABC" and item["text"] == "Bonjour le groupe"
    assert item["sender"] == "Alice" and item["chat"] == TARGET
    assert kg.normalize_wa_message(_wa_msg(jid="autre@g.us"), TARGET) is None
    assert kg.normalize_wa_message(_wa_msg(from_me=True), TARGET) is None
    assert kg.normalize_wa_message(_wa_msg(text=""), TARGET) is None


def test_extract_pending_from_sqlite(tmp_path):
    db = tmp_path / "state.sqlite"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE plugin_state_entries (plugin_id TEXT, namespace TEXT, "
                 "entry_key TEXT, value_json TEXT, created_at INTEGER, expires_at INTEGER)")
    record = {"id": "durable1", "payload": {"message": _wa_msg(mid="M1", text="Il y a un blocage client"),
                                            "receivedAt": 1767200000000}}
    record_other = {"id": "durable2", "payload": {"message": _wa_msg(mid="M2", jid="x@g.us")}}
    conn.execute("INSERT INTO plugin_state_entries VALUES (?,?,?,?,?,?)",
                 ("whatsapp", "inbound.v1.pending.abc", "durable1",
                  json.dumps(record), 1767200000000, 0))
    conn.execute("INSERT INTO plugin_state_entries VALUES (?,?,?,?,?,?)",
                 ("whatsapp", "inbound.v1.pending.abc", "durable2",
                  json.dumps(record_other), 1767200000000, 0))
    conn.execute("INSERT INTO plugin_state_entries VALUES (?,?,?,?,?,?)",
                 ("telegram", "telegram.message-cache", "k", "{}", 0, 0))
    conn.commit()
    conn.close()
    items = kg.extract_pending_from_db(db, TARGET)
    assert len(items) == 1 and items[0]["id"] == "M1"


def test_classify_signal():
    assert kg.classify_signal("On est bloqué sur le paiement client") == "blocage"
    assert kg.classify_signal("Le bug crash au démarrage") == "probleme"
    assert kg.classify_signal("Un prospect demande un essai gratuit") == "marche"
    assert kg.classify_signal("Prochaine étape demain : appeler Marc") == "action"
    assert kg.classify_signal("Bonjour") == ""


def test_sync_messages_idempotent_et_signaux(tmp_path):
    home = tmp_path / ".openclaw"
    db = home / "plugin-state" / "state.sqlite"
    db.parent.mkdir(parents=True)
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE plugin_state_entries (plugin_id TEXT, namespace TEXT, "
                 "entry_key TEXT, value_json TEXT, created_at INTEGER, expires_at INTEGER)")
    rec = {"payload": {"message": _wa_msg(mid="M1", text="Blocage : aucun client ne paie")}}
    conn.execute("INSERT INTO plugin_state_entries VALUES (?,?,?,?,?,?)",
                 ("whatsapp", "inbound.v1.pending.abc", "M1", json.dumps(rec), 0, 0))
    conn.commit()
    conn.close()
    msg_file = tmp_path / "messages.jsonl"
    sig_file = tmp_path / "signals.json"
    res = kg.sync_messages(openclaw_home=home, target_jid=TARGET,
                           messages_file=msg_file, signals_file=sig_file, today="2026-12-30")
    assert res["new"] == 1 and res["total"] == 1 and res["signals"] == 1
    sig = json.loads(sig_file.read_text(encoding="utf-8"))
    assert sig["last"]["kind"] == "blocage" and sig["messages_7d"] >= 0
    res2 = kg.sync_messages(openclaw_home=home, target_jid=TARGET,
                            messages_file=msg_file, signals_file=sig_file, today="2026-12-30")
    assert res2["new"] == 0 and res2["total"] == 1


def test_sync_dry_run_n_ecrit_rien(tmp_path):
    home = tmp_path / ".openclaw"
    msg_file = tmp_path / "messages.jsonl"
    sig_file = tmp_path / "signals.json"
    res = kg.sync_messages(openclaw_home=home, target_jid=TARGET,
                           messages_file=msg_file, signals_file=sig_file, dry_run=True)
    assert res["new"] == 0 and not msg_file.exists() and not sig_file.exists()


def test_session_messages_transcript(tmp_path):
    home = tmp_path / ".openclaw"
    sess_dir = home / "agents" / "blasphemy" / "sessions"
    sess_dir.mkdir(parents=True)
    transcript = sess_dir / "s1.jsonl"
    transcript.write_text("\n".join([
        json.dumps({"timestamp": "2026-12-29T10:00:00Z",
                    "message": {"role": "user", "content": "[lun. 29/12] Alice: il faut un client"}}),
        json.dumps({"timestamp": "2026-12-29T10:01:00Z",
                    "message": {"role": "assistant", "content": "ok"}}),
    ]) + "\n", encoding="utf-8")
    (sess_dir / "sessions.json").write_text(json.dumps({
        "agent:blasphemy:whatsapp:group:" + TARGET: {
            "groupId": TARGET, "sessionId": "s1", "sessionFile": str(transcript)},
    }), encoding="utf-8")
    items = kg.extract_session_messages(home, TARGET)
    assert len(items) == 1 and "client" in items[0]["text"]
