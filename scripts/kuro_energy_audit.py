#!/usr/bin/env python3
"""kuro_energy_audit.py — audit quotidien energie du serveur Kuro (stdlib only).

Tourne cote serveur (gad@192.168.1.84) via timer systemd --user ou via le cron
OpenClaw `energy-radar-daily`. Lit le statut kuro-power, le journal, quelques
capteurs sysfs et sort un rapport JSON + Markdown avec constats et actions.

Aucune modification systeme n'est faite ici : audit en lecture seule.

Usage:
    python3 kuro_energy_audit.py [--json] [--no-write] [--status PATH] [--log PATH]
                                 [--out-dir DIR] [--hours N]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_STATUS = "/run/kuro-power/status.json"
DEFAULT_LOG = "/var/log/kuro-power.log"
DEFAULT_OUT = str(Path.home() / "kuro-energy" / "radar")
BACKLIGHT = "/sys/class/backlight/intel_backlight/brightness"
GPU_SWITCH = "/proc/acpi/bbswitch"

LOG_RE = re.compile(r"^(?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+ (?P<level>\w+) (?P<msg>.*)$")
WIFI_IFACE_RE = re.compile(r"^\s*Interface\s+(\S+)", re.M)


def _parse_ts(text: str) -> datetime | None:
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _parse_iso(text: object) -> datetime | None:
    if not isinstance(text, str):
        return None
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_power_log(text: str) -> dict[str, object]:
    """Extrait cycles de sommeil, echecs, metriques et evenements ecran."""
    sleeps: list[dict[str, object]] = []
    failures: list[dict[str, object]] = []
    metrics: list[dict[str, object]] = []
    screen_wakes = 0
    daemon_starts = 0
    pending: dict[str, object] | None = None
    for raw in text.splitlines():
        m = LOG_RE.match(raw.strip())
        if not m:
            continue
        ts = _parse_ts(m.group("ts"))
        if ts is None:
            continue
        msg = m.group("msg")
        if "daemon start" in msg:
            daemon_starts += 1
        if "SCREEN_WAKE" in msg:
            screen_wakes += 1
        if "SLEEP_START" in msg:
            in_m = re.search(r"in_s=(\d+(?:\.\d+)?)", msg)
            pending = {
                "start": ts.isoformat(),
                "planned_s": float(in_m.group(1)) if in_m else None,
            }
        elif "SLEEP_END" in msg:
            slept = re.search(r"slept_s=(\d+(?:\.\d+)?)", msg)
            sus = re.search(r"suspended_s=(\d+(?:\.\d+)?)", msg)
            rc = re.search(r"rc=(-?\d+)", msg)
            event: dict[str, object] = {
                "start": pending.get("start") if pending else None,
                "end": ts.isoformat(),
                "slept_s": float(slept.group(1)) if slept else 0.0,
                "suspended_s": float(sus.group(1)) if sus else 0.0,
                "rc": int(rc.group(1)) if rc else 0,
                "planned_s": pending.get("planned_s") if pending else None,
                "early_wake": False,
            }
            planned = event["planned_s"]
            suspended = event["suspended_s"]
            if isinstance(planned, (int, float)) and isinstance(suspended, (int, float)):
                if event["rc"] == 0 and planned > 0:
                    event["early_wake"] = suspended < max(60.0, planned - 300.0)
            sleeps.append(event)
            pending = None
        elif "SLEEP_FAIL" in msg:
            failures.append({"ts": ts.isoformat(), "msg": msg[:240]})
        if "METRICS" in msg:
            r = re.search(r"rapl=([0-9.]+)W", msg)
            if r:
                load = re.search(r"load1=([0-9.]+)", msg)
                busy = re.search(r"busy=([0-9.]+)%", msg)
                metrics.append(
                    {
                        "ts": ts.isoformat(),
                        "rapl_w": float(r.group(1)),
                        "load1": float(load.group(1)) if load else None,
                        "busy_pct": float(busy.group(1)) if busy else None,
                    }
                )
    return {
        "sleeps": sleeps,
        "failures": failures,
        "metrics": metrics,
        "screen_wakes": screen_wakes,
        "daemon_starts": daemon_starts,
    }


def summarize_window(
    parsed: dict[str, object], now: datetime | None = None, hours: int = 24
) -> dict[str, object]:
    """Agrege les evenements des N dernieres heures."""
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(hours=hours)
    sleeps = [
        s
        for s in parsed.get("sleeps", [])  # type: ignore[union-attr]
        if isinstance(s, dict) and (_parse_iso(s.get("end")) or since) >= since
    ]
    failures = [
        f
        for f in parsed.get("failures", [])  # type: ignore[union-attr]
        if isinstance(f, dict) and (_parse_iso(f.get("ts")) or since) >= since
    ]
    metrics = [
        m
        for m in parsed.get("metrics", [])  # type: ignore[union-attr]
        if isinstance(m, dict) and (_parse_iso(m.get("ts")) or since) >= since
    ]
    rapl_values = [
        float(m["rapl_w"])
        for m in metrics
        if isinstance(m.get("rapl_w"), (int, float)) and m["rapl_w"] > 0
    ]
    load_values = [float(m["load1"]) for m in metrics if isinstance(m.get("load1"), (int, float))]
    early = [s for s in sleeps if s.get("early_wake")]
    return {
        "hours": hours,
        "sleep_cycles": len(sleeps),
        "sleep_suspended_s": round(sum(float(s.get("suspended_s", 0)) for s in sleeps), 1),
        "sleep_minutes": round(sum(float(s.get("suspended_s", 0)) for s in sleeps) / 60.0, 1),
        "early_wakes": len(early),
        "failures": len(failures),
        "failure_msgs": [str(f.get("msg", ""))[:160] for f in failures[-3:]],
        "early_wake_events": [
            {"start": s.get("start"), "end": s.get("end"), "suspended_s": s.get("suspended_s")}
            for s in early[-3:]
        ],
        "metrics_samples": len(metrics),
        "rapl_avg_w": round(sum(rapl_values) / len(rapl_values), 2) if rapl_values else None,
        "rapl_max_w": round(max(rapl_values), 2) if rapl_values else None,
        "load_avg": round(sum(load_values) / len(load_values), 2) if load_values else None,
        "last_sleep": sleeps[-1] if sleeps else None,
    }


def _read_text(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _run(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return 1, ""


def parse_wifi_interfaces(iw_dev_text: str) -> list[str]:
    return WIFI_IFACE_RE.findall(iw_dev_text)


def pick_active_wifi(iw_dev_text: str, ip_br_addr: str) -> str | None:
    """Choisit l'interface WiFi réellement active (UP + LOWER_UP + adresse IP)."""
    ifaces = parse_wifi_interfaces(iw_dev_text)
    if not ifaces:
        return None
    for line in ip_br_addr.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] in ifaces:
            flags = parts[1]
            has_ip = any("/" in p for p in parts[2:])
            if "UP" in flags and has_ip:
                return parts[0]
    return ifaces[0]


def _wifi_power_save() -> tuple[str | None, str | None]:
    _, dev = _run(["iw", "dev"])
    _, addr = _run(["ip", "-br", "addr"])
    iface = pick_active_wifi(dev, addr)
    if not iface:
        return None, None
    _, out = _run(["iw", "dev", iface, "get", "power_save"])
    if "on" in out.lower():
        return iface, "on"
    if "off" in out.lower():
        return iface, "off"
    return iface, None


def collect_probes(status_path: str, log_path: str, hours: int = 24) -> dict[str, object]:
    """Lit l'etat reel du serveur (lecture seule, tolerant aux absences)."""
    status: dict[str, object] = {}
    raw_status = _read_text(status_path)
    if raw_status:
        try:
            loaded = json.loads(raw_status)
            if isinstance(loaded, dict):
                status = loaded
        except ValueError:
            pass
    log_text = _read_text(log_path)
    parsed = parse_power_log(log_text or "")
    summary = summarize_window(parsed, hours=hours)
    _, daemon_state = _run(["systemctl", "is-active", "kuro-power"])
    _, tlp_state = _run(["systemctl", "is-active", "tlp"])
    _, lsmod = _run(["lsmod"])
    modules_loaded = sorted(
        {
            line.split()[0]
            for line in lsmod.splitlines()
            if line.strip() and line.split()[0] in {"bluetooth", "btusb", "uvcvideo", "nvidia"}
        }
    )
    wifi_iface, wifi_ps = _wifi_power_save()
    bl_text = _read_text(BACKLIGHT)
    try:
        backlight = int(bl_text.strip()) if bl_text is not None else None
    except ValueError:
        backlight = None
    gpu = (_read_text(GPU_SWITCH) or "absent").strip() or "absent"
    return {
        "status": status,
        "status_present": bool(status),
        "log_readable": log_text is not None,
        "daemon_active": daemon_state == "active",
        "tlp_active": tlp_state == "active",
        "backlight": backlight,
        "screen_on": bool(status.get("screen_on")),
        "gpu": gpu,
        "wifi_iface": wifi_iface,
        "wifi_power_save": wifi_ps,
        "modules_loaded": modules_loaded,
        "sessions": status.get("sessions") or [],
        "summary": summary,
        "parsed_counts": {
            "sleeps": len(parsed["sleeps"]),  # type: ignore[arg-type]
            "failures": len(parsed["failures"]),  # type: ignore[arg-type]
            "metrics": len(parsed["metrics"]),  # type: ignore[arg-type]
            "screen_wakes": parsed["screen_wakes"],
            "daemon_starts": parsed["daemon_starts"],
        },
    }


def evaluate_checks(probes: dict[str, object]) -> list[dict[str, str]]:
    """Transforme les sondes en constats ok/info/warn/alert + action."""
    checks: list[dict[str, str]] = []

    def add(cid: str, level: str, message: str, action: str = "") -> None:
        checks.append({"id": cid, "level": level, "message": message, "action": action})

    if probes.get("daemon_active"):
        add("daemon", "ok", "kuro-power.service actif")
    else:
        add("daemon", "alert", "kuro-power.service inactif", "sudo systemctl restart kuro-power")
    if not probes.get("status_present"):
        add("status", "warn", "statut /run/kuro-power/status.json absent")
    if probes.get("tlp_active"):
        add("tlp", "ok", "TLP actif")
    else:
        add("tlp", "warn", "TLP inactif", "sudo systemctl restart tlp")
    backlight = probes.get("backlight")
    if backlight == 0:
        add("screen", "ok", "ecran eteint (backlight=0)")
    elif isinstance(backlight, int):
        if probes.get("screen_on"):
            add("screen", "info", f"ecran allume par touche clavier (backlight={backlight})")
        else:
            add(
                "screen",
                "warn",
                f"ecran allume sans touche detectee (backlight={backlight})",
                "verifier kuro-power / SCREEN_AUTO_WAKE",
            )
    else:
        add("screen", "warn", "retroeclairage illisible")
    gpu = str(probes.get("gpu") or "absent")
    if gpu.upper().endswith("OFF"):
        add("gpu", "ok", "dGPU OFF (bbswitch)")
    elif gpu == "absent":
        add("gpu", "warn", "bbswitch absent : dGPU non coupee")
    else:
        add("gpu", "warn", f"dGPU etat {gpu}", "echo OFF > /proc/acpi/bbswitch")
    wifi_iface = probes.get("wifi_iface")
    wifi_ps = probes.get("wifi_power_save")
    if wifi_ps == "on":
        add("wifi", "ok", f"WiFi power save actif ({wifi_iface})")
    elif wifi_iface:
        add(
            "wifi",
            "warn",
            f"WiFi power save {wifi_ps or 'inconnu'} sur {wifi_iface}",
            f"sudo iw dev {wifi_iface} set power_save on",
        )
    else:
        add("wifi", "warn", "interface WiFi introuvable")
    mods = [str(m) for m in (probes.get("modules_loaded") or [])]
    bad_mods = [m for m in mods if m != "nvidia"]
    if bad_mods:
        add(
            "modules",
            "warn",
            "modules inutiles charges: " + ", ".join(bad_mods),
            "sudo modprobe -r "
            + " ".join(bad_mods)
            + " (blacklist /etc/modprobe.d/99-kuro-unused.conf)",
        )
    else:
        add("modules", "ok", "aucun module bluetooth/webcam charge")
    if "nvidia" in mods:
        add("nvidia", "warn", "module nvidia charge malgre le blacklist")
    summary = probes.get("summary") or {}
    assert isinstance(summary, dict)
    if summary.get("failures"):
        add(
            "sleep_fail",
            "alert",
            f"{summary['failures']} echec(s) de veille sur {summary.get('hours')}h",
            "consulter /var/log/kuro-power.log et tester sudo kuro-power sleep-test 25",
        )
    else:
        add("sleep_fail", "ok", "aucun echec de veille sur la fenetre")
    if summary.get("early_wakes"):
        add(
            "early_wake",
            "warn",
            f"{summary['early_wakes']} reveil(s) anticipe(s) sur {summary.get('hours')}h",
            "verifier les sources de reveil (journalctl -k, peripheriques USB/reseau)",
        )
    cycles = int(summary.get("sleep_cycles") or 0)
    minutes = float(summary.get("sleep_minutes") or 0)
    if cycles > 0:
        add("sleep_ok", "ok", f"{cycles} cycle(s) de veille, {minutes:.0f} min dormies")
    else:
        add("sleep_none", "warn", "aucun cycle de veille enregistre sur la fenetre")
    rapl = summary.get("rapl_avg_w")
    if isinstance(rapl, (int, float)):
        level = "ok" if rapl <= 2.5 else ("warn" if rapl <= 4.0 else "alert")
        add("rapl", level, f"RAPL package moyen {rapl} W (max {summary.get('rapl_max_w')} W)")
    else:
        add("rapl", "info", "pas de mesure RAPL sur la fenetre")
    sessions = probes.get("sessions") or []
    if sessions:
        add("sessions", "info", f"{len(sessions)} session(s) active(s) bloquant la veille")
    return checks


def render_markdown(probes: dict[str, object], checks: list[dict[str, str]]) -> str:
    summary = probes.get("summary") or {}
    assert isinstance(summary, dict)
    lines = [
        "# Audit energie serveur Kuro",
        "",
        f"- Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- Fenetre: {summary.get('hours')} h",
        f"- Cycles veille: {summary.get('sleep_cycles')} | minutes dormies: {summary.get('sleep_minutes')} | echecs: {summary.get('failures')} | reveils anticipes: {summary.get('early_wakes')}",
        f"- RAPL package: moyen {summary.get('rapl_avg_w')} W | max {summary.get('rapl_max_w')} W | mesures {summary.get('metrics_samples')}",
        "",
        "## Constats",
    ]
    icons = {"ok": "[OK]", "info": "[INFO]", "warn": "[WARN]", "alert": "[ALERT]"}
    for check in checks:
        line = f"- {icons.get(check['level'], '[?]')} `{check['id']}` {check['message']}"
        if check.get("action"):
            line += f" -> {check['action']}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def build_report(
    status_path: str = DEFAULT_STATUS, log_path: str = DEFAULT_LOG, hours: int = 24
) -> dict[str, object]:
    probes = collect_probes(status_path, log_path, hours=hours)
    checks = evaluate_checks(probes)
    return {"probes": probes, "checks": checks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit energie serveur Kuro (lecture seule)")
    parser.add_argument("--json", action="store_true", help="sortie JSON")
    parser.add_argument("--no-write", action="store_true", help="ne pas ecrire les rapports")
    parser.add_argument("--status", default=DEFAULT_STATUS)
    parser.add_argument("--log", default=DEFAULT_LOG)
    parser.add_argument("--out-dir", default=DEFAULT_OUT)
    parser.add_argument("--hours", type=int, default=24)
    args = parser.parse_args(argv)
    report = build_report(args.status, args.log, hours=args.hours)
    markdown = render_markdown(report["probes"], report["checks"])  # type: ignore[arg-type]
    if not args.no_write:
        out = Path(args.out_dir)
        try:
            out.mkdir(parents=True, exist_ok=True)
            (out / "audit-latest.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            (out / "audit-latest.md").write_text(markdown, encoding="utf-8")
        except OSError as exc:
            print(f"WARN ecriture rapport: {exc}", file=sys.stderr)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(markdown, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
