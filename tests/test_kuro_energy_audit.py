"""Tests kuro_energy_audit — parsing journal kuro-power + constats (sans serveur)."""

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kuro_energy_audit as kea  # noqa: E402

SAMPLE_LOG = """\
2026-12-30 03:10:07,469 INFO SLEEP_START wake_at=2026-12-30T05:45:00+00:00 in_s=9293
2026-12-30 05:45:00,688 INFO SLEEP_END slept_s=9293 suspended_s=9291 rc=0
2026-12-30 06:00:00,000 INFO METRICS load1=0.29 busy=2.2% rapl=1.00W cpu=cap gpu=OFF bl=0 action=stay_awake reason=outside-night
2026-12-30 06:01:00,000 WARNING SLEEP_FAIL rc=1 slept_s=0 suspended_s=0 err=boom
2026-12-30 06:02:00,000 INFO SLEEP_START wake_at=2026-12-30T08:48:40+00:00 in_s=10000
2026-12-30 06:03:00,000 INFO SLEEP_END slept_s=59 suspended_s=58 rc=0
2026-12-30 06:04:00,000 INFO SCREEN_WAKE key_code=36 minutes=5 brightness=4882
2026-12-30 06:05:00,000 INFO METRICS load1=1.5 busy=25.0% rapl=3.00W cpu=boost gpu=OFF bl=0 action=stay_awake reason=outside-night
"""


def _probes(**overrides):
    probes = {
        "status": {},
        "status_present": True,
        "log_readable": True,
        "daemon_active": True,
        "tlp_active": True,
        "backlight": 0,
        "screen_on": False,
        "gpu": "0000:01:00.0 OFF",
        "wifi_iface": "wlp3s0",
        "wifi_power_save": "on",
        "modules_loaded": [],
        "sessions": [],
        "summary": {
            "hours": 24,
            "sleep_cycles": 2,
            "sleep_minutes": 390.0,
            "failures": 0,
            "early_wakes": 0,
            "metrics_samples": 60,
            "rapl_avg_w": 1.6,
            "rapl_max_w": 3.0,
        },
    }
    probes.update(overrides)
    return probes


def test_parse_power_log():
    parsed = kea.parse_power_log(SAMPLE_LOG)
    assert len(parsed["sleeps"]) == 2
    first, second = parsed["sleeps"]
    assert first["planned_s"] == 9293.0 and first["suspended_s"] == 9291.0
    assert first["early_wake"] is False
    assert second["planned_s"] == 10000.0 and second["suspended_s"] == 58.0
    assert second["early_wake"] is True
    assert len(parsed["failures"]) == 1
    assert len(parsed["metrics"]) == 2
    assert parsed["screen_wakes"] == 1
    assert parsed["daemon_starts"] == 0


def test_summarize_window():
    parsed = kea.parse_power_log(SAMPLE_LOG)
    now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
    summary = kea.summarize_window(parsed, now=now, hours=24)
    assert summary["sleep_cycles"] == 2
    assert summary["sleep_minutes"] == round((9291 + 58) / 60.0, 1)
    assert summary["early_wakes"] == 1
    assert summary["failures"] == 1
    assert summary["rapl_avg_w"] == 2.0
    assert summary["rapl_max_w"] == 3.0
    # Fenetre courte : rien dans les 5 dernieres minutes avant 12:00
    empty = kea.summarize_window(parsed, now=now, hours=5)
    assert empty["sleep_cycles"] == 0
    assert empty["rapl_avg_w"] is None


def test_evaluate_checks_all_green():
    checks = kea.evaluate_checks(_probes())
    bad = [c for c in checks if c["level"] in {"warn", "alert"}]
    assert bad == []
    ids = {c["id"] for c in checks}
    assert {"daemon", "gpu", "wifi", "modules", "sleep_ok", "rapl"} <= ids


def test_evaluate_checks_flags_regressions():
    probes = _probes(
        wifi_power_save="off",
        modules_loaded=["bluetooth", "uvcvideo"],
        backlight=4882,
        screen_on=False,
        gpu="0000:01:00.0 ON",
        tlp_active=False,
        daemon_active=False,
        summary={
            "hours": 24,
            "sleep_cycles": 1,
            "sleep_minutes": 60.0,
            "failures": 2,
            "early_wakes": 1,
            "metrics_samples": 10,
            "rapl_avg_w": 5.0,
            "rapl_max_w": 9.0,
        },
    )
    checks = {c["id"]: c for c in kea.evaluate_checks(probes)}
    assert checks["daemon"]["level"] == "alert"
    assert checks["tlp"]["level"] == "warn"
    assert checks["screen"]["level"] == "warn"
    assert checks["gpu"]["level"] == "warn"
    assert checks["wifi"]["level"] == "warn"
    assert checks["modules"]["level"] == "warn"
    assert "uvcvideo" in checks["modules"]["message"]
    assert checks["sleep_fail"]["level"] == "alert"
    assert checks["early_wake"]["level"] == "warn"
    assert checks["rapl"]["level"] == "alert"
    assert checks["rapl"]["message"].startswith("RAPL package moyen 5.0 W")


def test_pick_active_wifi_prefers_up_interface():
    iw_dev = (
        "phy#1\n\tInterface wlxd03745748dbc\n\t\tifindex 5\n"
        "phy#0\n\tInterface wlp3s0\n\t\tifindex 3\n"
    )
    ip_br = (
        "wlxd03745748dbc DOWN \nwlp3s0 UP 192.168.1.84/24 fe80::1/64 \nlo UNKNOWN 127.0.0.1/8 \n"
    )
    assert kea.parse_wifi_interfaces(iw_dev) == ["wlxd03745748dbc", "wlp3s0"]
    assert kea.pick_active_wifi(iw_dev, ip_br) == "wlp3s0"
    assert kea.pick_active_wifi("", ip_br) is None
    # Repli sur la premiere interface si aucune n'est active.
    assert kea.pick_active_wifi(iw_dev, "wlp3s0 DOWN\n") == "wlxd03745748dbc"


def test_render_markdown_contains_sections():
    probes = _probes()
    md = kea.render_markdown(probes, kea.evaluate_checks(probes))
    assert "# Audit energie serveur Kuro" in md
    assert "## Constats" in md
    assert "[OK] `daemon`" in md
