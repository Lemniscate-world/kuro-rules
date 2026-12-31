#!/usr/bin/env python3
"""docs_autosync.py — keep README / docs / CHANGELOG fresh for every project.

Design goals (R131 + R137):
- Never overwrite hand-written prose: only maintain explicit managed blocks
  (<!-- kuro-docs:start --> ... <!-- kuro-docs:end -->).
- Create missing README.md, docs/README.md and CHANGELOG.md from detected facts.
- Update README/docs after every commit (post-commit hook, --staged) and on a
  daily schedule (--apply --commit --push).
- Detect versions from package.json / pyproject.toml / Cargo.toml / VERSION /
  tauri.conf.json / release-please manifest and surface mismatches (R91).
- Track latest git tag/release, update README and ensure CHANGELOG has a
  matching release section (generated from commits since previous tag).

Usage:
  python scripts/docs_autosync.py --root ~/Documents --dry-run
  python scripts/docs_autosync.py --repo . --apply
  python scripts/docs_autosync.py --repo . --apply --commit --push
  python scripts/docs_autosync.py --repo . --staged --apply
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT_DEFAULT = Path.home() / "Documents"
DOCS_START = "<!-- kuro-docs:start -->"
DOCS_END = "<!-- kuro-docs:end -->"
DOCS_TITLE = "## Project snapshot — auto-synced"
DOCS_COMMIT_MSG = "docs: auto-sync README and docs"
SKIP_REPOS = {"LifeTrack-Backups"}
OWNED_GITHUB_ORGS_BASE = {"lemniscate-world", "lambdasection"}
_OWNED_ORGS_CACHE: set[str] | None = None


def owned_github_orgs() -> set[str]:
    """Known user login + orgs (config override, then gh CLI, then base list)."""
    global _OWNED_ORGS_CACHE
    if _OWNED_ORGS_CACHE is not None:
        return _OWNED_ORGS_CACHE
    orgs = set(OWNED_GITHUB_ORGS_BASE)
    cfg = Path(__file__).resolve().parent.parent / "config" / "owned_github_orgs.json"
    try:
        if cfg.exists():
            data = json.loads(cfg.read_text(encoding="utf-8"))
            if isinstance(data, list):
                orgs.update(str(x).strip().lower() for x in data if str(x).strip())
    except Exception:
        pass
    for args in (["gh", "api", "user", "--jq", ".login"], ["gh", "api", "user/orgs", "--jq", ".[].login"]):
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="replace")
            if r.returncode == 0:
                orgs.update(x.strip().lower() for x in r.stdout.splitlines() if x.strip())
        except Exception:
            continue
    _OWNED_ORGS_CACHE = orgs
    return orgs


def git_exe() -> str:
    for cand in (
        "git",
        r"C:\Program Files\Git\bin\git.exe",
        r"C:\Program Files\Git\cmd\git.exe",
        str(Path.home() / r"AppData\Local\Programs\Git\bin\git.exe"),
    ):
        try:
            subprocess.run([cand, "--version"], capture_output=True, timeout=10)
            return cand
        except Exception:
            continue
    return "git"


GIT = git_exe()


def git(repo: Path, *args: str, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [GIT, "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([GIT, *args], 124, "", f"timeout after {timeout}s")
    except OSError as exc:
        return subprocess.CompletedProcess([GIT, *args], 1, "", str(exc))


def git_out(repo: Path, *args: str) -> str:
    r = git(repo, *args)
    return r.stdout.strip() if r.returncode == 0 else ""


def today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def clean_text(value: str) -> str:
    """Strip control characters (incl. NUL from UTF-16 files) and collapse spaces."""
    v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value)
    return re.sub(r"\s+", " ", v).strip()


def read_text_any(path: Path) -> str | None:
    if not path.exists():
        return None
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16", errors="replace")
        except Exception:
            pass
    try:
        return raw.decode("utf-8-sig", errors="replace")
    except Exception:
        return raw.decode("latin-1", errors="replace")


# ---------------------------------------------------------------------------
# Project fact detection
# ---------------------------------------------------------------------------

@dataclass
class ProjectFacts:
    repo: Path
    name: str
    description: str = ""
    versions: dict[str, str] = field(default_factory=dict)
    version: str = ""
    version_source: str = ""
    stack: list[str] = field(default_factory=list)
    commands: list[str] = field(default_factory=list)
    latest_tag: str = ""
    latest_tag_date: str = ""
    previous_tag: str = ""
    last_commit: str = ""
    last_commit_subject: str = ""
    last_commit_date: str = ""
    notes: list[str] = field(default_factory=list)


def load_json(path: Path) -> dict:
    try:
        return json.loads(read_text_any(path) or "{}")
    except Exception:
        return {}


def parse_pyproject_version(text: str) -> str:
    m = re.search(r"(?ms)^\[project\][^\[]*?^version\s*=\s*['\"]([^'\"]+)['\"]", text)
    if m:
        return m.group(1)
    m = re.search(r"(?ms)^\[tool\.poetry\][^\[]*?^version\s*=\s*['\"]([^'\"]+)['\"]", text)
    return m.group(1) if m else ""


def parse_cargo_version(text: str) -> str:
    m = re.search(r"(?ms)^\[package\][^\[]*?^version\s*=\s*['\"]([^'\"]+)['\"]", text)
    return m.group(1) if m else ""


def parse_pyproject_description(text: str) -> str:
    m = re.search(r"(?ms)^\[project\][^\[]*?^description\s*=\s*['\"]([^'\"]+)['\"]", text)
    if m:
        return clean_text(m.group(1))
    m = re.search(r"(?ms)^\[tool\.poetry\][^\[]*?^description\s*=\s*['\"]([^'\"]+)['\"]", text)
    return clean_text(m.group(1)) if m else ""


def parse_cargo_description(text: str) -> str:
    m = re.search(r"(?ms)^\[package\][^\[]*?^description\s*=\s*['\"]([^'\"]+)['\"]", text)
    return clean_text(m.group(1)) if m else ""


def detect_facts(repo: Path) -> ProjectFacts:
    name = repo.name
    facts = ProjectFacts(repo=repo, name=name)

    pkg = repo / "package.json"
    if pkg.exists():
        data = load_json(pkg)
        if data.get("description"):
            facts.description = clean_text(str(data["description"]))
        if data.get("version"):
            facts.versions["package.json"] = str(data["version"])
        deps: dict = {}
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            if isinstance(data.get(key), dict):
                deps.update(data[key])
        if "react" in deps:
            facts.stack.append("React")
        if "next" in deps:
            facts.stack.append("Next.js")
        if "vue" in deps:
            facts.stack.append("Vue")
        if "svelte" in deps:
            facts.stack.append("Svelte")
        if "vite" in deps:
            facts.stack.append("Vite")
        if "typescript" in deps:
            facts.stack.append("TypeScript")
        if "electron" in deps:
            facts.stack.append("Electron")
        if "@tauri-apps/api" in deps or "@tauri-apps/cli" in deps or (repo / "src-tauri").is_dir():
            facts.stack.append("Tauri")
        if "express" in deps:
            facts.stack.append("Express")
        scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
        for key, label in (
            ("test", "npm test"),
            ("lint", "npm run lint"),
            ("build", "npm run build"),
            ("dev", "npm run dev"),
            ("package", "npm run package"),
            ("typecheck", "npm run typecheck"),
        ):
            if key in scripts:
                facts.commands.append(label)

    pyproject = repo / "pyproject.toml"
    setup_py = repo / "setup.py"
    if pyproject.exists():
        text = read_text_any(pyproject) or ""
        v = parse_pyproject_version(text)
        if v:
            facts.versions["pyproject.toml"] = v
        if not facts.description:
            facts.description = parse_pyproject_description(text)
        facts.stack.insert(0, "Python")
    if setup_py.exists():
        text = read_text_any(setup_py) or ""
        m = re.search(r"version\s*=\s*['\"]([^'\"]+)['\"]", text)
        if m:
            facts.versions["setup.py"] = m.group(1)
        if not facts.description:
            m = re.search(r"description\s*=\s*['\"]([^'\"]+)['\"]", text)
            if m:
                facts.description = clean_text(m.group(1))
        if "Python" not in facts.stack:
            facts.stack.insert(0, "Python")

    cargo = repo / "Cargo.toml"
    if cargo.exists():
        text = read_text_any(cargo) or ""
        v = parse_cargo_version(text)
        if v:
            facts.versions["Cargo.toml"] = v
        if not facts.description:
            facts.description = parse_cargo_description(text)
        facts.stack.append("Rust")

    src_tauri = repo / "src-tauri"
    tauri_conf = src_tauri / "tauri.conf.json"
    if tauri_conf.exists():
        data = load_json(tauri_conf)
        if data.get("version"):
            facts.versions["tauri.conf.json"] = str(data["version"])
        if "Tauri" not in facts.stack:
            facts.stack.append("Tauri")
        cargo_tauri = src_tauri / "Cargo.toml"
        if cargo_tauri.exists():
            v = parse_cargo_version(read_text_any(cargo_tauri) or "")
            if v:
                facts.versions["src-tauri/Cargo.toml"] = v

    version_file = repo / "VERSION"
    if version_file.exists():
        text = read_text_any(version_file) or ""
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if lines:
            facts.versions["VERSION"] = lines[0]

    manifest = repo / ".release-please-manifest.json"
    if manifest.exists():
        data = load_json(manifest)
        v = data.get(".") if isinstance(data, dict) else None
        if isinstance(v, str) and v:
            facts.versions[".release-please-manifest.json"] = v

    priority = [
        "package.json", "pyproject.toml", "setup.py", "Cargo.toml",
        "src-tauri/Cargo.toml", "tauri.conf.json", "VERSION",
        ".release-please-manifest.json",
    ]
    for src in priority:
        if facts.versions.get(src):
            facts.version = facts.versions[src]
            facts.version_source = src
            break

    py_text = read_text_any(pyproject) if pyproject.exists() else ""
    if pyproject.exists() or setup_py.exists() or (repo / "requirements.txt").exists() or (repo / "tests").is_dir() or (repo / "test").is_dir():
        has_tests = (
            (repo / "tests").is_dir() or (repo / "test").is_dir() or (repo / "pytest.ini").exists()
            or bool(re.search(r"pytest", py_text or ""))
        )
        if has_tests:
            facts.commands.append("pytest")
        if pyproject.exists() or setup_py.exists():
            facts.commands.append("pip install -e .")
        elif (repo / "requirements.txt").exists():
            facts.commands.append("pip install -r requirements.txt")
    if cargo.exists():
        facts.commands.extend(["cargo build", "cargo test"])

    if not facts.stack:
        if (repo / "src").is_dir():
            facts.stack.append("Source")
        elif (repo / "index.html").exists():
            facts.stack.append("HTML/JS")
        else:
            facts.stack.append("Projet")
    seen: set[str] = set()
    facts.stack = [s for s in facts.stack if not (s in seen or seen.add(s))]
    seen_cmd: set[str] = set()
    facts.commands = [c for c in facts.commands if not (c in seen_cmd or seen_cmd.add(c))]

    tags = [t.strip() for t in git_out(repo, "tag", "--sort=-creatordate").splitlines() if t.strip()]
    if tags:
        facts.latest_tag = tags[0]
        facts.latest_tag_date = git_out(repo, "log", "-1", "--format=%cs", facts.latest_tag)
        if len(tags) > 1:
            facts.previous_tag = tags[1]

    fmt = "%h%x1f%s%x1f%cs"
    head = git_out(repo, "log", "-1", f"--format={fmt}")
    if head:
        parts = head.split("\x1f")
        if len(parts) == 3:
            facts.last_commit, facts.last_commit_subject, facts.last_commit_date = parts
    non_doc = git_out(
        repo, "log", "-1", f"--format={fmt}", "--", ".",
        ":(exclude)README.md", ":(exclude)docs/**", ":(exclude)CHANGELOG.md",
    )
    if non_doc:
        parts = non_doc.split("\x1f")
        if len(parts) == 3:
            facts.last_commit, facts.last_commit_subject, facts.last_commit_date = parts
    facts.last_commit_subject = clean_text(facts.last_commit_subject)

    distinct = sorted(set(v for v in facts.versions.values() if v))
    if len(distinct) > 1:
        detail = ", ".join(f"{k}={v}" for k, v in facts.versions.items())
        facts.notes.append(f"versions divergentes : {detail}")

    return facts


# ---------------------------------------------------------------------------
# Document generation
# ---------------------------------------------------------------------------

def managed_block(facts: ProjectFacts) -> str:
    lines = [DOCS_START, DOCS_TITLE, ""]
    if facts.description:
        lines.append(f"- **Description** : {facts.description}")
    if facts.version:
        src = facts.version_source
        extra = f" — ⚠️ {facts.notes[0]}" if facts.notes else ""
        lines.append(f"- **Version** : `{facts.version}` (`{src}`){extra}")
    lines.append(f"- **Stack** : {' · '.join(facts.stack)}")
    if facts.commands:
        lines.append(f"- **Commandes** : {' · '.join(f'`{c}`' for c in facts.commands)}")
    lines.append("- **Docs** : [docs/README.md](docs/README.md) · [CHANGELOG.md](CHANGELOG.md)")
    if facts.latest_tag:
        lines.append(f"- **Dernière release** : `{facts.latest_tag}` ({facts.latest_tag_date or 'date inconnue'})")
    else:
        lines.append("- **Dernière release** : aucun tag pour l'instant")
    if facts.last_commit_subject:
        lines.append(f"- **Dernier changement** : {facts.last_commit_subject} ({facts.last_commit_date})")
    lines.append("")
    lines.append(DOCS_END)
    return "\n".join(lines)


def apply_managed_block(content: str, block: str) -> str:
    if DOCS_START in content and DOCS_END in content:
        before, rest = content.split(DOCS_START, 1)
        _, after = rest.split(DOCS_END, 1)
        return before + block + after
    stripped = content.rstrip()
    return (stripped + "\n\n" + block + "\n") if stripped else (block + "\n")


def generate_readme(facts: ProjectFacts) -> str:
    title = facts.name.replace("_", " ").strip()
    lines = [f"# {title}", ""]
    lines += [facts.description or f"Documentation du projet `{facts.name}`.", ""]
    if facts.commands:
        lines += ["## Quickstart", "", "```sh", *facts.commands, "```", ""]
    lines += [managed_block(facts), ""]
    lines += ["Voir [docs/README.md](docs/README.md) et [CHANGELOG.md](CHANGELOG.md).", ""]
    return "\n".join(lines)


def heading_for(path: Path) -> str:
    text = read_text_any(path) or ""
    for line in text.splitlines():
        s = clean_text(line)
        if not s:
            continue
        if s.startswith("#"):
            title = clean_text(re.sub(r"^#+\s*", "", s))
            if title:
                return title[:100]
        else:
            return s[:100]
    return path.stem


def docs_index_block(facts: ProjectFacts) -> str:
    repo = facts.repo
    docs_dir = repo / "docs"
    entries: list[tuple[str, str]] = []
    if docs_dir.is_dir():
        files = sorted(
            p for p in docs_dir.rglob("*.md")
            if p.is_file() and p.name.lower() != "readme.md" and "node_modules" not in p.parts and ".git" not in p.parts
        )
        for p in files[:80]:
            rel = p.relative_to(docs_dir).as_posix()
            entries.append((rel, heading_for(p)))
    lines = [DOCS_START, "## Documentation index — auto-synced", ""]
    lines.append("- [README du projet](../README.md)")
    lines.append("- [CHANGELOG](../CHANGELOG.md)")
    for rel, title in entries:
        lines.append(f"- [{rel}]({rel}) — {title}")
    if not entries:
        lines.append("")
        lines.append("_Aucun document détaillé pour l'instant : ajoutez vos specs dans `docs/`._")
    if facts.last_commit_subject:
        lines.append("")
        lines.append(f"_Dernier changement documenté : {facts.last_commit_subject} ({facts.last_commit_date})_")
    lines.append(DOCS_END)
    return "\n".join(lines)


def generate_docs_readme(facts: ProjectFacts) -> str:
    return "\n".join([
        f"# Documentation — {facts.name}",
        "",
        "Index généré et maintenu par Kuro (`docs_autosync.py`). Ajoutez vos pages dans `docs/` : elles apparaissent ici automatiquement.",
        "",
        docs_index_block(facts),
        "",
    ])


def canonicalize_docs_prefix(content: str, facts: ProjectFacts) -> str:
    """Repair the auto-generated docs/README header if an older sync wrote a
    mojibake title. Only touches our own short generated prefix, never custom
    prose added before the managed block."""
    if DOCS_START not in content:
        return content
    before, rest = content.split(DOCS_START, 1)
    lines = [l for l in before.splitlines() if l.strip()]
    if len(lines) <= 4 and "docs_autosync.py" in before and before.lstrip().startswith("# Documentation"):
        canonical = (
            f"# Documentation — {facts.name}\n\n"
            "Index généré et maintenu par Kuro (`docs_autosync.py`). Ajoutez vos pages dans `docs/` : elles apparaissent ici automatiquement.\n\n"
        )
        if before != canonical:
            return canonical + DOCS_START + rest
    return content


def ensure_changelog(content: str | None, facts: ProjectFacts) -> tuple[str, bool]:
    if content is None:
        text = (
            "# Changelog\n\n"
            f"All notable changes to {facts.name} are documented in this file.\n\n"
            "## [Unreleased]\n"
        )
        return text, True
    if re.search(r"(?m)^##\s+\[Unreleased\]", content):
        return content, False
    lines = content.splitlines()
    insert_at = 0
    for i, line in enumerate(lines):
        if line.startswith("# "):
            insert_at = i + 1
            break
    while insert_at < len(lines) and lines[insert_at].strip() == "":
        insert_at += 1
    lines[insert_at:insert_at] = ["## [Unreleased]", ""]
    text = "\n".join(lines)
    if not text.endswith("\n"):
        text += "\n"
    return text, True


def ensure_release_section(content: str, facts: ProjectFacts) -> tuple[str, bool]:
    tag = facts.latest_tag
    if not tag:
        return content, False
    ver = tag.lstrip("vV")
    if re.search(rf"(?m)^##\s+\[(?:v)?{re.escape(ver)}\]", content):
        return content, False
    date = facts.latest_tag_date or today_iso()
    rev_range = f"{facts.previous_tag}..{tag}" if facts.previous_tag else tag
    log = git_out(facts.repo, "log", "--pretty=format:- %s (%h, %cs)", "--reverse", rev_range)
    bullets = [clean_text(line) for line in log.splitlines() if line.strip()][-30:]
    if not bullets:
        bullets = [f"- Release {tag}."]
    section_lines = [f"## [{ver}] - {date}", "", "### Changes (auto-generated from git)"] + bullets
    lines = content.splitlines()
    insert_at = None
    for i, line in enumerate(lines):
        if re.match(r"^##\s+\[Unreleased\]", line):
            j = i + 1
            while j < len(lines) and not re.match(r"^##\s+", lines[j]):
                j += 1
            insert_at = j
            break
    if insert_at is None:
        for i, line in enumerate(lines):
            if line.startswith("# "):
                insert_at = i + 1
                while insert_at < len(lines) and lines[insert_at].strip() == "":
                    insert_at += 1
                break
    if insert_at is None:
        insert_at = 0
    new_lines = lines[:insert_at] + [""] + section_lines + [""] + lines[insert_at:]
    return "\n".join(new_lines).rstrip() + "\n", True


# ---------------------------------------------------------------------------
# Apply / commit / push
# ---------------------------------------------------------------------------

def is_repo(repo: Path) -> bool:
    r = git(repo, "rev-parse", "--is-inside-work-tree")
    return r.returncode == 0 and r.stdout.strip() == "true"


def git_status_lines(repo: Path) -> list[str]:
    out = git_out(repo, "status", "--porcelain", "--untracked-files=no")
    return [line for line in out.splitlines() if line.strip()]


def managed_paths() -> list[str]:
    return ["README.md", "docs/README.md", "CHANGELOG.md"]


def managed_dirty(repo: Path) -> list[str]:
    out = git_out(repo, "status", "--porcelain", "--untracked-files=all", "--", *managed_paths())
    return [line for line in out.splitlines() if line.strip()]


def history_op_in_progress(repo: Path) -> str:
    for name in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"):
        p = git_out(repo, "rev-parse", "--git-path", name)
        if p:
            path = Path(p)
            if not path.is_absolute():
                path = repo / path
            if path.exists():
                return name
    return ""


def remote_is_owned(repo: Path) -> bool:
    """True for local/file remotes or GitHub repos in owned orgs (never upstream forks)."""
    url = git_out(repo, "remote", "get-url", "origin")
    if not url:
        return False
    if "github.com" not in url.lower():
        return True  # local path, ssh to own server, etc.
    m = re.search(r"github\.com[/:]([^/]+)/", url, flags=re.I)
    if not m:
        return False
    return m.group(1).lower() in owned_github_orgs()


def branch_synced_for_push(repo: Path) -> tuple[bool, str, bool]:
    """Return (can_push, branch_or_reason, pending_docs_commit).

    A branch ahead only by our own docs sync commits is safe to fast-forward;
    any other unpushed commit (or a diverged branch) is skipped.
    """
    branch = git_out(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if not branch or branch == "HEAD":
        return False, "detached HEAD", False
    up = git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if up.returncode != 0:
        return False, "no upstream branch", False
    counts = git(repo, "rev-list", "--left-right", "--count", "@{u}...HEAD")
    if counts.returncode != 0:
        return False, "cannot compare upstream", False
    parts = counts.stdout.strip().split()
    if len(parts) != 2:
        return False, "cannot parse ahead/behind", False
    behind, ahead = int(parts[0]), int(parts[1])
    if behind:
        return False, f"branch not synced (behind={behind}, ahead={ahead})", False
    if ahead:
        subjects = git_out(repo, "log", "@{u}..HEAD", "--format=%s").splitlines()
        subjects = [s.strip() for s in subjects if s.strip()]
        if subjects and all(s == DOCS_COMMIT_MSG for s in subjects):
            return True, branch, True
        return False, f"branch not synced (behind={behind}, ahead={ahead})", False
    return True, branch, False


def push_after_fetch(repo: Path) -> tuple[bool, str, bool]:
    up = git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if up.returncode != 0:
        return False, "no upstream branch", False
    fetched = git(repo, "fetch", "--quiet", timeout=60)
    if fetched.returncode != 0:
        return False, f"git fetch failed: {fetched.stderr.strip()[-120:] or 'timeout'}", False
    return branch_synced_for_push(repo)


def stale_docs_ahead(repo: Path) -> bool:
    up = git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if up.returncode != 0:
        return False
    subjects = git_out(repo, "log", "@{u}..HEAD", "--format=%s").splitlines()
    subjects = [s.strip() for s in subjects if s.strip()]
    return bool(subjects) and all(s == DOCS_COMMIT_MSG for s in subjects)


def sync_repo(
    repo: Path,
    *,
    apply: bool,
    commit: bool,
    push: bool,
    staged: bool,
    release: str = "",
    dry_run: bool = False,
) -> dict:
    """Process one repository. Returns a report dict."""
    if not repo.is_dir() or not is_repo(repo):
        return {"repo": str(repo), "status": "skip", "reason": "not a git repo"}

    facts = detect_facts(repo)
    if release:
        facts.latest_tag = release
        facts.latest_tag_date = today_iso()

    auto_mode = (commit or push) and not staged
    # Safety before mutating in auto-commit/push mode.
    if auto_mode:
        op = history_op_in_progress(repo)
        if op:
            return {"repo": repo.name, "status": "skip", "reason": f"history op in progress: {op}", "facts": facts}
        branch = git_out(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if not branch or branch == "HEAD":
            return {"repo": repo.name, "status": "skip", "reason": "detached HEAD", "facts": facts}
        mdirty = managed_dirty(repo)
        if mdirty:
            return {
                "repo": repo.name, "status": "skip",
                "reason": "managed docs already modified/untracked: " + ", ".join(line[:60] for line in mdirty[:3]),
                "facts": facts,
            }
        if push and not remote_is_owned(repo):
            return {"repo": repo.name, "status": "skip", "reason": "external remote (read-only)", "facts": facts}
        if push and (dry_run or not apply):
            ok, reason, _pending = branch_synced_for_push(repo)
            if not ok:
                return {"repo": repo.name, "status": "skip", "reason": reason, "facts": facts}

    changed: list[str] = []
    writes: dict[Path, str] = {}
    try:
        readme = repo / "README.md"
        current_readme = read_text_any(readme)
        block = managed_block(facts)
        new_readme = generate_readme(facts) if current_readme is None else apply_managed_block(current_readme, block)
        if new_readme != current_readme:
            changed.append("README.md")
            writes[readme] = new_readme

        docs_readme = repo / "docs" / "README.md"
        raw_docs = read_text_any(docs_readme)
        docs_base = canonicalize_docs_prefix(raw_docs, facts) if raw_docs is not None else None
        docs_block = docs_index_block(facts)
        new_docs = generate_docs_readme(facts) if docs_base is None else apply_managed_block(docs_base, docs_block)
        if new_docs != raw_docs:
            changed.append("docs/README.md")
            writes[docs_readme] = new_docs

        changelog = repo / "CHANGELOG.md"
        current_ch = read_text_any(changelog)
        new_ch, ch_changed = ensure_changelog(current_ch, facts)
        new_ch, rel_changed = ensure_release_section(new_ch, facts)
        if ch_changed or rel_changed:
            changed.append("CHANGELOG.md")
            writes[changelog] = new_ch
    except OSError as exc:
        return {"repo": repo.name, "status": "error", "reason": str(exc), "facts": facts}

    status = "clean" if not changed else ("updated" if apply and not dry_run else "would-update")
    result: dict = {
        "repo": repo.name, "status": status, "changed": changed,
        "version": facts.version, "tag": facts.latest_tag, "notes": facts.notes,
        "facts": facts,
    }

    if not changed:
        # Recover docs-only commits left ahead by an earlier failed push.
        if apply and not dry_run and push and not staged and stale_docs_ahead(repo):
            ok, reason, pending = push_after_fetch(repo)
            if not ok:
                result["status"] = "skip"
                result["reason"] = reason
                return result
            if pending:
                p = git(repo, "push", "--no-verify", timeout=180)
                if p.returncode != 0:
                    result["status"] = "push-failed"
                    result["reason"] = (p.stderr or p.stdout).strip()[-300:]
                else:
                    result["status"] = "pushed"
                    result["pushed"] = True
        return result

    if not apply or dry_run:
        return result

    # Hook mode: write + stage only the managed files (no commit, no fetch).
    if staged:
        for path, content in writes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        git(repo, "add", "--", *changed)
        result["staged"] = changed
        return result

    # In auto-commit/push mode, fetch/check upstream only for repos that
    # actually have doc changes to publish (cheap, avoids fetching idle repos).
    if auto_mode and push:
        ok, reason, _pending = push_after_fetch(repo)
        if not ok:
            result["status"] = "skip"
            result["reason"] = reason
            return result

    for path, content in writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    if commit:
        git(repo, "add", "--", *changed)
        r = git(repo, "commit", "--no-verify", "--only", "-m", DOCS_COMMIT_MSG, "--", *changed, timeout=120)
        if r.returncode != 0:
            result["status"] = "commit-failed"
            result["reason"] = (r.stderr or r.stdout).strip()[-300:]
            return result
        result["commit"] = git_out(repo, "rev-parse", "--short", "HEAD")
        if push:
            # Docs-only commit: skip the heavy pre-push test hook (CI still runs).
            p = git(repo, "push", "--no-verify", timeout=180)
            if p.returncode != 0:
                result["status"] = "push-failed"
                result["reason"] = (p.stderr or p.stdout).strip()[-300:]
                return result
            result["pushed"] = True
        result["status"] = "committed"
    return result


def iter_repos(root: Path) -> list[Path]:
    if not root.exists():
        return []
    repos: list[Path] = []
    for d in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not d.is_dir() or d.name in SKIP_REPOS:
            continue
        if (d / ".git").exists() and is_repo(d):
            repos.append(d)
    return repos


def main() -> int:
    ap = argparse.ArgumentParser(description="Auto-sync README / docs / CHANGELOG across projects")
    ap.add_argument("--root", type=Path, default=ROOT_DEFAULT, help="Directory containing git repos")
    ap.add_argument("--repo", type=Path, default=None, help="Single git repository to process")
    ap.add_argument("--apply", action="store_true", help="Write changes (otherwise dry-run)")
    ap.add_argument("--dry-run", action="store_true", help="Report only, no writes")
    ap.add_argument("--commit", action="store_true", help="Commit docs-only changes")
    ap.add_argument("--push", action="store_true", help="Push docs-only commit when safe")
    ap.add_argument("--staged", action="store_true", help="Hook mode: update + stage managed docs, no commit")
    ap.add_argument("--release", default="", help="Override latest release/tag (for release workflow)")
    ap.add_argument("--json", action="store_true", help="Print JSON report")
    args = ap.parse_args()

    dry = args.dry_run or not args.apply
    repos = [args.repo.resolve()] if args.repo else iter_repos(args.root)
    results: list[dict] = []
    for repo in repos:
        try:
            res = sync_repo(
                repo, apply=args.apply, commit=args.commit, push=args.push,
                staged=args.staged, release=args.release, dry_run=dry,
            )
        except Exception as exc:  # noqa: BLE001 - one repo must never break scanning
            res = {"repo": repo.name, "status": "error", "reason": str(exc)}
        results.append(res)
        if not args.json:
            label = res.get("status", "?")
            extra = ""
            if res.get("changed"):
                extra = " [" + ", ".join(res["changed"]) + "]"
            if res.get("reason"):
                extra += f" ({res['reason']})"
            if label != "clean":
                print(f"{label:14s} {res['repo']}{extra}")

    if args.json:
        slim = [{k: v for k, v in r.items() if k != "facts"} for r in results]
        print(json.dumps(slim, ensure_ascii=False, indent=2))
    else:
        counts: dict[str, int] = {}
        for r in results:
            counts[r.get("status", "?")] = counts.get(r.get("status", "?"), 0) + 1
        summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
        print(f"docs_autosync: {len(results)} repo(s) — {summary}{' (dry-run)' if dry else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
