"""Tests kuro_kpi — rendu KPI, planning d'envoi, exécution sans réseau."""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

import kuro_kpi as kk  # noqa: E402


def _payload():
    return {
        "generated_at": "2026-12-30T09:00:00+01:00",
        "finance": {"cash": 0.0, "mrr": 0.0, "burn": 3.33, "runway_months": 0.0},
        "execution": {"velocity": 0.11, "lead_time": 89.5,
                      "ci": {"total": 58, "failures": 1}},
        "okr": [{"label": "Signaux clients", "target": 3, "current": 0.0, "hit": False}],
        "pipeline": {"total": 2, "signals_7d": 0},
        "blockers": {
            "active": {"id": "S-001", "project": "OpenQuant", "blocker": "Pas de client",
                       "done_when": "1 test payant", "age_days": 3},
            "queue": [{"id": "S-002", "project": "Epure", "blocker": "Pas de client payant"}],
            "by_project": {"OpenQuant": {}, "Epure": {}}, "done_count": 0, "total": 2,
        },
        "group": {"messages_7d": 4, "total": 9, "signals_total": 2,
                  "last_signal": {"text": "Un client demande une démo"}},
    }


def test_render_kpi_contient_les_kpis_et_le_verrou():
    text = kk.render_kpi(_payload(), now=datetime(2026, 12, 30, 9, 0))
    assert "KPI lambda-Section — 2026-12-30" in text
    assert "MRR 0$" in text and "CI 57/58 vert" in text
    assert "[S-001] OpenQuant" in text and "Preuve attendue : 1 test payant" in text
    assert "File : [S-002] Epure" in text
    assert "Groupe startup : 4 message(s) 7j" in text
    assert "Signaux clients : 0/3" in text


def test_render_kpi_sans_blockers_ne_plante_pas():
    text = kk.render_kpi({"generated_at": "2026-12-30T09:00:00+01:00"}, now=datetime(2026, 12, 30, 9))
    assert "KPI lambda-Section" in text and "indisponible" not in text


def test_should_send_respecte_jour_heure_et_etat():
    cfg = {"enabled": True, "days": [1, 4], "min_hour": 8}
    wed = datetime(2026, 12, 30, 9, 0)   # mercredi -> non
    mon = datetime(2026, 12, 28, 9, 0)   # lundi -> oui
    mon_early = datetime(2026, 12, 28, 7, 0)
    assert kk.should_send(wed, cfg, {}) is False
    assert kk.should_send(mon, cfg, {}) is True
    assert kk.should_send(mon_early, cfg, {}) is False
    assert kk.should_send(mon, cfg, {"last_sent_date": "2026-12-28"}) is False
    assert kk.should_send(mon, {"enabled": False, "days": [1]}, {}) is False


def test_send_via_openclaw_utilise_node_et_echappe_le_shell(monkeypatch):
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(args, 0, "ok", "")

    monkeypatch.setattr(kk, "_find_openclaw_command", lambda: (["node", "openclaw.mjs"], ""))
    ok, detail = kk.send_via_openclaw("hello\nworld", "123@g.us", runner=fake_run)
    assert ok is True and "ok" in detail
    assert captured["args"][:4] == ["node", "openclaw.mjs", "message", "send"]
    assert "--target" in captured["args"] and "123@g.us" in captured["args"]
    assert "hello\nworld" in captured["args"]
    assert captured["kwargs"].get("shell") is None


def test_run_send_planifie_puis_persiste(tmp_path, monkeypatch):
    cfg = tmp_path / "group_kpi.local.json"
    state = tmp_path / "state.json"
    cfg.write_text(json.dumps({"enabled": True, "target": "123@g.us", "days": [1],
                               "min_hour": 8}), encoding="utf-8")
    calls = {"n": 0}

    def fake_runner(args, **kwargs):
        calls["n"] += 1
        return subprocess.CompletedProcess(args, 0, "sent", "")

    def fake_text(now):
        return "KPI test"

    monkeypatch.setattr(kk, "_find_openclaw_command", lambda: (["node", "openclaw.mjs"], ""))
    res = kk.run_send(now=datetime(2026, 12, 28, 9, 0), config_path=cfg,
                      state_path=state, runner=fake_runner, text_builder=fake_text)
    assert res["sent"] is True and calls["n"] == 1
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert saved["last_sent_date"] == "2026-12-28"
    res2 = kk.run_send(now=datetime(2026, 12, 28, 10, 0), config_path=cfg,
                       state_path=state, runner=fake_runner, text_builder=fake_text)
    assert res2["sent"] is False and calls["n"] == 1


def test_run_send_echec_ne_marque_pas_envoye(tmp_path, monkeypatch):
    cfg = tmp_path / "group_kpi.local.json"
    state = tmp_path / "state.json"
    cfg.write_text(json.dumps({"enabled": True, "target": "123@g.us"}), encoding="utf-8")

    def ko_runner(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "gateway unreachable")

    monkeypatch.setattr(kk, "_find_openclaw_command", lambda: (["node", "openclaw.mjs"], ""))
    res = kk.run_send(now=datetime(2026, 12, 28, 9, 0), config_path=cfg,
                      state_path=state, runner=ko_runner, text_builder=lambda now: "KPI")
    assert res["sent"] is False
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert "last_sent_date" not in saved and saved["last_ok"] is False


def test_run_send_sans_config_est_noop(tmp_path):
    res = kk.run_send(now=datetime(2026, 12, 28, 9, 0), config_path=tmp_path / "absent.json",
                      state_path=tmp_path / "s.json")
    assert res["sent"] is False and res["reason"] == "config absente"
