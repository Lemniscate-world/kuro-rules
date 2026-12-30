#!/usr/bin/env python3
"""generate_portfolio.py — Generate portfolio HTML from Epingle_Projets.md.

Reads Epingle_Projets.md and produces index.html for the Lemniscate-world site.

Usage:
    python scripts/generate_portfolio.py [--epingle path/to/Epingle_Projets.md] [--output path/to/index.html]

Defaults (local workstation):
    --epingle ~/Documents/kuro-rules/Epingle_Projets.md
    --output  ~/Documents/Lemniscate-world/index.html

On CI (GitHub Actions), paths are relative to checkout directories.
"""

import html as _html
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import portfolio_i18n as i18n

# Epingle vit DANS ce repo (kuro-rules) : on la resout relativement au script
# (racine du repo) plutot que ~/Documents/kuro-rules — meme comportement en local,
# et correct en CI ou le checkout est $GITHUB_WORKSPACE/kuro-rules.
LOCAL_EPINGLE = Path(__file__).resolve().parent.parent / "Epingle_Projets.md"
LOCAL_OUTPUT = Path.home() / "Documents" / "Lemniscate-world" / "index.html"
LOCAL_README = Path.home() / "Documents" / "Lemniscate-world" / "README.md"
# Truth enrichment: if local repo exists, append last commit to description
TRUTH_ENRICH = True

CSS = """\
:root {
  --bg: #ffffff; --ink: #0a0a0a; --muted: #525252; --subtle: #737373;
  --line: #e5e5e5; --line-2: #c4c4c4; --surface: #fafafa; --panel: #0a0a0a; --panel-muted: #d4d4d4;
  --radius: 6px;
  --shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 1px 2px rgba(0, 0, 0, 0.02);
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --mono: ui-monospace, "SFMono-Regular", "Cascadia Mono", Consolas, Menlo, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif;
  --fs-meta: 0.72rem; --fs-body: 0.875rem;
  --ease: cubic-bezier(0.2, 0, 0, 1);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
html { scroll-behavior: smooth; background: var(--bg); }
body { background: var(--bg); color: var(--ink); font-family: var(--sans); line-height: 1.6; -webkit-font-smoothing: antialiased; }
a { color: inherit; }
.wrap { max-width: 1140px; margin: 0 auto; padding: 0 24px 56px; }
.topbar { position: sticky; top: 0; z-index: 50; background: #fff; max-width: 100%; padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; gap: 18px; border-bottom: 1px solid var(--ink); }
.topbar > * { min-width: 0; }
.topbar { padding-left: max(24px, calc((100vw - 1092px) / 2)); padding-right: max(24px, calc((100vw - 1092px) / 2)); }
.brand { font-family: var(--serif); font-weight: 700; font-size: 1.18rem; letter-spacing: -0.015em; text-decoration: none; white-space: nowrap; }
.topnav { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; font-size: 0.72rem; font-family: var(--mono); text-transform: uppercase; letter-spacing: 0.07em; }
.topnav a { text-decoration: none; color: var(--muted); border-bottom: 1px solid transparent; padding-bottom: 2px; transition: color 180ms var(--ease), border-color 180ms var(--ease); }
.topnav a:hover { color: var(--ink); border-color: var(--ink); }
.lang-switch { display: inline-flex; align-items: center; gap: 2px; border: 1px solid var(--ink); border-radius: 999px; padding: 2px; }
.lang-switch button { border: 0; background: transparent; color: var(--muted); font-family: var(--mono); font-size: 0.64rem; letter-spacing: 0.08em; padding: 4px 8px; cursor: pointer; border-radius: 999px; transition: background 180ms var(--ease), color 180ms var(--ease); }
.lang-switch button.active { background: var(--ink); color: #fff; }
.lang-switch button:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }

.hero { padding: 64px 0 40px; }
.hero-grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(300px, 0.65fr); gap: 44px; align-items: stretch; }
.hero-copy { display: flex; flex-direction: column; justify-content: center; min-width: 0; }
.over { font-family: var(--mono); font-size: var(--fs-meta); letter-spacing: 0.08em; color: var(--muted); text-transform: uppercase; }
h1 { font-family: var(--serif); font-weight: 700; font-size: clamp(3rem, 7.4vw, 5.25rem); letter-spacing: -0.035em; line-height: 0.94; margin: 18px 0 22px; }
.standfirst { color: var(--muted); font-size: 1.02rem; line-height: 1.65; max-width: 58ch; }
.hero-actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 28px; }
.btn { display: inline-flex; align-items: center; gap: 8px; font-family: var(--mono); font-size: 0.7rem; letter-spacing: 0.08em; text-transform: uppercase; text-decoration: none; padding: 11px 16px; border-radius: var(--radius); border: 1px solid var(--ink); transition: background 180ms var(--ease), color 180ms var(--ease), transform 180ms var(--ease); }
.btn:hover { transform: translateY(-1px); }
.btn-primary { background: var(--ink); color: #fff; }
.btn-primary:hover { background: #fff; color: var(--ink); }
.btn-ghost { background: #fff; color: var(--ink); }
.btn-ghost:hover { background: var(--ink); color: #fff; }
.hero-panel { background: var(--panel); color: #fff; border-radius: var(--radius); padding: 24px; display: flex; flex-direction: column; justify-content: space-between; min-height: 320px; box-shadow: var(--shadow); }
.panel-top { display: flex; justify-content: space-between; gap: 12px; font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--panel-muted); }
.panel-live { display: inline-flex; align-items: center; gap: 7px; }
.live-dot { width: 6px; height: 6px; border-radius: 50%; background: #fff; display: inline-block; }
.panel-big { display: flex; align-items: baseline; gap: 12px; margin: 26px 0; flex-wrap: wrap; }
.panel-num { font-family: var(--serif); font-size: clamp(4rem, 8vw, 6rem); line-height: 0.82; font-weight: 700; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; }
.panel-unit { font-family: var(--mono); font-size: 0.68rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--panel-muted); }
.panel-grid { display: grid; grid-template-columns: 1fr 1fr; border-top: 1px solid rgba(255, 255, 255, 0.22); border-bottom: 1px solid rgba(255, 255, 255, 0.22); }
.panel-grid > div { padding: 14px 0; display: flex; flex-direction: column; gap: 4px; }
.panel-grid > div + div { border-left: 1px solid rgba(255, 255, 255, 0.22); padding-left: 16px; }
.panel-grid b { font-family: var(--serif); font-size: 1.65rem; line-height: 1; font-weight: 700; font-variant-numeric: tabular-nums; }
.panel-grid span { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--panel-muted); }
.panel-foot { margin-top: 16px; font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.06em; color: var(--panel-muted); display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }

.stats { display: grid; grid-template-columns: repeat(7, 1fr); border-top: 1px solid var(--ink); border-bottom: 1px solid var(--line); margin: 0 0 16px; }
.stat { padding: 15px 12px 14px; border-right: 1px solid var(--line); }
.stat:last-child { border-right: 0; }
.stat-val { font-family: var(--serif); font-size: 1.7rem; font-weight: 700; line-height: 1; font-variant-numeric: tabular-nums; }
.stat-label { font-family: var(--mono); font-size: 0.58rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); margin-top: 7px; }
.meta-line { margin: 0 0 30px; font-family: var(--mono); font-size: var(--fs-meta); color: var(--muted); line-height: 1.8; }
.meta-line a { text-decoration: none; border-bottom: 1px solid var(--line-2); transition: border-color 180ms var(--ease); }
.meta-line a:hover { border-color: var(--ink); }

.section-block, .active-block, .arch-block, #sections { margin: 0 0 46px; scroll-margin-top: 72px; }
.sec-head { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; border-top: 2px solid var(--ink); padding-top: 17px; margin-bottom: 4px; }
.sec-no { font-family: var(--mono); font-size: var(--fs-meta); color: var(--muted); letter-spacing: 0.08em; }
h2 { font-family: var(--serif); font-weight: 700; font-size: clamp(1.45rem, 2.6vw, 1.95rem); letter-spacing: -0.018em; line-height: 1.15; }
.sec-count { font-family: var(--mono); font-size: var(--fs-meta); color: var(--muted); margin-left: auto; }
.section-theme { font-style: italic; color: var(--muted); font-size: 0.84rem; margin: 2px 0 18px; }

.active-grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 14px; }
.active-card { grid-column: span 3; display: flex; flex-direction: column; gap: 10px; padding: 18px; border: 1px solid var(--line); border-radius: var(--radius); background: #fff; text-decoration: none; box-shadow: var(--shadow); transition: background 180ms var(--ease), color 180ms var(--ease), border-color 180ms var(--ease), transform 180ms var(--ease); min-height: 170px; }
.active-card:hover { background: var(--ink); color: #fff; border-color: var(--ink); transform: translateY(-2px); }
.active-card:hover .active-desc, .active-card:hover .active-meta, .active-card:hover .active-pct { color: #d4d4d4; }
.active-card:nth-child(1) { grid-column: span 8; background: var(--ink); color: #fff; border-color: var(--ink); }
.active-card:nth-child(1) .active-desc, .active-card:nth-child(1) .active-meta, .active-card:nth-child(1) .active-pct { color: #d4d4d4; }
.active-card:nth-child(2) { grid-column: span 4; }
.active-top { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }
.active-name { font-family: var(--serif); font-weight: 700; font-size: 1.18rem; letter-spacing: -0.01em; }
.active-card:nth-child(1) .active-name { font-size: 1.55rem; }
.active-pct { font-family: var(--mono); font-size: 0.68rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.active-desc { font-size: 0.8rem; color: var(--muted); line-height: 1.55; flex: 1; }
.active-meta { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.07em; text-transform: uppercase; color: var(--ink); }

.arch-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.arch-tile { display: flex; flex-direction: column; gap: 7px; padding: 15px 16px; border: 1px solid var(--line); border-radius: var(--radius); background: #fff; text-decoration: none; box-shadow: var(--shadow); transition: background 180ms var(--ease), color 180ms var(--ease), border-color 180ms var(--ease), transform 180ms var(--ease); min-height: 112px; }
.arch-tile:hover { background: var(--ink); color: #fff; border-color: var(--ink); transform: translateY(-2px); }
.arch-tile:hover .arch-code, .arch-tile:hover .arch-meta { color: #d4d4d4; }
.arch-code { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.12em; color: var(--muted); }
.arch-name { font-family: var(--serif); font-size: 0.98rem; font-weight: 700; line-height: 1.25; }
.arch-meta { margin-top: auto; font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.04em; color: var(--muted); }

.mini-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin: 0 0 12px; }
.mini-head h3 { font-family: var(--serif); font-size: 1.15rem; font-weight: 700; letter-spacing: -0.01em; }
.mini-head span { font-family: var(--mono); font-size: 0.64rem; color: var(--muted); letter-spacing: 0.04em; }
.quickstarts { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; margin: 0 0 38px; }
.quickstart { border: 1px solid var(--line); border-radius: var(--radius); padding: 16px 18px; background: #fff; box-shadow: var(--shadow); font-family: var(--mono); font-size: 0.74rem; display: flex; flex-direction: column; gap: 10px; }
.quickstart .qs-title { display: block; color: var(--muted); font-size: 0.66rem; letter-spacing: 0.04em; text-transform: uppercase; line-height: 1.5; }
.quickstart code { background: #f5f5f5; padding: 5px 8px; border: 1px solid var(--line); border-radius: 4px; font-size: 0.74rem; align-self: flex-start; }
.quickstart a { text-decoration: none; border-bottom: 1px solid var(--line-2); margin-right: 6px; }
.quickstart a:hover { border-color: var(--ink); }

.toolbar { display: flex; gap: 16px; align-items: center; justify-content: space-between; flex-wrap: wrap; margin: 0 0 14px; }
.filter { flex: 1; min-width: 220px; max-width: 440px; }
.filter input { width: 100%; padding: 10px 12px; border: 1px solid var(--line-2); border-radius: var(--radius); background: #fff; color: var(--ink); font-family: var(--mono); font-size: 0.76rem; box-shadow: var(--shadow); transition: border-color 180ms var(--ease); }
.filter input::placeholder { color: var(--subtle); }
.filter input:focus { outline: 2px solid var(--ink); outline-offset: 1px; border-color: var(--ink); }
.colophon { font-family: var(--mono); font-size: var(--fs-meta); letter-spacing: 0.05em; color: var(--muted); }
.index-nav { display: none; }

.table-wrap { border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden; background: #fff; box-shadow: var(--shadow); }
table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
thead th { font-family: var(--mono); font-weight: 500; text-align: left; font-size: 0.62rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); padding: 10px 12px; border-bottom: 1px solid var(--ink); background: var(--surface); }
thead th:nth-child(1) { width: 25%; } thead th:nth-child(2) { width: 15%; } thead th:nth-child(3) { width: 13%; }
td { padding: 12px; border-bottom: 1px solid var(--line); vertical-align: top; }
tbody tr:last-child td { border-bottom: 0; }
tbody tr:hover td { background: #fafafa; }
.proj-name { font-weight: 600; line-height: 1.35; }
.proj-name a { text-decoration: none; border-bottom: 1px solid transparent; transition: border-color 180ms var(--ease); }
.proj-name a:hover { border-color: var(--ink); }
.proj-desc { color: var(--muted); font-size: 0.82rem; line-height: 1.55; max-width: 520px; }
.bar { display: inline-block; vertical-align: middle; height: 6px; width: 76px; background: var(--line); border-radius: 999px; overflow: hidden; }
.bar-fill { display: block; height: 100%; background: var(--ink); border-radius: 999px; }
.pct { font-family: var(--mono); font-size: 0.68rem; color: var(--muted); margin-left: 7px; display: inline-block; min-width: 2.3rem; font-variant-numeric: tabular-nums; }
.badge { display: inline-block; font-family: var(--mono); font-size: 0.6rem; font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; padding: 3px 8px; border: 1px solid var(--line-2); border-radius: 999px; color: var(--ink); background: #fff; white-space: nowrap; }
.badge-actif { background: var(--ink); color: #fff; border-color: var(--ink); }
.badge-validation { border-color: var(--ink); }
.badge-archive { color: var(--muted); border-style: dashed; }
.muted-link a { color: var(--muted); }

.ci-box { border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); margin: 0 0 34px; box-shadow: var(--shadow); }
.ci-box summary { cursor: pointer; list-style: none; padding: 13px 16px; font-family: var(--mono); font-size: var(--fs-meta); letter-spacing: 0.04em; color: var(--muted); display: flex; justify-content: space-between; gap: 12px; align-items: center; }
.ci-box summary::-webkit-details-marker { display: none; }
.ci-box summary:after { content: "+"; font-size: 1rem; color: var(--ink); }
.ci-box[open] summary:after { content: "−"; }
.ci-inner { padding: 0 16px 14px; font-family: var(--mono); font-size: 0.74rem; color: var(--muted); }
.ci-inner p { margin: 0.2rem 0; }
.ci-inner .ok { color: var(--ink); }
.ci-inner .fail { color: var(--ink); text-decoration: underline; }
.ci-inner a { text-decoration: none; border-bottom: 1px solid var(--line-2); }
.ci-rows { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 0 24px; margin-top: 8px; }

.notice { border-top: 1px solid var(--ink); border-bottom: 1px solid var(--line); padding: 18px 0; margin: 10px 0 40px; display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; align-items: baseline; }
.notice strong { font-family: var(--serif); font-size: 1.05rem; }
.notice p { color: var(--muted); font-size: 0.82rem; max-width: 62ch; margin-top: 4px; }
.footer { margin-top: 44px; padding: 18px 0 0; border-top: 1px solid var(--ink); display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-family: var(--mono); font-size: var(--fs-meta); color: var(--muted); }
.footer a { text-decoration: none; border-bottom: 1px solid var(--line-2); }
.footer a:hover { border-color: var(--ink); }
.back-link { display: inline-block; font-family: var(--mono); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.08em; text-decoration: none; border-bottom: 1px solid var(--line-2); margin: 26px 0 10px; }
.back-link:hover { border-color: var(--ink); }
.note-inline { font-family: var(--mono); font-size: 0.68rem; color: var(--muted); }

.world-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; margin-top: 8px; }
.world-card { display: flex; flex-direction: column; gap: 8px; text-decoration: none; padding: 20px; border: 1px solid var(--line); border-radius: var(--radius); background: #fff; box-shadow: var(--shadow); transition: background 180ms var(--ease), color 180ms var(--ease), border-color 180ms var(--ease), transform 180ms var(--ease); min-height: 165px; }
.world-card:hover { background: var(--ink); color: #fff; border-color: var(--ink); transform: translateY(-2px); }
.world-card:hover .world-tagline, .world-card:hover .world-meta, .world-card:hover .world-id { color: #d4d4d4; }
.world-id { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.12em; color: var(--muted); }
.world-title { font-family: var(--serif); font-size: 1.2rem; font-weight: 700; line-height: 1.2; letter-spacing: -0.01em; }
.world-tagline { color: var(--muted); font-size: 0.8rem; font-style: italic; line-height: 1.5; }
.world-meta { margin-top: auto; font-family: var(--mono); font-size: 0.62rem; color: var(--ink); letter-spacing: 0.03em; }
.section-page h1 { font-size: clamp(2.3rem, 5.2vw, 4rem); margin-bottom: 16px; }
.section-page .hero { padding: 12px 0 34px; }

@media (max-width: 980px) {
  .hero-grid { grid-template-columns: 1fr; gap: 26px; }
  .hero-panel { min-height: 0; }
  .stats { grid-template-columns: repeat(4, 1fr); }
  .stat:nth-child(4) { border-right: 0; }
  .stat:nth-child(n+5) { border-top: 1px solid var(--line); }
  .active-grid { grid-template-columns: repeat(2, 1fr); }
  .active-card, .active-card:nth-child(1), .active-card:nth-child(2) { grid-column: span 1; }
  .active-card:nth-child(1) { grid-column: span 2; }
}
@media (max-width: 760px) {
  .wrap { padding: 0 16px 44px; }
  .topbar { padding: 12px 16px; flex-wrap: wrap; gap: 8px 14px; position: static; }
  .topnav { gap: 12px; font-size: 0.66rem; }
  .hero { padding: 38px 0 28px; }
  .hero-panel { padding: 20px; }
  .stats { grid-template-columns: repeat(2, 1fr); }
  .stat { border-bottom: 1px solid var(--line); }
  .stat:nth-child(2n) { border-right: 0; }
  .stat:nth-child(n+5) { border-top: 0; }
  .active-grid { grid-template-columns: 1fr; }
  .active-card, .active-card:nth-child(1), .active-card:nth-child(2) { grid-column: span 1; }
  .table-wrap { border: 0; box-shadow: none; border-radius: 0; background: transparent; }
  thead { display: none; }
  table, tbody, tr, td { display: block; width: 100%; }
  tbody tr { padding: 14px 0; border-bottom: 1px solid var(--line); }
  tbody tr:hover td { background: transparent; }
  td { border: 0; padding: 2px 0; }
  td.proj-name { font-size: 1rem; margin-bottom: 5px; }
  td.proj-desc { max-width: none; margin-top: 5px; }
  .sec-count { margin-left: 0; }
  .footer { flex-direction: column; }
  .quickstarts { grid-template-columns: 1fr; }
  .notice { flex-direction: column; gap: 6px; }
}
@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } * { transition: none !important; animation: none !important; } }
@media print { .topbar, .toolbar, .quickstarts, .notice, .lang-switch, .hero-actions, .active-block, .arch-block { display: none; } body { font-size: 11pt; } .hero { padding: 0 0 12pt; } }
"""


def status_badge(status):
    status_lower = status.strip().lower()
    if "actif" in status_lower:
        return "badge-actif"
    if "validation" in status_lower:
        return "badge-validation"
    if "proto" in status_lower:
        return "badge-proto"
    if "nouveau" in status_lower:
        return "badge-nouveau"
    if "archive" in status_lower:
        return "badge-archive"
    if "outil" in status_lower:
        return "badge-outil"
    if "recherche" in status_lower or "pivot" in status_lower:
        return "badge-recherche"
    return "badge-nouveau"


def parse_epingle(path):
    """Parse Epingle_Projets.md into a list of sections."""
    text = path.read_text(encoding="utf-8")
    sections = []
    current_section = None
    # Track external section separately
    external_section = None

    for line in text.splitlines():
        # Section header: ## λ-Section-X — Name OR ## Projets Tiers / Externes
        m = re.match(r'^##\s+(λ-Section-\d+.*)', line)
        if m:
            name = m.group(1).replace("λ", "&#955;").replace("—", "&mdash;")
            current_section = {"name": name, "theme": "", "projects": []}
            sections.append(current_section)
            continue
        # External projects header
        if line.strip().startswith("##") and "Projets Tiers" in line:
            external_section = {"name": "Projets Tiers &mdash; Externes (Demeter Labs)", "theme": "Missions externes, non-proprietaire", "projects": []}
            sections.append(external_section)
            current_section = external_section
            continue
        # Laboratoire header (Horcruxe Labs — research section, R85 completeness)
        m_lab = re.match(r'^##\s+(Laboratoire\b.*)', line)
        if m_lab:
            name = m_lab.group(1).replace("—", "&mdash;")
            current_section = {"name": name, "theme": "", "projects": []}
            sections.append(current_section)
            continue
        # Skip other H2 (like Livrables, Liens, Reflexion) - reset but don't create section
        if line.startswith("## "):
            current_section = None
            continue

        # Theme line: > Thématique (only for lambda sections)
        if current_section and line.startswith("> ") and not current_section["theme"]:
            # Don't capture blockquotes that are not themes (e.g. R90 note)
            if len(line) < 120:
                current_section["theme"] = line[2:].strip()
            continue

        # Project row: | Name | pct% | Status | Description |  (with or without **)
        if current_section and line.startswith("| "):
            # Skip separator lines
            if re.match(r'^\|\s*-+\s*\|', line):
                continue
            if "| ---" in line or "|---" in line:
                continue
            parts = [p.strip() for p in line.split("|")[1:-1]]
            if len(parts) >= 3:
                name_raw = parts[0].replace("**", "").strip()
                pct_raw = parts[1].strip()
                status_raw = parts[2].strip() if len(parts) > 2 else "N/A"
                # Filter livrables table: pct is like " ?-2" or "Externe" (no % and not dash)
                if not name_raw or name_raw.startswith("-") or name_raw.lower() in ("projet", "section"):
                    continue
                # Must have a valid pct or status indicates project
                is_project = False
                if "%" in pct_raw or pct_raw in ("—", "-", "0", "0%"):
                    is_project = True
                elif pct_raw.isdigit():
                    is_project = True
                else:
                    # External rows have pct like "35%" - already handled, livrables have "?-2" skip
                    # Also handle rows without pct but with status Prototypage/Recherche
                    if status_raw.lower() in ("actif", "validation", "prototypage", "nouveau", "archive", "recherche", "pivot", "outil", "externe"):
                        # For XCAD Epure/Mori without %, still count
                        if name_raw.lower() in ("epure", "mori", "pofs", "bloomdb", "algoritmi", "console"):
                            is_project = True
                if not is_project:
                    continue
                name = name_raw
                pct_str = pct_raw.replace("%", "").replace("—", "0").replace("-", "0").strip()
                # Extract first number
                m_pct = re.search(r'(\d+)', pct_str)
                pct = int(m_pct.group(1)) if m_pct else 0
                status = status_raw if len(parts) > 2 else "N/A"
                desc = parts[3] if len(parts) > 3 else ""
                current_section["projects"].append({
                    "name": name, "pct": pct, "status": status, "desc": desc
                })

    return sections

def section_sid(name):
    """Stable world id for a section: numeric S-id, 'tiers', or 'labo'."""
    low = name.lower()
    m = re.search(r'section-(\d+)', low)
    if m:
        return m.group(1)
    if "tiers" in low:
        return "tiers"
    if "laboratoire" in low:
        return "labo"
    return "0"


def truth_enrich(sections):
    """Enrich each project's desc with last commit事实 if local repo exists. Returns dict for footer."""
    if not TRUTH_ENRICH:
        return None
    docs = Path(os.environ.get("DOCS_DIR", str(Path.home() / "Documents")))
    if not docs.exists():
        print("  Truth enrich skipped: docs dir not available")
        return None
    enriched = 0
    truth_map = {}
    for sec in sections:
        for p in sec["projects"]:
            proj_path = docs / p["name"]
            # Try case-insensitive find (e.g. NeuralDBG vs neuraldbg)
            if not proj_path.exists():
                # search case-insensitive
                candidates = [d for d in docs.iterdir() if d.is_dir() and d.name.lower() == p["name"].lower()]
                if candidates:
                    proj_path = candidates[0]
                else:
                    continue
            if not (proj_path / ".git").exists():
                continue
            try:
                out = subprocess.run('git log -1 --format="%h|%ad|%s" --date=short', cwd=str(proj_path), capture_output=True, text=True, shell=True, timeout=5)
                if out.returncode == 0 and out.stdout.strip():
                    parts = out.stdout.strip().strip('"').split("|", 2)
                    h, d, msg = (parts + ["", "", ""])[:3]
                    # append factual footer to desc if not already present
                    fact = f" [git:{d} {h} \"{msg[:40]}...\"]"
                    if "git:" not in p["desc"]:
                        p["desc"] = (p["desc"] + fact) if p["desc"] else fact.strip()
                    truth_map[p["name"]] = f"{d} {h}"
                    enriched += 1
            except Exception:
                pass
    return {"enriched": enriched, "map": truth_map}


def project_url(name, section_name=""):
    """URL GitHub. Seuls les repos CONFIRMÉS publics ont un lien direct; le reste -> recherche org (pas de 404)."""
    confirmed_lambda = {"neuraldbg", "astral", "aquarium", "metatron", "sugar", "datalint", "logos", "odin"}
    confirmed_lemni = {"openquant", "charmed", "dissect", "aether", "project-dirac", "charles", "debugreg", "lifetrack", "echox", "hermes", "epure", "helium", "kuroguardian", "sagittarius", "openmind", "neurodose", "flow-regulator", "devdemeterdao", "xp_farming_system", "constant_yield"}
    key = name.lower()
    if key in confirmed_lambda:
        return f"https://github.com/LambdaSection/{name}"
    if key in confirmed_lemni:
        return f"https://github.com/Lemniscate-world/{name}"
    # Non confirmé (privé/innexist) -> recherche org, jamais un lien mort
    return f"https://github.com/search?q={name}+user%3ALemniscate-world+user%3ALambdaSection&type=repositories"


def load_ci_status(output_path):
    """Read ci-status.json (Kuro Sentinel) next to the generated index.html, if present."""
    path = Path(output_path).parent / "ci-status.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def esc(value) -> str:
    return _html.escape(str(value or ""), quote=True)


def bi_attr(fr: str, en: str) -> str:
    return f'data-fr="{esc(fr)}" data-en="{esc(en)}"'


def bi_text(fr: str, en: str, tag: str = "span", cls: str = "", attrs: str = "") -> str:
    cls_attr = f' class="{cls}"' if cls else ""
    extra = f" {attrs}" if attrs else ""
    return f'<{tag}{cls_attr}{extra} {bi_attr(fr, en)}>{esc(fr)}</{tag}>'


def lang_switch() -> str:
    return (
        '<div class="lang-switch" role="group" aria-label="Langue / Language">'
        '<button type="button" data-lang-btn="fr" class="active" aria-pressed="true">FR</button>'
        '<button type="button" data-lang-btn="en" aria-pressed="false">EN</button>'
        "</div>"
    )


def topbar(prefix: str = "", show_sections: bool = False) -> str:
    sections_link = (
        '<a href="#sections" data-i18n="nav_sections">Projets</a>' if show_sections else ""
    )
    return (
        '<header class="topbar">'
        f'<a class="brand" href="{prefix}">λ lambda-Section</a>'
        '<nav class="topnav">'
        f"{sections_link}"
        f'<a href="{prefix}sections/" data-i18n="nav_worlds">Sections</a>'
        f'<a href="{prefix}blog/" data-i18n="nav_blog">Blog</a>'
        '<a href="https://github.com/Lemniscate-world" target="_blank" rel="noopener">GitHub</a>'
        f"{lang_switch()}"
        "</nav></header>"
    )


SCRIPT_JS = """<script>
const KURO_UI = __UI__;
(function () {
  let lang = 'fr';
  try { lang = localStorage.getItem('kuro-lang') || 'fr'; } catch (e) {}
  function applyLang(l) {
    lang = l === 'en' ? 'en' : 'fr';
    const t = KURO_UI[lang] || KURO_UI.fr;
    document.documentElement.lang = lang;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      const k = el.getAttribute('data-i18n');
      if (Object.prototype.hasOwnProperty.call(t, k)) el.textContent = t[k];
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      const k = el.getAttribute('data-i18n-placeholder');
      if (Object.prototype.hasOwnProperty.call(t, k)) el.setAttribute('placeholder', t[k]);
    });
    document.querySelectorAll('[data-fr][data-en]').forEach(function (el) {
      const v = el.getAttribute('data-' + lang);
      if (v !== null) el.textContent = v;
    });
    document.querySelectorAll('[data-lang-btn]').forEach(function (b) {
      const on = b.getAttribute('data-lang-btn') === lang;
      b.classList.toggle('active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    if (document.body && document.body.dataset.titleFr) {
      document.title = lang === 'en' && document.body.dataset.titleEn
        ? document.body.dataset.titleEn : document.body.dataset.titleFr;
    }
    try { localStorage.setItem('kuro-lang', lang); } catch (e) {}
  }
  window.kuroSetLang = applyLang;
  window.filterProjects = function (q) {
    q = (q || '').toLowerCase();
    document.querySelectorAll('tr[data-search]').forEach(function (r) {
      r.style.display = r.getAttribute('data-search').indexOf(q) > -1 ? '' : 'none';
    });
  };
  document.addEventListener('click', function (e) {
    const b = e.target.closest('[data-lang-btn]');
    if (b) applyLang(b.getAttribute('data-lang-btn'));
  });
  applyLang(lang);
})();
</script>"""


def script_html() -> str:
    return SCRIPT_JS.replace("__UI__", i18n.script_json())


def ci_panel_html(ci):
    """Render the CI status panel from ci-status.json — neutre, monochrome, repliable."""
    if not ci:
        return []
    repos = [r for r in ci.get("repos", []) if r.get("health") != "no_ci"]
    if not repos:
        return []
    total_wf = sum(len(r["workflows"]) for r in repos)
    ok_wf = sum(1 for r in repos for w in r["workflows"] if w["conclusion"] == "success")
    failing_total = total_wf - ok_wf
    date_txt = esc(str(ci.get("generated_at", ""))[:10])
    summary_right = (
        f'<span>{ok_wf}/{total_wf} <span data-i18n="ci_green">vérifications réussies</span>'
        + (f' · {failing_total} <span data-i18n="ci_fail">en échec</span>' if failing_total else "")
        + "</span>"
    )
    lines = []
    lines.append('<details class="ci-box">')
    lines.append(
        f'  <summary><span data-i18n="ci_title">État des vérifications</span>{summary_right}</summary>'
    )
    lines.append('  <div class="ci-inner">')
    lines.append(
        f'    <p><span data-i18n="ci_reached">Mis à jour le</span> {date_txt} · '
        f'<span class="ok">{ok_wf}/{total_wf} <span data-i18n="ci_green">vérifications réussies</span></span></p>'
    )
    lines.append('    <div class="ci-rows">')
    for r in repos:
        failing = [w["name"] for w in r["workflows"] if w["conclusion"] == "failure"]
        mark = "✓" if r["health"] == "green" else "✕"
        cls = "ok" if r["health"] == "green" else "fail"
        detail = ", ".join(failing) if failing else f"{len(r['workflows'])} checks"
        actions_url = f"https://github.com/{r['name']}/actions"
        lines.append(
            f'      <p><span class="{cls}">{mark}</span> '
            f'<a href="{esc(actions_url)}" target="_blank" rel="noopener">{esc(r["name"])}</a>'
            f" — {esc(detail)}</p>"
        )
    lines.append("    </div>")
    no_ci = ci.get("no_ci", [])
    if no_ci:
        lines.append(
            f'    <p>{len(no_ci)} <span data-i18n="no_ci">repo(s) sans CI (forks, archives)</span></p>'
        )
    lines.append("  </div>")
    lines.append("</details>")
    lines.append("")
    return lines


def section_names(sec):
    """Retourne (nom_fr, nom_en, theme_fr, theme_en, sid) pour une section."""
    sid = section_sid(sec["name"])
    fr_name = sec["name"].replace("&#955;", "λ").replace("&mdash;", "—")
    en_name = i18n.section_name_en(fr_name, sid).replace("&mdash;", "—")
    raw_theme = sec.get("theme", "") or ""
    theme_fr = i18n.theme_fr(raw_theme, sid) if raw_theme else ""
    theme_en = i18n.theme_en(raw_theme, sid) if raw_theme else ""
    return fr_name, en_name, theme_fr, theme_en, sid


def project_row_html(p, sec, name_fr="") -> str:
    raw_status = p["status"]
    status_fr = i18n.status_fr(raw_status)
    status_en = i18n.status_en(raw_status)
    desc_fr = i18n.desc_fr(p["name"], p.get("desc", "") or "")
    desc_en = i18n.desc_en(p["name"], desc_fr)
    url = project_url(p["name"], sec["name"])
    name_cell = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(p["name"])}</a>'
    if raw_status.lower().startswith("archive"):
        name_cell = f'<span class="muted-link">{name_cell}</span>'
    if p["pct"] > 0 or raw_status.lower() not in ("outil", "archive"):
        bar_html = (
            f'<span class="bar"><span class="bar-fill" style="width:{p["pct"]}%"></span></span>'
            f'<span class="pct">{p["pct"]}%</span>'
        )
    else:
        bar_html = "&mdash;"
    badge_cls = status_badge(raw_status)
    searchable = " ".join(
        [p["name"], raw_status, status_fr, status_en, desc_fr, desc_en, name_fr]
    ).replace('"', "&quot;")
    return (
        f'<tr data-search="{esc(searchable.lower())}">'
        f'<td class="proj-name">{name_cell}</td>'
        f"<td>{bar_html}</td>"
        f'<td><span class="badge {badge_cls}" {bi_attr(status_fr, status_en)}>{esc(status_fr)}</span></td>'
        f'<td class="proj-desc" {bi_attr(desc_fr, desc_en)}>{esc(desc_fr)}</td>'
        f"</tr>"
    )


def table_html(sections_or_projects, sec=None) -> list[str]:
    if sec is not None:
        projects = sections_or_projects
        out = ['<div class="table-wrap">', '<table>', '<thead><tr>']
        out.append('<th data-i18n="table_project">Projet</th>')
        out.append('<th data-i18n="table_progress">Progression</th>')
        out.append('<th data-i18n="table_status">Statut</th>')
        out.append('<th data-i18n="table_desc">À quoi ça sert</th>')
        out.append("</tr></thead><tbody>")
        for p in projects:
            out.append(project_row_html(p, sec))
        out.append("</tbody></table>")
        out.append("</div>")
        return out
    return []


def generate(sections, output_path, updated_date, updated_date_en=None):
    """Generate the portfolio HTML (FR/EN, monochrome)."""
    updated_date_en = updated_date_en or updated_date
    total = sum(len(s["projects"]) for s in sections)
    active = sum(1 for s in sections for p in s["projects"] if "actif" in p["status"].lower())
    validation = sum(1 for s in sections for p in s["projects"] if "validation" in p["status"].lower())
    proto = sum(1 for s in sections for p in s["projects"] if "proto" in p["status"].lower())
    archive = sum(1 for s in sections for p in s["projects"] if "archive" in p["status"].lower())
    nouveau = sum(1 for s in sections for p in s["projects"] if "nouveau" in p["status"].lower())
    recherche = sum(
        1 for s in sections for p in s["projects"]
        if "recherche" in p["status"].lower() or "pivot" in p["status"].lower()
    )
    autres = total - (active + validation + proto + archive + nouveau + recherche)
    n_sections = len([s for s in sections if len(s["projects"]) > 0])
    lines = []
    lines.append("<!DOCTYPE html>")
    lines.append('<html lang="fr">')
    lines.append("<head>")
    lines.append('<meta charset="UTF-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    lines.append("<title>λ lambda-Section — Portfolio de projets</title>")
    lines.append(
        f'<meta name="description" content="Portfolio lambda-Section — {total} projets, '
        f'{n_sections} sections actives : intelligence artificielle, finance et santé. '
        'Présentation simple de chaque projet.">'
    )
    lines.append('<meta name="theme-color" content="#ffffff">')
    lines.append('<meta property="og:title" content="λ lambda-Section — Project portfolio">')
    lines.append(
        f'<meta property="og:description" content="{total} projects · {n_sections} active sections · factual auto-generated registry">'
    )
    lines.append('<meta property="og:type" content="website">')
    lines.append('<meta property="og:url" content="https://lemniscate-world.github.io/Lemniscate-world/">')
    lines.append('<meta property="og:image" content="https://lemniscate-world.github.io/Lemniscate-world/assets/og.png">')
    lines.append('<meta property="og:image:width" content="1200">')
    lines.append('<meta property="og:image:height" content="630">')
    lines.append('<meta name="twitter:card" content="summary_large_image">')
    lines.append(f"<style>{CSS}</style>")
    lines.append(
        '<script>try{if(localStorage.getItem("kuro-lang")==="en")'
        'document.documentElement.lang="en"}catch(e){}</script>'
    )
    lines.append("</head>")
    lines.append(
        f'<body data-title-fr="{esc("λ lambda-Section — Portfolio de projets")}" '
        f'data-title-en="{esc("λ lambda-Section — Project portfolio")}">'
    )
    lines.append(topbar("", show_sections=True))
    lines.append('<main class="wrap">')
    lines.append('<header class="hero">')
    lines.append('<div class="hero-grid">')
    lines.append('<div class="hero-copy">')
    lines.append(
        bi_text(
            "Studio indépendant — intelligence artificielle, finance et santé",
            "Independent studio — artificial intelligence, finance and health",
            tag="p",
            cls="over",
        )
    )
    lines.append("<h1>λ lambda-Section</h1>")
    lines.append(
        bi_text(
            f"Portfolio — {total} projets répartis en {n_sections} sections. "
            "Chaque projet est expliqué simplement et son avancement s'appuie sur le travail réel effectué.",
            f"Portfolio — {total} projects across {n_sections} sections. "
            "Each project is explained in plain language and its progress reflects real work done.",
            tag="p",
            cls="standfirst",
        )
    )
    lines.append('<div class="hero-actions">')
    lines.append(
        '<a class="btn btn-primary" href="#sections" data-i18n="hero_cta_projects">'
        "Explorer les projets</a>"
    )
    lines.append(
        '<a class="btn btn-ghost" href="sections/" data-i18n="hero_cta_sections">'
        "Voir les sections</a>"
    )
    lines.append("</div>")
    lines.append("</div>")
    lines.append('<aside class="hero-panel">')
    lines.append(
        '  <div class="panel-top"><span data-i18n="panel_label">Registre vivant</span>'
        '<span class="panel-live"><span class="live-dot"></span>'
        '<span data-i18n="panel_freshness">mis à jour chaque jour</span></span></div>'
    )
    lines.append(
        f'  <div class="panel-big"><span class="panel-num">{total}</span>'
        '<span class="panel-unit" data-i18n="panel_project_label">projets suivis</span></div>'
    )
    lines.append('  <div class="panel-grid">')
    lines.append(
        f'    <div><b>{active}</b><span data-i18n="panel_active">actifs vérifiés</span></div>'
    )
    lines.append(
        f'    <div><b>{n_sections}</b><span data-i18n="panel_sections">sections</span></div>'
    )
    lines.append("  </div>")
    lines.append(
        '  <div class="panel-foot"><span data-i18n="panel_footer_left">λ — Portfolio public</span>'
        "<span>FR / EN</span></div>"
    )
    lines.append("</aside>")
    lines.append("</div>")
    lines.append("</header>")
    lines.append('<div class="stats">')
    stat_rows = [
        ("active", active), ("validation", validation), ("prototype", proto),
        ("research", recherche), ("new", nouveau), ("archives", archive),
    ]
    if autres > 0:
        stat_rows.append(("others", autres))
    for key, val in stat_rows:
        lines.append(
            f'  <div class="stat"><div class="stat-val">{val}</div>'
            f'<div class="stat-label" data-i18n="{key}">{esc(i18n.UI["fr"][key])}</div></div>'
        )
    lines.append("</div>")
    lines.append(
        '<p class="meta-line">'
        + bi_text(f"Mis à jour le {updated_date}", f"Updated on {updated_date_en}")
        + " · "
        + '<a href="https://github.com/Lemniscate-world/kuro-rules/blob/master/Epingle_Projets.md">'
        + bi_text("source : registre des projets", "source: project registry")
        + "</a> · "
        + '<a href="https://github.com/Lemniscate-world/Lemniscate-world">'
        + bi_text("page GitHub", "GitHub page")
        + "</a> · "
        + '<a href="blog/" data-i18n="nav_blog">Blog</a>'
        + " · "
        + '<a href="sections/" data-i18n="nav_worlds">Sections</a>'
        + "</p>"
    )

    for sec in sections:
        if not sec["projects"]:
            continue
        sid = section_sid(sec["name"])
        sec["anchor"] = "bloc-" + (sid if sid != "0" else re.sub(r"[^a-z0-9]+", "-", sec["name"].lower()))

    active_items = []
    for sec in sections:
        for p in sec["projects"]:
            if p["status"].strip().lower() == "actif":
                active_items.append((p, sec))
    active_items.sort(key=lambda item: (-item[0]["pct"], item[0]["name"].lower()))
    if active_items:
        lines.append('<section class="active-block" id="actifs">')
        lines.append('<div class="sec-head">')
        lines.append('  <span class="sec-no">01</span>')
        lines.append('  <h2 data-i18n="active_title">Projets actifs en ce moment</h2>')
        lines.append(f'  <span class="sec-count">· {len(active_items)}</span>')
        lines.append("</div>")
        lines.append(
            '<p class="section-theme" data-i18n="active_sub">'
            "Vérifiés par une activité réelle au cours des 30 derniers jours.</p>"
        )
        lines.append('<div class="active-grid">')
        for p, sec in active_items:
            _, _, _, _, sid = section_names(sec)
            url = project_url(p["name"], sec["name"])
            desc_fr = i18n.desc_fr(p["name"], p.get("desc", "") or "")
            desc_en = i18n.desc_en(p["name"], desc_fr)
            lines.append(f'  <a class="active-card" href="{esc(url)}" target="_blank" rel="noopener">')
            lines.append(
                f'    <div class="active-top"><span class="active-name">{esc(p["name"])}</span>'
                f'<span class="active-pct">{p["pct"]}%</span></div>'
            )
            lines.append(
                f'    <div class="active-desc" {bi_attr(desc_fr, desc_en)}>{esc(desc_fr)}</div>'
            )
            lines.append(
                f'    <div class="active-meta">S-{esc(sid.upper())} · '
                '<span data-i18n="active_cta">Voir le projet</span> →</div>'
            )
            lines.append("  </a>")
        lines.append("</div>")
        lines.append("</section>")
        lines.append("")

    lines.append('<section class="arch-block" id="architecture">')
    lines.append('<div class="sec-head">')
    lines.append('  <span class="sec-no">02</span>')
    lines.append('  <h2 data-i18n="arch_title">Architecture du studio</h2>')
    lines.append(f'  <span class="sec-count">· {n_sections}</span>')
    lines.append("</div>")
    lines.append(
        '<p class="section-theme" data-i18n="arch_sub">'
        "Toutes les sections, tous les projets, un seul registre.</p>"
    )
    lines.append('<div class="arch-grid">')
    for sec in sections:
        if not sec["projects"]:
            continue
        fr_name, en_name, _, _, sid = section_names(sec)
        proj_count = len(sec["projects"])
        avg = sum(p["pct"] for p in sec["projects"]) // proj_count if proj_count else 0
        anchor = sec["anchor"]
        lines.append(f'  <a class="arch-tile" href="#{anchor}">')
        lines.append(f'    <span class="arch-code">S-{esc(sid.upper())}</span>')
        lines.append(f'    <span class="arch-name" {bi_attr(fr_name, en_name)}>{esc(fr_name)}</span>')
        lines.append(
            f'    <span class="arch-meta">{proj_count} <span data-i18n="projects">projets</span>'
            f" · {avg}%</span>"
        )
        lines.append("  </a>")
    lines.append("</div>")
    lines.append("</section>")
    lines.append("")
    lines.extend(ci_panel_html(load_ci_status(output_path)))
    lines.append('<section id="sections">')
    lines.append('<div class="sec-head">')
    lines.append('  <span class="sec-no">03</span>')
    lines.append('  <h2 data-i18n="registry_title">Registre complet</h2>')
    lines.append(f'  <span class="sec-count">· {total}</span>')
    lines.append("</div>")
    lines.append(
        '<p class="section-theme" data-i18n="registry_sub">'
        "Tous les projets, section par section, avec leur avancement réel.</p>"
    )
    lines.append(
        '<div class="toolbar"><div class="filter">'
        '<input type="text" id="filter" data-i18n-placeholder="filter_placeholder" '
        'placeholder="Rechercher un projet, un thème..." oninput="filterProjects(this.value)">'
        "</div>"
        f'<span class="colophon">{total} <span data-i18n="lines">projets</span></span></div>'
    )
    lines.append(
        '<div class="mini-head"><h3 data-i18n="tools_title">Démarrer en une commande</h3>'
        '<span data-i18n="tools_sub">Deux projets prêts à essayer tout de suite.</span></div>'
    )
    lines.append('<div class="quickstarts">')
    lines.append(
        '  <div class="quickstart"><span class="qs-title" data-i18n="quickstart1">'
        "NeuralDBG — comprendre pourquoi une intelligence artificielle échoue</span>"
        '    <code>pip install neuraldbg</code>'
        ' <a href="https://pypi.org/project/neuraldbg/">PyPI</a> · '
        '<a href="https://github.com/LambdaSection/NeuralDBG" data-i18n="source_link">code source</a>'
        "</div>"
    )
    lines.append(
        '  <div class="quickstart"><span class="qs-title" data-i18n="quickstart2">'
        "LifeTrack — suivre ses habitudes sur ordinateur</span>"
        '    <a href="https://github.com/Lemniscate-world/LifeTrack/releases" data-i18n="download">'
        "Télécharger pour Windows</a> · "
        '<a href="https://github.com/Lemniscate-world/LifeTrack" data-i18n="source_link">code source</a>'
        "</div>"
    )
    lines.append("</div>")
    lines.append("")
    sec_no = 0
    for sec in sections:
        if not sec["projects"]:
            continue
        sec_no += 1
        fr_name, en_name, theme_fr, theme_en, sid = section_names(sec)
        anchor = sec.get("anchor", "bloc-" + sid)
        lines.append(f'<!-- {sec["name"]} -->')
        lines.append(f'<section class="section-block" id="{anchor}">')
        lines.append('<div class="sec-head">')
        lines.append(f'  <span class="sec-no">{sec_no:02d}</span>')
        lines.append(f'  <h2><span {bi_attr(fr_name, en_name)}>{esc(fr_name)}</span></h2>')
        lines.append(f'  <span class="sec-count">· {len(sec["projects"])}</span>')
        lines.append("</div>")
        if theme_fr:
            lines.append(bi_text(theme_fr, theme_en, tag="p", cls="section-theme"))
        lines.extend(table_html(sec["projects"], sec))
        lines.append("</section>")
        lines.append("")

    lines.append('<div class="notice" id="discord">')
    lines.append(
        '  <div><strong data-i18n="community_title">Communauté Discord lambda-Section</strong>'
        '<p data-i18n="community_text">Des salons par projet et des nouvelles concrètes. '
        "Le lien d’invitation est à ajouter dans le registre des projets.</p></div>"
    )
    lines.append("</div>")
    lines.append("")
    lines.append("</section>")
    lines.append("")
    lines.append('<footer class="footer">')
    lines.append("  <p>λ lambda-Section &copy; 2026</p>")
    lines.append(
        '  <p><span data-i18n="footer_compiled">Mis à jour automatiquement depuis le registre des projets</span> · '
        '<a href="https://github.com/Lemniscate-world/kuro-rules">kuro-rules</a> · '
        '<a href="https://github.com/Lemniscate-world">GitHub</a></p>'
    )
    lines.append("</footer>")
    lines.append("</main>")
    lines.append(script_html())
    lines.append("</body>")
    lines.append("</html>")

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # SEO: sitemap + robots + og:image
    try:
        base = "https://lemniscate-world.github.io/Lemniscate-world/"
        sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        sm.append(f"<url><loc>{base}</loc></url>")
        sm.append(f"<url><loc>{base}sections/</loc></url>")
        sm.append(f"<url><loc>{base}blog/</loc></url>")
        for s_ in sections:
            if not s_["projects"]:
                continue
            sid_ = section_sid(s_["name"])
            if sid_ and sid_ != "0":
                sm.append(f"<url><loc>{base}sections/s-{sid_}/</loc></url>")
        sm.append("</urlset>")
        output_path.parent.joinpath("sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
        output_path.parent.joinpath("robots.txt").write_text(
            "User-agent: *\nAllow: /\nSitemap: " + base + "sitemap.xml\n", encoding="utf-8"
        )
        try:
            import subprocess as _sp
            g = Path(__file__).resolve().parent / "gen_og_image.py"
            _sp.run(["python", str(g), "--out", str(output_path.parent / "assets" / "og.png")], timeout=60)
        except Exception:
            pass
    except Exception:
        pass

    generate_section_worlds(sections, updated_date, output_path.parent, updated_date_en)


def generate_section_worlds(sections, updated_date, base_dir: Path, updated_date_en=None):
    """Genere un monde par section: sections/s-1/index.html etc. — monochrome, FR/EN."""
    updated_date_en = updated_date_en or updated_date
    taglines = i18n.TAGLINES
    sections_dir = base_dir / "sections"
    sections_dir.mkdir(parents=True, exist_ok=True)
    idx_sections = [s for s in sections if s["projects"]]
    idx_total = sum(len(s["projects"]) for s in idx_sections)
    idx_active = sum(
        1 for s in idx_sections for p in s["projects"]
        if p["status"].strip().lower() == "actif"
    )
    idx_lines = [
        '<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        "<title>λ lambda-Section — Sections du studio</title>",
        f"<style>{CSS}</style>",
        '<script>try{if(localStorage.getItem("kuro-lang")==="en")'
        'document.documentElement.lang="en"}catch(e){}</script>',
        "</head>",
        f'<body data-title-fr="{esc("λ lambda-Section — Sections du studio")}" '
        f'data-title-en="{esc("λ lambda-Section — Studio sections")}">',
        topbar("../"),
        '<main class="wrap">',
        '<header class="hero">',
        '<div class="hero-grid">',
        '<div class="hero-copy">',
        '<p class="over" data-i18n="worlds_over">Tous les domaines du studio, en un coup d\'œil</p>',
        '<h1 data-i18n="worlds_title">Sections du studio</h1>',
        '<p class="standfirst" data-i18n="worlds_standfirst">'
        "Chaque partie du studio, avec ses projets et leur avancement réel.</p>",
        '<p class="colophon" style="margin-top:20px;">'
        + bi_text(f"Mis à jour le {updated_date}", f"Updated on {updated_date_en}")
        + ' · <a href="../" data-i18n="back_registry">retour au portfolio</a></p>',
        "</div>",
        '<aside class="hero-panel">',
        '  <div class="panel-top"><span data-i18n="panel_label">Registre vivant</span>'
        '<span class="panel-live"><span class="live-dot"></span>'
        '<span data-i18n="panel_freshness">mis à jour chaque jour</span></span></div>',
        f'  <div class="panel-big"><span class="panel-num">{len(idx_sections)}</span>'
        '<span class="panel-unit" data-i18n="panel_sections">sections</span></div>',
        '  <div class="panel-grid">',
        f'    <div><b>{idx_total}</b><span data-i18n="panel_project_label">projets suivis</span></div>',
        f'    <div><b>{idx_active}</b><span data-i18n="panel_active">actifs vérifiés</span></div>',
        "  </div>",
        '  <div class="panel-foot"><span data-i18n="panel_footer_left">λ — Portfolio public</span>'
        "<span>FR / EN</span></div>",
        "</aside>",
        "</div>",
        "</header>",
        '<div class="world-grid">',
    ]
    for sec in sections:
        if not sec["projects"]:
            continue
        fr_name, en_name, _, _, sid = section_names(sec)
        tagline_fr = taglines["fr"].get(sid, "")
        tagline_en = taglines["en"].get(sid, "")
        proj_count = len(sec["projects"])
        avg = sum(p["pct"] for p in sec["projects"]) // proj_count if proj_count else 0
        idx_lines.append(f'<a class="world-card" href="s-{sid}/">')
        idx_lines.append(f'  <div class="world-id">S-{sid.upper()}</div>')
        idx_lines.append(f'  <div class="world-title" {bi_attr(fr_name, en_name)}>{esc(fr_name)}</div>')
        if tagline_fr:
            idx_lines.append(
                f'  <div class="world-tagline" {bi_attr(tagline_fr, tagline_en)}>{esc(tagline_fr)}</div>'
            )
        idx_lines.append(
            f'  <div class="world-meta">{proj_count} <span data-i18n="projects">projets</span>'
            f' · {avg}% <span data-i18n="avg">moyen</span></div>'
        )
        idx_lines.append("</a>")
    idx_lines.append("</div>")
    idx_lines.append(
        '<footer class="footer"><p>λ lambda-Section &copy; 2026</p>'
        '<p><a href="../" data-i18n="back">Registre</a></p></footer>'
    )
    idx_lines.append("</main>")
    idx_lines.append(script_html())
    idx_lines.append("</body></html>")
    (sections_dir / "index.html").write_text("\n".join(idx_lines), encoding="utf-8")

    for sec in sections:
        if not sec["projects"]:
            continue
        fr_name, en_name, theme_fr, theme_en, sid = section_names(sec)
        tagline_fr = taglines["fr"].get(sid, "")
        tagline_en = taglines["en"].get(sid, "")
        sec_dir = sections_dir / f"s-{sid}"
        sec_dir.mkdir(parents=True, exist_ok=True)
        title_fr = f"{fr_name} — Section S-{sid}"
        title_en = f"{en_name} — Section S-{sid}"
        avg = sum(p["pct"] for p in sec["projects"]) // len(sec["projects"])
        slines = [
            '<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
            f"<title>{esc(title_fr)}</title>",
            f"<style>{CSS}</style>",
            '<script>try{if(localStorage.getItem("kuro-lang")==="en")'
            'document.documentElement.lang="en"}catch(e){}</script>',
            "</head>",
            f'<body data-title-fr="{esc(title_fr)}" data-title-en="{esc(title_en)}">',
            topbar("../../"),
            '<main class="wrap">',
            '<a class="back-link" href="../../" data-i18n="back_registry">retour au portfolio</a>',
            '<header class="hero section-page">',
            '<div class="hero-grid">',
            '<div class="hero-copy">',
            f'<p class="over"><span data-i18n="world">Section</span> S-{esc(sid.upper())}</p>',
            f'<h1 {bi_attr(fr_name, en_name)}>{esc(fr_name)}</h1>',
        ]
        if theme_fr:
            slines.append(bi_text(theme_fr, theme_en, tag="p", cls="section-theme"))
        if tagline_fr:
            slines.append(bi_text(tagline_fr, tagline_en, tag="p", cls="standfirst"))
        slines.extend([
            "</div>",
            '<aside class="hero-panel">',
            '  <div class="panel-top"><span data-i18n="panel_label">Registre vivant</span>'
            '<span class="panel-live"><span class="live-dot"></span><span>FR / EN</span></span></div>',
            f'  <div class="panel-big"><span class="panel-num">{avg}%</span>'
            '<span class="panel-unit" data-i18n="avg">avancement moyen</span></div>',
            '  <div class="panel-grid">',
            f'    <div><b>{len(sec["projects"])}</b><span data-i18n="projects">projets</span></div>',
            f'    <div><b>{sum(1 for p in sec["projects"] if p["pct"] >= 70)}</b>'
            '<span data-i18n="over70">70% et plus</span></div>',
            "  </div>",
            '  <div class="panel-foot"><span data-i18n="panel_footer_left">λ — Portfolio public</span>'
            f"<span>S-{esc(sid.upper())}</span></div>",
            "</aside>",
            "</div>",
            "</header>",
        ])
        slines.extend(table_html(sec["projects"], sec))
        slines.append(
            '<p class="colophon" style="margin-top:24px;">'
            + bi_text(f"Relevé du {updated_date}", f"Snapshot {updated_date_en}")
            + ' · <a href="../../" data-i18n="full_registry">registre complet</a>'
            + ' · <a href="../" data-i18n="nav_worlds">mondes</a></p>'
        )
        slines.append(
            '<footer class="footer"><p>λ lambda-Section &copy; 2026</p>'
            f'<p><span data-i18n="world">Monde</span> S-{sid}</p></footer>'
        )
        slines.append("</main>")
        slines.append(script_html())
        slines.append("</body></html>")
        (sec_dir / "index.html").write_text("\n".join(slines), encoding="utf-8")
    print(f"  Mondes generes: {len([s for s in sections if len(s['projects'])>0])} sections -> sections/s-*/")


def sync_readme(sections, readme_path=None):
    """Auto-sync README.md profile header + percentages from Epingle (R51/R80).

    - Header: total projects / active sections counts
    - Architecture table: every 'Name (X%)' replaced with Epingle pct if name exists
    - Focus badges: '**[X% - Status]**' updated per project
    Preserves curation (does not add/remove projects), only updates numbers.
    """
    readme_path = Path(readme_path) if readme_path else LOCAL_README
    if not readme_path.exists():
        print(f"  README not found: {readme_path} — skipping")
        return
    text = readme_path.read_text(encoding="utf-8")
    original = text
    total = sum(len(s["projects"]) for s in sections)
    num_sections = len(sections)

    # Active sections for header (match portfolio)
    active_sections = len([s for s in sections if len(s["projects"]) > 0])
    # Build global map (max pct) for Focus badges, and per-section maps for Architecture
    proj_map = {}
    section_maps = {}  # key: normalized section id -> {project_lower -> pct}
    for s in sections:
        sec_key = s["name"].lower()
        # Extract section number e.g. "1", "4", "15", "tiers"
        m_sec = re.search(r'section-(\d+)', sec_key)
        sec_id = m_sec.group(1) if m_sec else ("tiers" if "tiers" in sec_key else sec_key)
        if sec_id not in section_maps:
            section_maps[sec_id] = {}
        for p in s["projects"]:
            key = p["name"].lower().strip()
            existing = proj_map.get(key)
            if existing is None or p["pct"] > existing[0]:
                proj_map[key] = (p["pct"], p["status"])
            # per-section
            sec_existing = section_maps[sec_id].get(key)
            if sec_existing is None or p["pct"] > sec_existing[0]:
                section_maps[sec_id][key] = (p["pct"], p["status"])
    # Map README S-1b/c -> S-1, S-15 etc.
    def sec_id_for_readme_line(line):
        m = re.search(r'\*\*S-(\d+)([a-z]?)', line)
        if m:
            base = m.group(1)
            # S-1b/c -> S-1
            if base == "1":
                return "1"
            return base
        if "Tiers" in line or "Externe" in line:
            return "tiers"
        return None

    # 1. Header counts: > **31 projets · 15 sections -> use active_sections
    text = re.sub(
        r'> \*\*\d+\s+projets\s+·\s+\d+\s+sections',
        f'> **{total} projets \u00b7 {active_sections} sections',
        text
    )

    # 2. Architecture table 'Name (X%)' or '[Name](url) (X%)' - per-section aware.
    # Regex handles BOTH plain names (OpenQuant (64%)) and markdown links
    # ([NeuralDBG](https://...) (87%)) — the old word-only regex missed links.
    pct_re = re.compile(r"(\[[^\]]+\]\([^)]+\)|[A-Za-z][A-Za-z0-9&./ _'-]*?)\s*\((\d+)%([^)]*)\)")

    def _project_name(label):
        m_link = re.match(r'^\[([^\]]+)\]', label)
        return (m_link.group(1) if m_link else label).strip()

    def _replace_pct(line, lookup):
        def repl_arch_per(m):
            label = m.group(1)
            key = _project_name(label).lower()
            entry = lookup.get(key)
            if entry:
                return f'{label} ({entry[0]}%{m.group(3)})'
            return m.group(0)
        return pct_re.sub(repl_arch_per, line)

    arch_lines = text.splitlines()
    new_arch_lines = []
    for line in arch_lines:
        if line.startswith("| **S-") and "(" in line and "%" in line:
            sec_id = sec_id_for_readme_line(line)
            sec_map = section_maps.get(sec_id, proj_map) if sec_id else proj_map
            # Prefer per-section map, fallback global map
            lookup = dict(proj_map)
            lookup.update(sec_map)
            line = _replace_pct(line, lookup)
        new_arch_lines.append(line)
    text = "\n".join(new_arch_lines)

    # 3. Focus badges: line-by-line to avoid DOTALL cross-section bug (AEther -> OpenQuant)
    lines = text.splitlines()
    fixed_lines = []
    for line in lines:
        if '](' in line and '% -' in line and '**[' in line:
            m_proj = re.search(r'\[([^\]]+)\]\(https://github\.com', line)
            if m_proj:
                key = m_proj.group(1).lower().strip()
                if key in proj_map:
                    pct, _ = proj_map[key]
                    # Replace only the badge percentage on this line (first occurrence)
                    line = re.sub(r'\[\d+%\s*-\s*', f'[{pct}% - ', line, count=1)
        fixed_lines.append(line)
    text = "\n".join(fixed_lines)

    if text != original:
        readme_path.write_text(text, encoding="utf-8")
        print(f"  README synced: {total} projets, {num_sections} sections, {len(proj_map)} projects mapped")
    else:
        print("  README already in sync")



def inject_analytics(html_dir):
    """S1b: si <html_dir>/analytics.txt contient un code GoatCounter, injecte le script
    dans chaque .html du dossier (recursif) avant </head>. Sinon: aucune trace, rien de fake."""
    code_file = Path(html_dir) / "analytics.txt"
    if not code_file.exists():
        return 0
    code = code_file.read_text(encoding="utf-8").strip()
    if not code or not re.fullmatch(r"[A-Za-z0-9_-]+", code):
        return 0
    tag = f'<script data-goatcounter="https://{code}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>'
    n = 0
    for html in Path(html_dir).rglob("*.html"):
        txt = html.read_text(encoding="utf-8")
        if "goatcounter" in txt or "</head>" not in txt:
            continue
        html.write_text(txt.replace("</head>", "  " + tag + "\n</head>", 1), encoding="utf-8")
        n += 1
    return n

def main():
    args = sys.argv[1:]
    epingle = LOCAL_EPINGLE
    output = LOCAL_OUTPUT
    readme = None

    i = 0
    while i < len(args):
        if args[i] == "--epingle" and i + 1 < len(args):
            epingle = Path(args[i + 1])
            i += 2
        elif args[i] == "--output" and i + 1 < len(args):
            output = Path(args[i + 1])
            i += 2
        elif args[i] == "--readme" and i + 1 < len(args):
            readme = Path(args[i + 1])
            i += 2
        else:
            i += 1

    if not epingle.exists():
        print(f"ERROR: {epingle} not found")
        print("  Usage: python generate_portfolio.py [--epingle path] [--output path] [--readme path]")
        sys.exit(1)

    print(f"Parsing {epingle}...")
    sections = parse_epingle(epingle)
    total = sum(len(s["projects"]) for s in sections)
    print(f"  Found {len(sections)} sections, {total} projects")

    # Truth enrichment before generation (facts from git log)
    truth_info = truth_enrich(sections)
    if truth_info:
        print(f"  Truth enriched: {truth_info['enriched']} projets avec git fact")

    _now = date.today()
    today = _now.strftime("%d %B %Y").replace("January","Janvier").replace("February","Février").replace("March","Mars").replace("April","Avril").replace("May","Mai").replace("June", "Juin").replace("July", "Juillet").replace("August","Août").replace("September","Septembre").replace("October","Octobre").replace("November","Novembre").replace("December","Décembre")
    today_en = _now.strftime("%d %B %Y")
    print(f"Generating {output}...")
    generate(sections, output, today, today_en)
    print(f"  Done — {output}")

    # Auto-sync profile README (R51/R80): explicit --readme (CI) or default local path
    if readme is not None or output == LOCAL_OUTPUT:
        target_readme = readme if readme is not None else LOCAL_README
        print(f"Syncing {target_readme} from Epingle...")
        sync_readme(sections, target_readme)
        if output == LOCAL_OUTPUT:
            n_a = inject_analytics(LOCAL_OUTPUT.parent)
            print(f"  Analytics: {n_a} pages injectees" if n_a else "  Analytics: analytics.txt absent — skip")

    if output == LOCAL_OUTPUT:
        print("\nNext: cd ~/Documents/Lemniscate-world && git add index.html README.md && git commit -m 'sync' && git push")


if __name__ == "__main__":
    main()
