"""Tests docs_autosync.py (R131/R137)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import docs_autosync as da


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr or r.stdout
    return r.stdout.strip()


def _init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "config", "user.email", "test@example.test")
    _git(path, "config", "user.name", "Test")
    return path


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_generates_missing_readme_docs_changelog(tmp_path: Path):
    repo = _init_repo(tmp_path / "DemoProj")
    _write(repo / "package.json", json.dumps({
        "name": "demo",
        "version": "1.2.3",
        "description": "Demo project",
        "scripts": {"test": "vitest", "build": "vite build"},
        "dependencies": {"react": "^19.0.0", "vite": "^8.0.0"},
    }))
    _write(repo / "src" / "app.tsx", "export const x = 1;\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: initial demo")

    res = da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    assert res["status"] == "updated"
    assert res["version"] == "1.2.3"
    assert set(res["changed"]) == {"README.md", "docs/README.md", "CHANGELOG.md"}

    readme = (repo / "README.md").read_text(encoding="utf-8")
    assert "Demo project" in readme
    assert "`1.2.3` (`package.json`)" in readme
    assert "React" in readme and "Vite" in readme
    assert "`npm test`" in readme
    assert "feat: initial demo" in readme
    assert da.DOCS_START in readme and da.DOCS_END in readme

    docs = (repo / "docs" / "README.md").read_text(encoding="utf-8")
    assert "Documentation index" in docs
    ch = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in ch

    # Second run is stable (idempotent).
    res2 = da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    assert res2["status"] == "clean"


def test_preserves_handwritten_readme_and_updates_block(tmp_path: Path):
    repo = _init_repo(tmp_path / "Proj")
    _write(repo / "README.md", "# Proj\n\nHand-written prose that must survive.\n")
    _write(repo / "VERSION", "0.4.0\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "docs: base")

    da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    text = (repo / "README.md").read_text(encoding="utf-8")
    assert "Hand-written prose that must survive." in text
    assert "`0.4.0` (`VERSION`)" in text

    # Change version: block updates, prose stays, and no duplicate block appears.
    _write(repo / "VERSION", "0.5.0\n")
    _git(repo, "add", "VERSION")
    _git(repo, "commit", "-q", "-m", "chore: bump")
    da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    text2 = (repo / "README.md").read_text(encoding="utf-8")
    assert text2.count(da.DOCS_START) == 1
    assert "`0.5.0` (`VERSION`)" in text2
    assert "Hand-written prose that must survive." in text2


def test_docs_index_lists_new_docs_and_updates(tmp_path: Path):
    repo = _init_repo(tmp_path / "DocsProj")
    _write(repo / "README.md", "# DocsProj\n")
    _write(repo / "docs" / "architecture.md", "# Architecture\n\nSome details.\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "docs: arch")
    da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    docs = (repo / "docs" / "README.md").read_text(encoding="utf-8")
    assert "[architecture.md](architecture.md)" in docs
    assert "Architecture" in docs

    _write(repo / "docs" / "specs" / "api.md", "# API Spec\n")
    da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    docs = (repo / "docs" / "README.md").read_text(encoding="utf-8")
    assert "[specs/api.md](specs/api.md)" in docs


def test_detects_version_mismatch_and_latest_tag_release(tmp_path: Path):
    repo = _init_repo(tmp_path / "RelProj")
    _write(repo / "package.json", json.dumps({"name": "rel", "version": "1.2.3"}))
    _write(repo / "src.js", "const x = 1;\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: one")
    _git(repo, "tag", "-a", "v1.2.3", "-m", "release 1.2.3")
    _write(repo / "src.js", "const x = 2;\n")
    _git(repo, "add", "src.js")
    _git(repo, "commit", "-q", "-m", "fix: two")

    res = da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    assert res["tag"] == "v1.2.3"
    readme = (repo / "README.md").read_text(encoding="utf-8")
    assert "v1.2.3" in readme
    ch = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in ch
    assert "## [1.2.3]" in ch
    assert "fix: two" in ch or "feat: one" in ch

    # version mismatch is surfaced
    _write(repo / "VERSION", "9.9.9\n")
    res2 = da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    assert any("versions divergentes" in n for n in res2["notes"])
    assert "⚠️" in (repo / "README.md").read_text(encoding="utf-8")


def test_staged_mode_stages_only_managed_docs(tmp_path: Path):
    repo = _init_repo(tmp_path / "HookProj")
    _write(repo / "package.json", json.dumps({"name": "h", "version": "1.0.0"}))
    _write(repo / "README.md", "# HookProj\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: base")
    # Simulate staged user file
    _write(repo / "app.js", "console.log(1);\n")
    _git(repo, "add", "app.js")

    res = da.sync_repo(repo, apply=True, commit=False, push=False, staged=True)
    assert res["status"] == "updated"
    staged = _git(repo, "diff", "--cached", "--name-only").splitlines()
    assert "app.js" in staged
    assert "README.md" in staged and "docs/README.md" in staged and "CHANGELOG.md" in staged


def test_commit_skips_when_managed_doc_is_already_modified(tmp_path: Path):
    repo = _init_repo(tmp_path / "DirtyProj")
    _write(repo / "README.md", "# DirtyProj\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "docs: base")
    _write(repo / "README.md", "# DirtyProj\n\nUser is editing this README.\n")
    res = da.sync_repo(repo, apply=True, commit=True, push=False, staged=False)
    assert res["status"] == "skip"
    assert "managed docs" in res["reason"].lower()
    assert "User is editing this README." in (repo / "README.md").read_text(encoding="utf-8")
    assert not (repo / "docs" / "README.md").exists()


def test_commit_with_unrelated_dirty_worktree_leaves_it_untouched(tmp_path: Path):
    repo = _init_repo(tmp_path / "OtherDirtyProj")
    _write(repo / "README.md", "# OtherDirtyProj\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "docs: base")
    _write(repo / "wip.py", "print('wip')\n")
    res = da.sync_repo(repo, apply=True, commit=True, push=False, staged=False)
    assert res["status"] == "committed"
    # unrelated untracked work stays out of the docs commit
    committed = _git(repo, "show", "--name-only", "--pretty=format:", "HEAD").splitlines()
    assert "wip.py" not in [c.strip() for c in committed if c.strip()]
    assert (repo / "wip.py").exists()
    assert "?? wip.py" in _git(repo, "status", "--porcelain")


def test_commit_and_push_on_clean_synced_branch(tmp_path: Path):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    repo = _init_repo(tmp_path / "SyncProj")
    _write(repo / "README.md", "# SyncProj\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "docs: base")
    _git(repo, "branch", "-M", "main")
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-q", "-u", "origin", "main")

    res = da.sync_repo(repo, apply=True, commit=True, push=True, staged=False)
    assert res["status"] == "committed"
    assert res.get("pushed") is True
    assert _git(repo, "status", "--porcelain") == ""
    local_head = _git(repo, "rev-parse", "HEAD")
    remote_head = subprocess.run(
        ["git", "-C", str(remote), "rev-parse", "refs/heads/main"],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()
    assert local_head == remote_head
    readme = (repo / "README.md").read_text(encoding="utf-8")
    assert da.DOCS_START in readme


def test_repairs_old_generated_docs_readme_prefix(tmp_path: Path):
    repo = _init_repo(tmp_path / "MojibakeProj")
    _write(repo / "README.md", "# MojibakeProj\n")
    _write(
        repo / "docs" / "README.md",
        "# Documentation â€” MojibakeProj\n\n"
        "Index gÃ©nÃ©rÃ© et maintenu par Kuro (`docs_autosync.py`).\n\n"
        "<!-- kuro-docs:start -->\nold\n<!-- kuro-docs:end -->\n",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "docs: base")
    res = da.sync_repo(repo, apply=True, commit=False, push=False, staged=False)
    assert "docs/README.md" in res["changed"]
    docs = (repo / "docs" / "README.md").read_text(encoding="utf-8")
    assert docs.startswith("# Documentation — MojibakeProj\n")
    assert "Index généré et maintenu par Kuro" in docs
    assert "â€”" not in docs


def test_owned_remote_check_accepts_owned_org_and_rejects_upstream(tmp_path: Path):
    repo = _init_repo(tmp_path / "RemoteProj")
    _git(repo, "remote", "add", "origin", "https://github.com/LambdaSection/RemoteProj.git")
    assert da.remote_is_owned(repo) is True
    _git(repo, "remote", "set-url", "origin", "https://github.com/someone-else/RemoteProj.git")
    assert da.remote_is_owned(repo) is False


def test_release_override_creates_changelog_section(tmp_path: Path):
    repo = _init_repo(tmp_path / "ReleaseProj")
    _write(repo / "README.md", "# ReleaseProj\n")
    _write(repo / "code.py", "x = 1\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "feat: thing")
    res = da.sync_repo(repo, apply=True, commit=False, push=False, staged=False, release="v2.0.0")
    assert res["tag"] == "v2.0.0"
    ch = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [2.0.0]" in ch
    assert "v2.0.0" in (repo / "README.md").read_text(encoding="utf-8")
