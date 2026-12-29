"""Tests kuro_powerd — logique pure du gestionnaire d'energie serveur (sans sysfs reel)."""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kuro_powerd as kp  # noqa: E402

TZ = ZoneInfo("Europe/Paris")


def _cfg(**overrides):
    cfg = dict(kp.DEFAULTS)
    cfg.update({k: str(v) for k, v in overrides.items()})
    return cfg


def _now(hour, minute, day=30):
    return datetime(2026, 12, day, hour, minute, tzinfo=TZ)


# ------------------------------------------------------------------ config / parsing


def test_load_config_defaults_and_overrides(tmp_path):
    cfg = kp.load_config(tmp_path / "absent.conf")
    assert cfg["NIGHT_START"] == "00:00"
    assert cfg["NIGHT_END"] == "06:45"
    path = tmp_path / "kuro-power.conf"
    path.write_text("# comment\nNIGHT_START=01:30\nCPU_CAP_KHZ=1600000\nSLEEP_ENABLED=0\n")
    cfg = kp.load_config(path)
    assert cfg["NIGHT_START"] == "01:30"
    assert cfg["CPU_CAP_KHZ"] == "1600000"
    assert kp.cfg_bool(cfg, "SLEEP_ENABLED") is False
    assert kp.cfg_int(cfg, "CPU_CAP_KHZ") == 1600000


def test_parse_hhmm():
    assert kp.parse_hhmm("06:45") == kp.dtime(6, 45)
    with pytest.raises(ValueError):
        kp.parse_hhmm("bad")


# ------------------------------------------------------------------ fenetre nocturne


def test_night_window_simple():
    start, end = kp.dtime(0, 0), kp.dtime(6, 45)
    assert kp.night_window_for(_now(0, 0), start, end) == (_now(0, 0), _now(6, 45))
    assert kp.night_window_for(_now(3, 30), start, end) == (_now(0, 0), _now(6, 45))
    assert kp.night_window_for(_now(6, 45), start, end) is None
    assert kp.night_window_for(_now(12, 0), start, end) is None
    assert kp.night_window_for(_now(23, 59), start, end) is None
    assert kp.night_window_for(_now(0, 0), kp.dtime(0, 0), kp.dtime(0, 0)) is None


def test_night_window_wraps_midnight():
    start, end = kp.dtime(23, 30), kp.dtime(6, 45)
    w = kp.night_window_for(_now(23, 45), start, end)
    assert w == (_now(23, 30), _now(6, 45, day=31))
    w = kp.night_window_for(_now(2, 0), start, end)
    assert w == (_now(23, 30, day=29), _now(6, 45))
    assert kp.night_window_for(_now(15, 0), start, end) is None


# ------------------------------------------------------------------ decision de sommeil


def _window(hour=0):
    return (_now(hour, 0), _now(6, 45))


def test_plan_outside_night_stays_awake():
    plan = kp.compute_plan(_now(12, 0), None, [], None, _cfg())
    assert plan.action == "stay_awake"
    assert plan.reason == "outside-night"


def test_plan_sleeps_until_event_prep():
    events = [("Memory Dreaming Promotion", _now(4, 0))]
    plan = kp.compute_plan(_now(0, 5), _window(), events, None, _cfg())
    assert plan.action == "sleep"
    assert plan.sleep_until == _now(3, 55)
    assert plan.reason == "event:Memory Dreaming Promotion"


def test_plan_no_event_sleeps_until_night_end():
    plan = kp.compute_plan(_now(1, 0), _window(), [], None, _cfg())
    assert plan.action == "sleep"
    assert plan.sleep_until == _now(6, 45)
    assert plan.reason == "night-end"


def test_plan_ignores_morning_event_after_window():
    events = [("leads-radar-daily", _now(7, 0))]
    plan = kp.compute_plan(_now(1, 0), _window(), events, None, _cfg())
    assert plan.action == "sleep"
    assert plan.sleep_until == _now(6, 45)


def test_plan_event_imminent_keeps_awake_with_grace():
    events = [("Memory Dreaming Promotion", _now(4, 0))]
    plan = kp.compute_plan(_now(3, 56), _window(), events, None, _cfg())
    assert plan.action == "stay_awake"
    assert plan.reason.startswith("event-imminent:")
    assert plan.hold_until == _now(4, 10)


def test_plan_respects_hold_until_then_resleeps():
    events = [("Memory Dreaming Promotion", _now(4, 0, day=31))]
    cfg = _cfg()
    holding = kp.compute_plan(_now(4, 5), _window(), events, _now(4, 10), cfg)
    assert holding.action == "stay_awake"
    assert holding.reason == "event-grace"
    after = kp.compute_plan(_now(4, 11), _window(), events, None, cfg)
    assert after.action == "sleep"
    assert after.sleep_until == _now(6, 45)


def test_plan_too_short_before_night_end_stays_awake():
    cfg = _cfg(MIN_SLEEP_MINUTES="20")
    plan = kp.compute_plan(_now(6, 30), _window(), [], None, cfg)
    assert plan.action == "stay_awake"
    assert plan.reason == "too-short"


def test_plan_sleep_disabled():
    plan = kp.compute_plan(_now(1, 0), _window(), [], None, _cfg(SLEEP_ENABLED=0))
    assert plan.action == "stay_awake"
    assert plan.reason == "sleep-disabled"


# ------------------------------------------------------------------ OpenClaw events


def test_parse_openclaw_jobs_filters_heartbeat_disabled_past():
    tz = TZ
    now = _now(1, 0)
    payload = {
        "jobs": [
            {
                "name": "heartbeat-main",
                "declarationKey": "heartbeat:main",
                "enabled": True,
                "payload": {"kind": "heartbeat"},
                "state": {"nextRunAtMs": int(_now(1, 30).timestamp() * 1000)},
            },
            {
                "name": "Memory Dreaming Promotion",
                "declarationKey": "memory-core:memory-dreaming-promotion",
                "enabled": True,
                "payload": {"kind": "agentTurn"},
                "state": {"nextRunAtMs": int(_now(4, 0).timestamp() * 1000)},
            },
            {
                "name": "disabled-job",
                "enabled": False,
                "state": {"nextRunAtMs": int(_now(5, 0).timestamp() * 1000)},
            },
            {
                "name": "past-job",
                "enabled": True,
                "state": {"nextRunAtMs": int(_now(0, 30).timestamp() * 1000)},
            },
            {
                "name": "leads-radar-daily",
                "enabled": True,
                "payload": {"kind": "agentTurn"},
                "state": {"nextRunAtMs": int(_now(7, 0).timestamp() * 1000)},
            },
        ]
    }
    events = kp.parse_openclaw_jobs(payload, tz, now)
    assert [name for name, _dt in events] == ["Memory Dreaming Promotion", "leads-radar-daily"]
    assert events[0][1] == _now(4, 0)
    assert kp.parse_openclaw_jobs({"jobs": "bad"}, tz, now) == []
    assert kp.parse_openclaw_jobs(None, tz, now) == []


def test_fallback_events_next_occurrence():
    now = _now(5, 0)
    events = kp.fallback_events(_cfg(WAKE_FALLBACK_TIMES="04:00, 06:00, bad"), TZ, now)
    assert [name for name, _dt in events] == ["fallback-06:00", "fallback-04:00"]
    assert events[0][1] == _now(6, 0)
    assert events[1][1] == _now(4, 0, day=31)


def test_build_openclaw_cmd_root_uses_runuser():
    cfg = _cfg(OPENCLAW_USER="gad", OPENCLAW_HOME="/home/gad", OPENCLAW_BIN="/home/gad/x/openclaw")
    cmd_root = kp.build_openclaw_cmd(cfg, euid=0)
    assert cmd_root[:4] == ["runuser", "-u", "gad", "--"]
    assert cmd_root[-3:] == ["cron", "list", "--json"]
    assert any(part == "HOME=/home/gad" for part in cmd_root)
    cmd_user = kp.build_openclaw_cmd(cfg, euid=1000)
    assert cmd_user == ["/home/gad/x/openclaw", "cron", "list", "--json"]


def test_parse_json_from_output_tolerates_noise():
    data = {"jobs": [{"name": "x"}]}
    text = "warning something\n" + json.dumps(data) + "\n"
    assert kp.parse_json_from_output(text) == data
    with pytest.raises(ValueError):
        kp.parse_json_from_output("no json")


# ------------------------------------------------------------------ CPU / RAPL / systemes


def test_compute_busy_pct():
    assert kp.compute_busy_pct((0, 0), (100, 100)) == 0.0
    assert kp.compute_busy_pct((0, 0), (100, 0)) == 100.0
    assert kp.compute_busy_pct((100, 50), (100, 60)) == 0.0
    assert kp.compute_busy_pct((0, 0), (100, 25)) == 75.0


def test_cpu_controller_hysteresis():
    logger = logging.getLogger("test-power")
    ctrl = kp.CpuController(_cfg(), logger)
    # Aucun sysfs sur la machine de test : decide() reste testable.
    assert ctrl.decide(now=1000.0, load1=0.2, busy_pct=5.0) == "cap"
    assert ctrl.decide(now=1001.0, load1=3.0, busy_pct=10.0) == "boost"
    assert ctrl.decide(now=1010.0, load1=0.1, busy_pct=1.0) == "boost"  # hold 45s
    assert ctrl.decide(now=1047.0, load1=0.1, busy_pct=1.0) == "cap"


def test_rapl_reader_watts(tmp_path):
    f = tmp_path / "energy_uj"
    f.write_text("1000000\n")
    reader = kp.RaplReader(str(f))
    assert reader.sample(now=100.0) is None  # premiere mesure = reference
    f.write_text("21000000\n")
    w = reader.sample(now=110.0)  # 20 J en 10 s = 2 W
    assert w == pytest.approx(2.0)
    reader.reset()
    assert reader.sample(now=200.0) is None


def test_wakealarm_write_and_clear(tmp_path):
    f = tmp_path / "wakealarm"
    assert kp.set_wakealarm(str(f), 1800000000) is True
    assert f.read_text().strip() == "1800000000"
    kp.clear_wakealarm(str(f))
    assert f.read_text().strip() == "0"
    # fichier dans un dossier absent -> echec propre
    assert kp.set_wakealarm(str(tmp_path / "nope" / "wakealarm"), 1800000000) is False


def test_inhibit_file(tmp_path):
    inh = tmp_path / "inhibit"
    cfg = _cfg(INHIBIT_FILE=str(inh))
    assert kp.get_inhibit_until(cfg, now=1000.0) is None
    inh.write_text("1200\n")
    assert kp.get_inhibit_until(cfg, now=1000.0) == 1200.0
    assert kp.get_inhibit_until(cfg, now=1200.0) is None


def test_perform_suspend_wake_too_soon(tmp_path):
    cfg = _cfg(POWER_STATE_PATH=str(tmp_path / "power_state"), WAKEALARM_PATH=str(tmp_path / "wa"))
    (tmp_path / "power_state").write_text("freeze mem disk\n")
    res = kp.perform_suspend(1_000_000.0, cfg)
    assert res["ok"] is False
    assert res["error"] in {"wake_too_soon", "suspend_unsupported", "wakealarm_failed"}


def test_parse_who_u_and_idle_filter(monkeypatch):
    text = (
        "gad      pts/0        2026-12-29 23:35 .        114162 (192.168.1.64)\n"
        "gad      pts/1        2026-12-29 23:10 00:04    114163 (192.168.1.64)\n"
        "gad      tty1         2026-12-29 20:39 01:54    78224\n"
        "gad      pts/2        2026-12-29 18:00 old      99999 (192.168.1.64)\n"
    )
    sessions = kp.parse_who_u(text)
    assert len(sessions) == 4
    assert [s["idle_minutes"] for s in sessions] == [0, 4, 114, 1440]
    assert sessions[0]["tty"] == "pts/0"
    assert kp.parse_who_idle_minutes(".") == 0
    assert kp.parse_who_idle_minutes("old") == 1440
    assert kp.parse_who_idle_minutes("bad") is None

    class _Proc:
        stdout = text

    monkeypatch.setattr(kp.subprocess, "run", lambda *a, **k: _Proc())
    assert len(kp.list_who_sessions()) == 4
    assert len(kp.list_who_sessions(15)) == 2  # pts/0 + pts/1 seulement
    assert len(kp.list_who_sessions(5)) == 2
    assert len(kp.list_who_sessions(4)) == 1  # pts/0 seulement


def test_evdev_parsing_key_activity():
    import struct as _struct

    press = _struct.pack("llHHi", 0, 0, 1, 57, 1)
    release = _struct.pack("llHHi", 0, 0, 1, 57, 0)
    move = _struct.pack("llHHi", 0, 0, 2, 0, 5)
    assert kp.parse_input_event(press) == (1, 57, 1)
    assert kp.is_key_activity(kp.parse_input_event(press)) is True
    assert kp.is_key_activity(kp.parse_input_event(release)) is False
    assert kp.is_key_activity(kp.parse_input_event(move)) is False
    assert kp.is_key_activity(None) is False
    assert kp.parse_input_event(b"short") is None


def test_find_keyboard_devices_glob(tmp_path):
    (tmp_path / "platform-i8042-event-kbd").write_text("")
    (tmp_path / "platform-i8042-event-mouse").write_text("")
    found = kp.find_keyboard_devices(str(tmp_path / "*-event-kbd"))
    assert found == [(tmp_path / "platform-i8042-event-kbd").resolve()]
    assert kp.find_keyboard_devices(str(tmp_path / "aucun-*")) == []


def test_apply_base_absent_sysfs_is_safe(tmp_path):
    cfg = _cfg(
        BACKLIGHT_DEVICE="device-qui-nexiste-pas",
        GPU_SWITCH=str(tmp_path / "pas-de-bbswitch"),
    )
    result = kp.apply_base(cfg, dry_run=True)
    assert result["backlight"] == "absent"
    assert result["gpu"] == "absent"
    assert isinstance(result["epp_power_written"], int)


def test_plan_scenario_standard_night():
    """Scenario reel : 00:05 -> dodo; 03:56 -> reveil pour job; 04:11 -> dodo; 06:45 -> fin."""
    cfg = _cfg()
    events_midnight = [("Memory Dreaming Promotion", _now(4, 0))]
    p0 = kp.compute_plan(_now(0, 5), _window(), events_midnight, None, cfg)
    assert (p0.action, p0.sleep_until) == ("sleep", _now(3, 55))
    p1 = kp.compute_plan(_now(3, 55), _window(), events_midnight, None, cfg)
    assert p1.action == "stay_awake" and p1.hold_until == _now(4, 10)
    events_after = [("Memory Dreaming Promotion", _now(4, 0, day=31))]
    p2 = kp.compute_plan(_now(4, 11), _window(), events_after, None, cfg)
    assert (p2.action, p2.sleep_until) == ("sleep", _now(6, 45))
    p3 = kp.compute_plan(_now(6, 45), None, events_after, None, cfg)
    assert p3.action == "stay_awake"
