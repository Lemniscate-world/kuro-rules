#!/usr/bin/env python3
"""kuro_powerd — gestionnaire d'energie du serveur Kuro (laptop Ubuntu headless).

Objectif : ne consommer que l'energie necessaire.
  - applique les reglages de base (ecran eteint, dGPU hors tension, EPP=power) ;
  - plafonne la frequence CPU au repos et autorise les pics quand la charge monte ;
  - detecte les plages de sommeil nocturne (fuseau configurable, defaut Europe/Paris)
    et suspend la machine (S3 + alarme RTC) seulement si aucune session operateur,
    aucun inhibit et aucun travail en cours ne s'y oppose ;
  - reveille la machine juste avant les taches planifiees OpenClaw qui tombent la nuit
    (ex. Memory Dreaming a 04:00 Paris), puis rendort jusqu'a la fin de la plage ;
  - journalise les metriques (charge, puissance package RAPL si lisible, mode CPU).

Le script ne depend que de la bibliotheque standard Python 3.10+.
"""

from __future__ import annotations

import argparse
import glob
import json
import logging
import logging.handlers
import os
import re
import select
import signal
import struct
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from datetime import time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULTS: dict[str, str] = {
    "ENABLED": "1",
    "TIMEZONE": "Europe/Paris",
    "NIGHT_START": "00:00",
    "NIGHT_END": "06:45",
    "PREP_MINUTES": "5",
    "GRACE_MINUTES": "10",
    "MIN_SLEEP_MINUTES": "20",
    "SLEEP_ENABLED": "1",
    "SLEEP_MAX_BUSY_PCT": "60",
    "SLEEP_FAIL_BACKOFF_MIN": "5",
    "SESSION_IDLE_BLOCK_MINUTES": "15",
    "CPU_MANAGE": "1",
    "CPU_CAP_KHZ": "1900000",
    "CPU_LOAD_UP": "2.5",
    "CPU_BUSY_UP_PCT": "60",
    "CPU_HOLD_SECONDS": "45",
    "SAMPLE_SECONDS": "15",
    "METRICS_EVERY": "4",
    "BACKLIGHT_DEVICE": "intel_backlight",
    "BACKLIGHT_BRIGHTNESS": "0",
    "SCREEN_AUTO_WAKE": "1",
    "SCREEN_AWAKE_MINUTES": "5",
    "SCREEN_ON_BRIGHTNESS": "0",
    "KEYBOARD_GLOBS": "/dev/input/by-path/*-event-kbd",
    "INHIBIT_FILE": "/home/gad/.kuro/power-inhibit",
    "STATUS_FILE": "/run/kuro-power/status.json",
    "OPERATOR_STATUS_FILE": "/home/gad/.kuro/power-status.json",
    "LOG_FILE": "/var/log/kuro-power.log",
    "OPENCLAW_USER": "gad",
    "OPENCLAW_HOME": "/home/gad",
    "OPENCLAW_BIN": "/home/gad/.npm-global/bin/openclaw",
    "OPENCLAW_EVENTS_CACHE_SEC": "60",
    "WAKE_FALLBACK_TIMES": "04:00",
    "GPU_SWITCH": "/proc/acpi/bbswitch",
    "RAPL_PATH": "/sys/class/powercap/intel-rapl:0/energy_uj",
    "POWER_STATE_PATH": "/sys/power/state",
    "WAKEALARM_PATH": "/sys/class/rtc/rtc0/wakealarm",
}

# --------------------------------------------------------------------------- config


def load_config(path: str | Path | None = None) -> dict[str, str]:
    """Charge DEFAULTS puis surcharge avec un fichier KEY=value."""
    cfg = dict(DEFAULTS)
    if path is None:
        path = os.environ.get("KURO_POWER_CONFIG", "/etc/kuro-power.conf")
    p = Path(path)
    if p.exists():
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            text = ""
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            cfg[key.strip()] = value.strip().strip('"').strip("'")
    return cfg


def cfg_bool(cfg: dict[str, str], key: str) -> bool:
    return str(cfg.get(key, DEFAULTS.get(key, "0"))).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def cfg_int(cfg: dict[str, str], key: str) -> int:
    return int(float(cfg.get(key, DEFAULTS.get(key, "0"))))


def cfg_float(cfg: dict[str, str], key: str) -> float:
    return float(cfg.get(key, DEFAULTS.get(key, "0")))


def parse_hhmm(value: str) -> dtime:
    hh, mm = str(value).strip().split(":", 1)
    return dtime(int(hh), int(mm))


def local_tz(cfg: dict[str, str]) -> ZoneInfo:
    return ZoneInfo(cfg.get("TIMEZONE", "Europe/Paris"))


# --------------------------------------------------------------------------- planning


@dataclass
class Plan:
    action: str  # "sleep" | "stay_awake"
    sleep_until: datetime | None = None
    reason: str = ""
    event: str = ""
    hold_until: datetime | None = None


def night_window_for(now: datetime, start: dtime, end: dtime) -> tuple[datetime, datetime] | None:
    """Fenetre nocturne contenant `now` (aware), ou None. Gere le passage minuit."""
    if start == end:
        return None
    tz = now.tzinfo
    t = now.timetz().replace(tzinfo=None)
    d = now.date()
    if start < end:
        if start <= t < end:
            return (
                datetime.combine(d, start, tzinfo=tz),
                datetime.combine(d, end, tzinfo=tz),
            )
        return None
    if t >= start:
        return (
            datetime.combine(d, start, tzinfo=tz),
            datetime.combine(d + timedelta(days=1), end, tzinfo=tz),
        )
    if t < end:
        return (
            datetime.combine(d - timedelta(days=1), start, tzinfo=tz),
            datetime.combine(d, end, tzinfo=tz),
        )
    return None


def compute_plan(
    now: datetime,
    window: tuple[datetime, datetime] | None,
    events: list[tuple[str, datetime]],
    hold_until: datetime | None,
    cfg: dict[str, str],
) -> Plan:
    """Decide sleep(until) ou stay_awake a partir des evenements essentiels a venir."""
    if not cfg_bool(cfg, "SLEEP_ENABLED"):
        return Plan("stay_awake", reason="sleep-disabled")
    if window is None:
        return Plan("stay_awake", reason="outside-night")
    _w_start, w_end = window
    if hold_until is not None and now < hold_until:
        return Plan("stay_awake", reason="event-grace", hold_until=hold_until)
    prep = timedelta(minutes=cfg_int(cfg, "PREP_MINUTES"))
    grace = timedelta(minutes=cfg_int(cfg, "GRACE_MINUTES"))
    min_sleep = timedelta(minutes=cfg_int(cfg, "MIN_SLEEP_MINUTES"))
    upcoming = sorted(
        ((name, dt) for name, dt in events if now < dt <= w_end),
        key=lambda item: item[1],
    )
    if upcoming:
        name, ev_dt = upcoming[0]
        if ev_dt - now <= min_sleep:
            return Plan(
                "stay_awake",
                reason=f"event-imminent:{name}",
                event=name,
                hold_until=ev_dt + grace,
            )
        target = min(ev_dt - prep, w_end)
        reason = f"event:{name}"
    else:
        target = w_end
        reason = "night-end"
    if target <= now:
        return Plan("stay_awake", reason="night-ending")
    if target - now < min_sleep:
        return Plan("stay_awake", reason="too-short")
    return Plan("sleep", sleep_until=target, reason=reason)


def parse_openclaw_jobs(payload: object, tz: ZoneInfo, now: datetime) -> list[tuple[str, datetime]]:
    """Extrait les prochains runs essentiels (hors heartbeat) du JSON `cron list`."""
    events: list[tuple[str, datetime]] = []
    if not isinstance(payload, dict):
        return events
    jobs = payload.get("jobs")
    if not isinstance(jobs, list):
        return events
    for job in jobs:
        if not isinstance(job, dict) or not job.get("enabled", True):
            continue
        body = job.get("payload") if isinstance(job.get("payload"), dict) else {}
        key = str(job.get("declarationKey") or "")
        name = str(job.get("name") or key or job.get("id") or "job")
        if (
            body.get("kind") == "heartbeat"
            or key.startswith("heartbeat:")
            or "heartbeat" in name.lower()
        ):
            continue
        state = job.get("state") if isinstance(job.get("state"), dict) else {}
        nxt = state.get("nextRunAtMs") or job.get("nextRunAtMs")
        if not isinstance(nxt, (int, float)):
            continue
        when = datetime.fromtimestamp(float(nxt) / 1000.0, tz)
        if when > now:
            events.append((name, when))
    events.sort(key=lambda item: item[1])
    return events


def fallback_events(cfg: dict[str, str], tz: ZoneInfo, now: datetime) -> list[tuple[str, datetime]]:
    """Evenements de secours quotidiens (HH:MM) si OpenClaw est illisible."""
    events: list[tuple[str, datetime]] = []
    raw = cfg.get("WAKE_FALLBACK_TIMES", "")
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            t = parse_hhmm(chunk)
        except ValueError:
            continue
        candidate = datetime.combine(now.date(), t, tzinfo=tz)
        if candidate <= now:
            candidate = datetime.combine(now.date() + timedelta(days=1), t, tzinfo=tz)
        events.append((f"fallback-{chunk}", candidate))
    events.sort(key=lambda item: item[1])
    return events


def build_openclaw_cmd(cfg: dict[str, str], euid: int | None = None) -> list[str]:
    euid = os.geteuid() if euid is None else euid
    binary = cfg["OPENCLAW_BIN"]
    home = cfg["OPENCLAW_HOME"]
    user = cfg.get("OPENCLAW_USER", "gad")
    cmd = [binary, "cron", "list", "--json"]
    if euid == 0 and user:
        return [
            "runuser",
            "-u",
            user,
            "--",
            "env",
            f"HOME={home}",
            f"PATH={home}/.npm-global/bin:/usr/local/bin:/usr/bin:/bin",
            *cmd,
        ]
    return cmd


def parse_json_from_output(text: str) -> object:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in output")
    return json.loads(text[start : end + 1])


def fetch_openclaw_events(
    cfg: dict[str, str], tz: ZoneInfo, now: datetime, logger: logging.Logger | None = None
) -> tuple[list[tuple[str, datetime]], str]:
    """Interroge OpenClaw (cron list --json). Retourne (events, source)."""
    try:
        proc = subprocess.run(
            build_openclaw_cmd(cfg),
            capture_output=True,
            text=True,
            timeout=25,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"rc={proc.returncode} {proc.stderr[:120]}")
        payload = parse_json_from_output(proc.stdout)
        events = parse_openclaw_jobs(payload, tz, now)
        return events, "openclaw"
    except Exception as exc:  # noqa: BLE001 - fallback explicite
        if logger is not None:
            logger.warning("openclaw events unavailable (%s) -> fallback", exc)
        return fallback_events(cfg, tz, now), "fallback"


# --------------------------------------------------------------------------- systemes


def read_cpu_times(path: str = "/proc/stat") -> tuple[int, int]:
    line = Path(path).read_text(encoding="utf-8").splitlines()[0]
    vals = [int(v) for v in line.split()[1:9]]
    idle = vals[3] + vals[4]
    return sum(vals), idle


def compute_busy_pct(prev: tuple[int, int], cur: tuple[int, int]) -> float:
    total = cur[0] - prev[0]
    idle = cur[1] - prev[1]
    if total <= 0:
        return 0.0
    return max(0.0, min(100.0, (total - idle) * 100.0 / total))


class RaplReader:
    """Lecture de la puissance moyenne du package CPU via RAPL (root requis)."""

    def __init__(self, path: str):
        self.path = Path(path)
        self.prev: tuple[float, int] | None = None
        self.watts: float | None = None

    def reset(self) -> None:
        self.prev = None
        self.watts = None

    def sample(self, now: float | None = None) -> float | None:
        now = time.time() if now is None else now
        try:
            uj = int(self.path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return None
        if self.prev is not None and now > self.prev[0]:
            delta = uj - self.prev[1]
            if delta < 0:
                delta = 0
            self.watts = delta / 1e6 / (now - self.prev[0])
        self.prev = (now, uj)
        return self.watts


class CpuController:
    """Plafond dynamique de frequence (cap au repos, plein regime sous charge)."""

    def __init__(self, cfg: dict[str, str], logger: logging.Logger):
        self.cfg = cfg
        self.logger = logger
        self.files = [
            Path(p)
            for p in sorted(glob.glob("/sys/devices/system/cpu/cpufreq/policy*/scaling_max_freq"))
        ]
        self.maxes: dict[Path, int] = {}
        for path in self.files:
            try:
                self.maxes[path] = int((path.parent / "cpuinfo_max_freq").read_text().strip())
            except (OSError, ValueError):
                self.maxes[path] = 0
        self.cap_khz = cfg_int(cfg, "CPU_CAP_KHZ")
        self.boosted_until = 0.0
        self.mode: str | None = None
        self.failed = False

    def decide(self, now: float, load1: float, busy_pct: float) -> str:
        up = load1 >= cfg_float(self.cfg, "CPU_LOAD_UP") or busy_pct >= cfg_float(
            self.cfg, "CPU_BUSY_UP_PCT"
        )
        if up:
            hold = cfg_int(self.cfg, "CPU_HOLD_SECONDS")
            self.boosted_until = max(self.boosted_until, now + hold)
        return "boost" if now < self.boosted_until else "cap"

    def apply(self, now: float, load1: float, busy_pct: float) -> str | None:
        if not cfg_bool(self.cfg, "CPU_MANAGE") or not self.files or self.failed:
            return self.mode
        desired = self.decide(now, load1, busy_pct)
        if desired == self.mode:
            return desired
        for path in self.files:
            maximum = self.maxes.get(path) or self.cap_khz
            target = maximum if desired == "boost" else min(self.cap_khz, maximum)
            try:
                path.write_text(f"{target}\n", encoding="utf-8")
            except OSError as exc:
                self.failed = True
                self.logger.warning("cpu cap write failed (%s): %s", path, exc)
                return self.mode
        self.mode = desired
        self.logger.info("cpu mode=%s cap_khz=%s files=%d", desired, self.cap_khz, len(self.files))
        return desired


def apply_base(
    cfg: dict[str, str], dry_run: bool = False, brightness: int | None = None
) -> dict[str, object]:
    """Applique les reglages de base idempotents. Retourne un rapport.

    `brightness` surcharge BACKLIGHT_BRIGHTNESS (ecran réveillé par le clavier).
    """
    result: dict[str, object] = {}
    bl_path = Path("/sys/class/backlight") / cfg["BACKLIGHT_DEVICE"] / "brightness"
    want_bl = cfg_int(cfg, "BACKLIGHT_BRIGHTNESS") if brightness is None else brightness
    if bl_path.exists():
        try:
            cur = int(bl_path.read_text(encoding="utf-8").strip())
            if cur != want_bl and not dry_run:
                bl_path.write_text(f"{want_bl}\n", encoding="utf-8")
            result["backlight"] = {"current": cur, "target": want_bl}
        except OSError as exc:
            result["backlight"] = {"error": str(exc)}
    else:
        result["backlight"] = "absent"

    gpu_path = Path(cfg["GPU_SWITCH"])
    if gpu_path.exists():
        try:
            state = gpu_path.read_text(encoding="utf-8").strip()
            if state.upper() == "ON" and not dry_run:
                gpu_path.write_text("OFF\n", encoding="utf-8")
                state = "OFF"
            result["gpu"] = state
        except OSError as exc:
            result["gpu"] = f"error:{exc}"
    else:
        result["gpu"] = "absent"

    epp_written = 0
    for raw in glob.glob("/sys/devices/system/cpu/cpufreq/policy*/energy_performance_preference"):
        epp = Path(raw)
        try:
            cur = epp.read_text(encoding="utf-8").strip()
            avail_raw = epp.parent / "energy_performance_available_preferences"
            avail = avail_raw.read_text(encoding="utf-8").split() if avail_raw.exists() else []
            if "power" in avail and cur != "power" and not dry_run:
                epp.write_text("power\n", encoding="utf-8")
                epp_written += 1
        except OSError:
            continue
    result["epp_power_written"] = epp_written
    return result


EVENT_STRUCT = struct.Struct("llHHi")
EV_KEY = 1


def parse_input_event(raw: bytes) -> tuple[int, int, int] | None:
    """Decode un struct input_event Linux (remplace le binding python-evdev)."""
    if len(raw) < EVENT_STRUCT.size:
        return None
    _sec, _usec, ev_type, code, value = EVENT_STRUCT.unpack_from(raw)
    return ev_type, code, value


def is_key_activity(event: tuple[int, int, int] | None) -> bool:
    """Vrai pour un appui ou un autorepeat de touche clavier."""
    return event is not None and event[0] == EV_KEY and event[2] in (1, 2)


def find_keyboard_devices(pattern: str) -> list[Path]:
    """Trouve les peripheriques clavier evdev (symlinks by-path resolus, dedupliques)."""
    paths: list[Path] = []
    seen: set[str] = set()
    for raw in sorted(glob.glob(pattern)):
        try:
            real = Path(raw).resolve()
        except OSError:
            continue
        if real.exists() and str(real) not in seen:
            seen.add(str(real))
            paths.append(real)
    return paths


class ScreenWatcher(threading.Thread):
    """Surveille les evenements clavier (evdev) pour rallumer l'ecran local."""

    def __init__(
        self,
        cfg: dict[str, str],
        on_activity: object,
        logger: logging.Logger,
    ):
        super().__init__(name="kuro-screen-watcher", daemon=True)
        self.cfg = cfg
        self.on_activity = on_activity
        self.log = logger
        self._stop_event = threading.Event()
        self.fds: dict[int, str] = {}

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        pattern = self.cfg.get("KEYBOARD_GLOBS", DEFAULTS["KEYBOARD_GLOBS"])
        for path in find_keyboard_devices(pattern):
            try:
                fd = os.open(str(path), os.O_RDONLY | os.O_NONBLOCK)
                self.fds[fd] = str(path)
            except OSError as exc:
                self.log.warning("screen watcher: ouverture %s impossible: %s", path, exc)
        if not self.fds:
            self.log.warning("screen watcher: aucun clavier evdev (%s)", pattern)
            return
        self.log.info("screen watcher pret: %s", ", ".join(self.fds.values()))
        try:
            while not self._stop_event.is_set():
                try:
                    ready, _, _ = select.select(list(self.fds), [], [], 0.5)
                except (OSError, ValueError):
                    time.sleep(0.5)
                    continue
                for fd in ready:
                    try:
                        data = os.read(fd, EVENT_STRUCT.size * 64)
                    except OSError:
                        continue
                    for offset in range(0, len(data), EVENT_STRUCT.size):
                        event = parse_input_event(data[offset : offset + EVENT_STRUCT.size])
                        if is_key_activity(event):
                            try:
                                self.on_activity(event[1])  # type: ignore[operator]
                            except Exception as exc:  # noqa: BLE001
                                self.log.warning("screen watcher callback: %s", exc)
        finally:
            for fd in self.fds:
                try:
                    os.close(fd)
                except OSError:
                    pass


def parse_who_idle_minutes(idle: str) -> int | None:
    idle = idle.strip()
    if idle == ".":
        return 0
    if idle == "old":
        return 24 * 60
    m = re.fullmatch(r"(\d+):(\d{2})", idle)
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def parse_who_u(text: str) -> list[dict[str, object]]:
    """Parse `LC_ALL=C who -u` : user tty date heure idle pid commentaire."""
    sessions: list[dict[str, object]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = re.match(
            r"^\s*(\S+)\s+(\S+)\s+(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})\s+(\S+)\s+(\d+)\s*(.*)$",
            line,
        )
        if not m:
            continue
        user, tty, date_s, time_s, idle_s, pid_s, rest = m.groups()
        sessions.append(
            {
                "user": user,
                "tty": tty,
                "login": f"{date_s} {time_s}",
                "idle": idle_s,
                "idle_minutes": parse_who_idle_minutes(idle_s),
                "pid": int(pid_s),
                "from": rest.strip(),
                "raw": line.strip(),
            }
        )
    return sessions


def list_who_sessions(max_idle_minutes: int | None = None) -> list[str]:
    """Sessions operateur bloquantes (SSH interactif ou console).

    Si max_idle_minutes est fourni, une session inactive depuis au moins ce
    nombre de minutes est ignoree : un terminal oublie ne doit pas empecher
    la veille nocturne. None = toutes les sessions bloquent.
    """
    try:
        env = dict(os.environ)
        env["LC_ALL"] = "C"
        proc = subprocess.run(["who", "-u"], capture_output=True, text=True, timeout=5, env=env)
    except Exception:  # noqa: BLE001
        return []
    blocking: list[str] = []
    for session in parse_who_u(proc.stdout):
        idle = session.get("idle_minutes")
        if max_idle_minutes is not None and isinstance(idle, int) and idle >= max_idle_minutes:
            continue
        blocking.append(str(session["raw"]))
    return blocking


def get_inhibit_until(cfg: dict[str, str], now: float | None = None) -> float | None:
    now = time.time() if now is None else now
    try:
        value = float(Path(cfg["INHIBIT_FILE"]).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    return value if value > now else None


def set_wakealarm(path: str, epoch: float) -> bool:
    p = Path(path)
    try:
        p.write_text("0\n", encoding="utf-8")
        p.write_text(f"{int(epoch)}\n", encoding="utf-8")
        read_back = p.read_text(encoding="utf-8").strip()
        return bool(read_back) and int(read_back) > 0
    except (OSError, ValueError):
        return False


def clear_wakealarm(path: str) -> None:
    try:
        Path(path).write_text("0\n", encoding="utf-8")
    except OSError:
        pass


def perform_suspend(
    wake_epoch: float,
    cfg: dict[str, str],
    logger: logging.Logger | None = None,
) -> dict[str, object]:
    """Programme l'alarme RTC puis suspend (systemctl suspend). Bloque jusqu'au reveil."""
    if wake_epoch - time.time() < 5:
        return {"ok": False, "error": "wake_too_soon", "slept_s": 0.0}
    try:
        states = Path(cfg["POWER_STATE_PATH"]).read_text(encoding="utf-8").split()
    except OSError:
        states = []
    if "mem" not in states:
        return {"ok": False, "error": "suspend_unsupported", "slept_s": 0.0}
    if not set_wakealarm(cfg["WAKEALARM_PATH"], wake_epoch):
        return {"ok": False, "error": "wakealarm_failed", "slept_s": 0.0}
    if logger is not None:
        logger.info(
            "SLEEP_START wake_at=%s in_s=%.0f",
            datetime.fromtimestamp(wake_epoch, timezone.utc).astimezone().isoformat(),
            wake_epoch - time.time(),
        )
    wall0 = time.time()
    mono0 = time.monotonic()
    rc = -1
    err = ""
    try:
        proc = subprocess.run(
            ["systemctl", "suspend"],
            capture_output=True,
            text=True,
            timeout=max(120, int(wake_epoch - wall0) + 900),
        )
        rc = proc.returncode
        err = (proc.stderr or "").strip()[:300]
        low = err.lower()
        if rc != 0 and ("masked" in low or "access denied" in low):
            # Message clair "suspend.target is masked" / polkit : repli noyau direct
            try:
                Path(cfg["POWER_STATE_PATH"]).write_text("mem\n", encoding="utf-8")
                rc = 0
                err = ""
            except OSError as exc:
                err = f"direct_suspend_failed: {exc}"
    except subprocess.TimeoutExpired:
        err = "systemctl_suspend_timeout"
    except FileNotFoundError:
        err = "systemctl_missing"
    # `systemctl suspend` peut rendre la main AVANT la suspension reelle (job
    # systemd asynchrone). Sans cette attente on effacait l'alarme RTC avant
    # le vrai dodo -> machine endormie sans reveil (incident 2026-12-29 20:48).
    # CLOCK_MONOTONIC s'arrete pendant le suspend, CLOCK_REALTIME non :
    # l'ecart mural - monotone mesure le temps reellement dormi.
    suspended_for = 0.0
    while rc == 0:
        wall_elapsed = time.time() - wall0
        mono_elapsed = time.monotonic() - mono0
        suspended_for = max(0.0, wall_elapsed - mono_elapsed)
        if suspended_for >= 2.0 or wall_elapsed > 20.0:
            break
        time.sleep(0.2)
    clear_wakealarm(cfg["WAKEALARM_PATH"])
    t1 = time.time()
    slept = t1 - wall0
    ok = rc == 0 and suspended_for >= 2.0 and slept >= 5.0
    if not ok and not err and suspended_for < 2.0:
        err = "suspend_not_observed"
    if logger is not None:
        if ok:
            logger.info("SLEEP_END slept_s=%.0f suspended_s=%.0f rc=%d", slept, suspended_for, rc)
        else:
            logger.warning(
                "SLEEP_FAIL rc=%d slept_s=%.0f suspended_s=%.0f err=%s",
                rc,
                slept,
                suspended_for,
                err,
            )
    return {
        "ok": ok,
        "rc": rc,
        "error": err,
        "slept_s": slept,
        "suspended_s": suspended_for,
        "t0": wall0,
        "t1": t1,
    }


# --------------------------------------------------------------------------- daemon

LOGGER_NAME = "kuro-power"


def setup_logging(cfg: dict[str, str], to_file: bool = True) -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    if to_file:
        try:
            log_path = Path(cfg["LOG_FILE"])
            log_path.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.handlers.RotatingFileHandler(
                log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
            )
            handler.setFormatter(fmt)
            logger.addHandler(handler)
        except OSError:
            pass
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(fmt)
    logger.addHandler(stream)
    return logger


def write_json_atomic(
    path: str | Path, payload: dict[str, object], mode: int = 0o644, owner: str | None = None
) -> None:
    p = Path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f"{p.name}.tmp{os.getpid()}")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        os.chmod(tmp, mode)
        if owner and os.geteuid() == 0:
            try:
                import pwd

                pw = pwd.getpwnam(owner)
                os.chown(tmp, pw.pw_uid, pw.pw_gid)
            except (KeyError, ImportError):
                pass
        os.replace(tmp, p)
    except OSError:
        return


class PowerDaemon:
    def __init__(self, cfg: dict[str, str]):
        self.cfg = cfg
        self.log = setup_logging(cfg)
        self.tz = local_tz(cfg)
        self.rapl = RaplReader(cfg["RAPL_PATH"])
        self.cpu = CpuController(cfg, self.log)
        self.stop = False
        self.events: list[tuple[str, datetime]] = []
        self.events_source = ""
        self.events_ts = 0.0
        self.hold_until: datetime | None = None
        self.fail_until = 0.0
        self.last_sleep: dict[str, object] | None = None
        self.plan = Plan("stay_awake", reason="init")
        self.busy_pct = 0.0
        self.load1 = 0.0
        self.prev_cpu = read_cpu_times()
        self.prev_cpu_ts = time.time()
        self._bright_lock = threading.Lock()
        self.screen_awake_until = 0.0
        self.screen_watcher: ScreenWatcher | None = None
        self.screen_on_brightness = self._compute_screen_on_brightness()

    def _backlight_path(self) -> Path:
        return Path("/sys/class/backlight") / self.cfg["BACKLIGHT_DEVICE"] / "brightness"

    def _compute_screen_on_brightness(self) -> int:
        configured = cfg_int(self.cfg, "SCREEN_ON_BRIGHTNESS")
        if configured > 0:
            return configured
        try:
            max_path = self._backlight_path().parent / "max_brightness"
            return int(max_path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return 4882

    def _screen_is_awake(self, now_epoch: float | None = None) -> bool:
        now_epoch = time.time() if now_epoch is None else now_epoch
        return cfg_bool(self.cfg, "SCREEN_AUTO_WAKE") and now_epoch < self.screen_awake_until

    def _set_brightness(self, value: int) -> None:
        with self._bright_lock:
            path = self._backlight_path()
            try:
                current = int(path.read_text(encoding="utf-8").strip())
                if current != value:
                    path.write_text(f"{value}\n", encoding="utf-8")
            except (OSError, ValueError):
                return

    def on_key_activity(self, key_code: int) -> None:
        """Appelé par ScreenWatcher : rallume l'écran et prolonge la fenêtre éveillée."""
        now_epoch = time.time()
        was_awake = self._screen_is_awake(now_epoch)
        minutes = max(1, cfg_int(self.cfg, "SCREEN_AWAKE_MINUTES"))
        self.screen_awake_until = max(self.screen_awake_until, now_epoch + minutes * 60)
        if not was_awake:
            self.log.info(
                "SCREEN_WAKE key_code=%s minutes=%d brightness=%d",
                key_code,
                minutes,
                self.screen_on_brightness,
            )
        self._set_brightness(self.screen_on_brightness)

    def _on_signal(self, signum: int, _frame: object) -> None:
        self.log.info("signal %s -> arret propre", signum)
        self.stop = True

    def _collect_blockers(self, now_epoch: float, sessions: list[str]) -> list[str]:
        blockers: list[str] = []
        if sessions:
            blockers.append(f"session({len(sessions)})")
        if get_inhibit_until(self.cfg, now_epoch) is not None:
            blockers.append("inhibited")
        if self.busy_pct > cfg_float(self.cfg, "SLEEP_MAX_BUSY_PCT"):
            blockers.append(f"busy({self.busy_pct:.0f}%)")
        return blockers

    def _status_payload(
        self,
        now: datetime,
        window: tuple[datetime, datetime] | None,
        sessions: list[str],
        gpu_state: object,
        backlight: object,
        sleeping: bool = False,
    ) -> dict[str, object]:
        return {
            "ts": now.isoformat(),
            "state": "sleeping" if sleeping else "awake",
            "action": self.plan.action,
            "reason": self.plan.reason,
            "sleep_until": self.plan.sleep_until.isoformat() if self.plan.sleep_until else None,
            "accounted_events": self.plan.event or None,
            "night_window": ([window[0].isoformat(), window[1].isoformat()] if window else None),
            "sleep_enabled": cfg_bool(self.cfg, "SLEEP_ENABLED"),
            "sessions": sessions,
            "inhibit_until": (
                datetime.fromtimestamp(inh, self.tz).isoformat()
                if (inh := get_inhibit_until(self.cfg, now.timestamp())) is not None
                else None
            ),
            "busy_pct": round(self.busy_pct, 1),
            "load1": round(self.load1, 2),
            "rapl_w": round(self.rapl.watts, 2) if self.rapl.watts is not None else None,
            "cpu_mode": self.cpu.mode,
            "cpu_cap_khz": self.cpu.cap_khz,
            "gpu": gpu_state,
            "backlight": backlight,
            "screen_on": self._screen_is_awake(now.timestamp()),
            "screen_awake_until": (
                datetime.fromtimestamp(self.screen_awake_until, self.tz).isoformat()
                if self.screen_awake_until > now.timestamp()
                else None
            ),
            "events_source": self.events_source,
            "events": [{"name": name, "at": dt.isoformat()} for name, dt in self.events[:8]],
            "hold_until": self.hold_until.isoformat() if self.hold_until else None,
            "last_sleep": self.last_sleep,
        }

    def _write_status(self, payload: dict[str, object]) -> None:
        write_json_atomic(self.cfg["STATUS_FILE"], payload, mode=0o644)
        write_json_atomic(
            self.cfg["OPERATOR_STATUS_FILE"],
            payload,
            mode=0o644,
            owner=self.cfg.get("OPENCLAW_USER", "gad"),
        )

    def tick(self, now: datetime) -> None:
        now_epoch = now.timestamp()
        cur_cpu = read_cpu_times()
        dt_cpu = time.time() - self.prev_cpu_ts
        if dt_cpu > 0.5:
            self.busy_pct = compute_busy_pct(self.prev_cpu, cur_cpu)
            self.prev_cpu = cur_cpu
            self.prev_cpu_ts = time.time()
        try:
            self.load1 = os.getloadavg()[0]
        except OSError:
            self.load1 = 0.0
        self.rapl.sample(now_epoch)
        self.cpu.apply(now_epoch, self.load1, self.busy_pct)
        screen_on = self._screen_is_awake(now_epoch)
        base = apply_base(self.cfg, brightness=self.screen_on_brightness if screen_on else None)
        if screen_on:
            self._set_brightness(self.screen_on_brightness)
        gpu_state = base.get("gpu")
        backlight = base.get("backlight")
        idle_block = cfg_int(self.cfg, "SESSION_IDLE_BLOCK_MINUTES")
        sessions = list_who_sessions(idle_block if idle_block > 0 else None)
        window = night_window_for(
            now, parse_hhmm(self.cfg["NIGHT_START"]), parse_hhmm(self.cfg["NIGHT_END"])
        )
        if window is not None and cfg_bool(self.cfg, "ENABLED"):
            if now_epoch >= self.events_ts + cfg_int(self.cfg, "OPENCLAW_EVENTS_CACHE_SEC"):
                self.events, self.events_source = fetch_openclaw_events(
                    self.cfg, self.tz, now, self.log
                )
                self.events_ts = now_epoch
            if self.hold_until is not None and now >= self.hold_until:
                self.hold_until = None
            self.plan = compute_plan(now, window, self.events, self.hold_until, self.cfg)
            if self.plan.hold_until is not None:
                self.hold_until = self.plan.hold_until
            if self.plan.action == "sleep" and now_epoch >= self.fail_until:
                blockers = self._collect_blockers(now_epoch, sessions)
                if blockers:
                    self.plan = Plan("stay_awake", reason="blocked:" + ",".join(blockers))
                elif self.plan.sleep_until is not None:
                    self._write_status(
                        self._status_payload(now, window, sessions, gpu_state, backlight, True)
                    )
                    result = perform_suspend(self.plan.sleep_until.timestamp(), self.cfg, self.log)
                    self.last_sleep = {
                        "wake_target": self.plan.sleep_until.isoformat(),
                        "ok": result.get("ok"),
                        "slept_s": round(float(result.get("slept_s", 0.0)), 1),
                        "error": result.get("error", ""),
                        "at": datetime.now(self.tz).isoformat(),
                    }
                    if not result.get("ok"):
                        self.fail_until = (
                            time.time() + cfg_int(self.cfg, "SLEEP_FAIL_BACKOFF_MIN") * 60
                        )
                    self.rapl.reset()
                    self.prev_cpu = read_cpu_times()
                    self.prev_cpu_ts = time.time()
                    self.events_ts = 0.0
                    self.plan = Plan("stay_awake", reason="just-woke")
        else:
            self.plan = Plan("stay_awake", reason="outside-night")
        payload = self._status_payload(now, window, sessions, gpu_state, backlight)
        self._write_status(payload)
        self._last_payload = payload

    def run(self) -> int:
        signal.signal(signal.SIGTERM, self._on_signal)
        signal.signal(signal.SIGINT, self._on_signal)
        base = apply_base(self.cfg)
        self.log.info(
            "daemon start enabled=%s sleep=%s night=%s-%s tz=%s screen_auto_wake=%s base=%s",
            cfg_bool(self.cfg, "ENABLED"),
            cfg_bool(self.cfg, "SLEEP_ENABLED"),
            self.cfg["NIGHT_START"],
            self.cfg["NIGHT_END"],
            self.cfg["TIMEZONE"],
            cfg_bool(self.cfg, "SCREEN_AUTO_WAKE"),
            json.dumps(base, ensure_ascii=False),
        )
        if cfg_bool(self.cfg, "SCREEN_AUTO_WAKE"):
            self.screen_watcher = ScreenWatcher(self.cfg, self.on_key_activity, self.log)
            self.screen_watcher.start()
        sample = max(5, cfg_int(self.cfg, "SAMPLE_SECONDS"))
        every = max(1, cfg_int(self.cfg, "METRICS_EVERY"))
        cycle = 0
        while not self.stop and cfg_bool(self.cfg, "ENABLED"):
            now = datetime.now(self.tz)
            try:
                self.tick(now)
            except Exception as exc:  # noqa: BLE001 - le daemon ne doit jamais mourir
                self.log.exception("tick error: %s", exc)
            if cycle % every == 0:
                payload = getattr(self, "_last_payload", {})
                self.log.info(
                    "METRICS load1=%.2f busy=%.1f%% rapl=%s cpu=%s gpu=%s bl=%s action=%s reason=%s",
                    self.load1,
                    self.busy_pct,
                    f"{self.rapl.watts:.2f}W" if self.rapl.watts is not None else "n/a",
                    self.cpu.mode,
                    payload.get("gpu"),
                    payload.get("backlight"),
                    self.plan.action,
                    self.plan.reason,
                )
            cycle += 1
            for _ in range(sample):
                if self.stop:
                    break
                time.sleep(1)
        if self.screen_watcher is not None:
            self.screen_watcher.stop()
        self.log.info("daemon stop")
        return 0


# --------------------------------------------------------------------------- CLI


def _print_status(cfg: dict[str, str]) -> int:
    path = Path(cfg["STATUS_FILE"])
    if not path.exists():
        print(f"aucun statut: {path} absent (daemon inactif ?)")
        return 2
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"statut illisible: {exc}")
        return 1
    print(
        f"etat       : {data.get('state')}  (action={data.get('action')} raison={data.get('reason')})"
    )
    print(f"horodatage : {data.get('ts')}  (tz {cfg['TIMEZONE']})")
    print(f"nuit       : {data.get('night_window')}  sleep_enabled={data.get('sleep_enabled')}")
    if data.get("sleep_until"):
        print(f"reveil     : {data.get('sleep_until')}  ({data.get('accounted_events') or '-'})")
    print(
        f"charge     : load1={data.get('load1')} busy={data.get('busy_pct')}% rapl={data.get('rapl_w')}W"
    )
    print(f"cpu        : mode={data.get('cpu_mode')} cap_khz={data.get('cpu_cap_khz')}")
    print(f"base       : ecran={data.get('backlight')} gpu={data.get('gpu')}")
    if data.get("screen_awake_until"):
        print(f"ecran      : allume (touche detectee) jusqu'a {data.get('screen_awake_until')}")
    else:
        print("ecran      : eteint (toute touche clavier le rallume)")
    print(f"sessions   : {data.get('sessions')}  inhibit_until={data.get('inhibit_until')}")
    print(f"en attente : source={data.get('events_source')} events={data.get('events')}")
    if data.get("last_sleep"):
        print(f"dernier    : {data.get('last_sleep')}")
    return 0


def _print_plan(cfg: dict[str, str]) -> int:
    tz = local_tz(cfg)
    now = datetime.now(tz)
    window = night_window_for(now, parse_hhmm(cfg["NIGHT_START"]), parse_hhmm(cfg["NIGHT_END"]))
    events, source = fetch_openclaw_events(cfg, tz, now)
    plan = compute_plan(now, window, events, None, cfg)
    print(f"maintenant : {now.isoformat()}  fenetre={window}")
    print(f"events     : source={source}  {[(n, d.isoformat()) for n, d in events[:6]]}")
    if plan.action == "sleep":
        print(f"plan       : DORMIR jusqu'a {plan.sleep_until.isoformat()}  ({plan.reason})")
    else:
        extra = f" hold_until={plan.hold_until.isoformat()}" if plan.hold_until else ""
        print(f"plan       : rester eveille ({plan.reason}){extra}")
    idle_block = cfg_int(cfg, "SESSION_IDLE_BLOCK_MINUTES")
    sessions = list_who_sessions(idle_block if idle_block > 0 else None)
    print(f"sessions   : {sessions}")
    return 0


def _cmd_inhibit(cfg: dict[str, str], minutes: int) -> int:
    until = time.time() + max(1, minutes) * 60
    path = Path(cfg["INHIBIT_FILE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{int(until)}\n", encoding="utf-8")
    print(f"inhibit jusqu'a {datetime.fromtimestamp(until, local_tz(cfg)).isoformat()}")
    return 0


def _cmd_release(cfg: dict[str, str]) -> int:
    try:
        Path(cfg["INHIBIT_FILE"]).unlink()
    except FileNotFoundError:
        pass
    print("inhibit libere")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kuro-power")
    parser.add_argument(
        "--config", default=None, help="chemin config (defaut /etc/kuro-power.conf)"
    )
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("daemon", help="boucle de fond (systemd)")
    sub.add_parser("status", help="affiche le dernier statut")
    sub.add_parser("plan", help="calcule le plan de sommeil maintenant (dry-run)")
    p_apply = sub.add_parser("apply", help="applique les reglages de base une fois")
    p_apply.add_argument("--dry-run", action="store_true")
    p_inh = sub.add_parser("inhibit", help="empeche le sommeil pendant N minutes")
    p_inh.add_argument("minutes", type=int)
    sub.add_parser("release", help="leve l'inhibit")
    p_test = sub.add_parser("sleep-test", help="teste une suspension de N secondes (root)")
    p_test.add_argument("seconds", type=int, nargs="?", default=45)

    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    if args.cmd == "daemon":
        return PowerDaemon(cfg).run()
    if args.cmd == "status":
        return _print_status(cfg)
    if args.cmd == "plan":
        return _print_plan(cfg)
    if args.cmd == "apply":
        print(json.dumps(apply_base(cfg, dry_run=args.dry_run), ensure_ascii=False))
        return 0
    if args.cmd == "inhibit":
        return _cmd_inhibit(cfg, args.minutes)
    if args.cmd == "release":
        return _cmd_release(cfg)
    if args.cmd == "sleep-test":
        if os.geteuid() != 0:
            print("sleep-test exige root (sudo)", file=sys.stderr)
            return 2
        logger = setup_logging(cfg, to_file=False)
        result = perform_suspend(time.time() + max(10, args.seconds), cfg, logger)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
