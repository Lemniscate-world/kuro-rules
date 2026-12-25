#!/usr/bin/env python3
"""K001 — compression des regles kuro-rules (experience labo 005).

Produit une branche candidate de compression, sans toucher a l'evaluateur
fige (`evals/eval_rules.py`). La source de verite reste les regles d'origine
de la branche de depart ; ce script transforme `rules/rule_*.md` en place et
ecrit l'archive de progressive disclosure.

3 configurations :
  c1-normalize   : normalisation mecanique (espaces, ornements markdown,
                   lignes vides, separateurs de table conserves).
  c2-archive     : c1 + sections non normatives (Problem/Purpose/Rationale/
                   References/Violation Examples/Solution/Sanction/Exemples/
                   Fichiers associes/...) et pieds de metadonnees deplaces
                   dans `rules/_details_2026-12-25.md`.
  c3-progressive : c2 + tables compactees (pipes externes retires) + blocs
                   de code > 8 lignes tronques (queue archivee) + details
                   operationnels R94 archives (progressive disclosure).

Aucune information n'est perdue : tout ce qui sort du flux injecte est
recopie dans l'archive (zero perte), et les sections normatives principales
restent dans `rules/`.

Usage :
  python scripts/compress_rules.py --config c3-progressive \
      [--archive rules/_details_2026-12-25.md]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"
DEFAULT_ARCHIVE = ROOT / "rules" / "_details_2026-12-25.md"

DROP_RE = re.compile(
    r"^(Problem|Purpose|Rationale|References|Violation Examples|Solution|Sanction|"
    r"Fichiers associés|Exemple|Examples|Pourquoi|Contexte|Background|Notes?|"
    r"Historique|Changelog)\b",
    re.IGNORECASE,
)
# Details operationnels/historiques de R94 : deplaces hors du flux injecte,
# conserves dans l'archive (progressive disclosure, pas de perte).
C3_EXTRA_RE = re.compile(
    r"^(Plan X free|Buffer gratuit|Moteur posts|Stratégies de post par projet|"
    r"Compte par projet|Discord)\b",
    re.IGNORECASE,
)
FOOTER_START_RE = re.compile(
    r"^\*\*(Created|Créée|Creée|Mise à jour|Source|Applies to|Status|Trigger|"
    r"Project Scope|Déclencheur|Application|Associée|Pairs with|Next Phase)\b",
    re.IGNORECASE,
)
ENFORCEMENT_RE = re.compile(r"^\*\*Enforcement\b", re.IGNORECASE)
HEAD_RE = re.compile(r"(?m)^(#{1,2})\s+(.+)$")
CODE_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
CODE_KEEP_LINES = 8


def top_blocks(text: str) -> list[tuple[str, str]]:
    """Decoupe en blocs de niveau 1-2 (les H3+ restent dans leur parent)."""
    matches = list(HEAD_RE.finditer(text))
    if not matches:
        return [("", text)]
    blocks: list[tuple[str, str]] = []
    if matches[0].start() > 0:
        blocks.append(("", text[: matches[0].start()]))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        blocks.append((m.group(2).strip(), text[m.start():end]))
    return blocks


def archive_sections(name: str, text: str, extra_re: re.Pattern[str] | None) -> tuple[str, list[str]]:
    kept: list[str] = []
    archived: list[str] = []
    for heading, block in top_blocks(text):
        if heading and (DROP_RE.match(heading)
                        or (extra_re is not None and extra_re.match(heading))):
            archived.append(f"## {name} — {heading}\n\n{block.strip()}\n")
        else:
            kept.append(block)
    return "".join(kept), archived


def archive_footer(name: str, text: str) -> tuple[str, list[str]]:
    """Deplace le bloc de metadonnees de fin (Created/Trigger/Applies to/...).

    La ligne **Enforcement** est conservee dans la regle (normative) mais
    aussi recopiee dans l'archive pour tracabilite.
    """
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if FOOTER_START_RE.match(line.strip()):
            start = i
            break
    if start is None:
        return text, []
    footer = lines[start:]
    kept = [l for l in footer if ENFORCEMENT_RE.match(l.strip())]
    archived = [f"## {name} — footer\n\n" + "\n".join(footer).strip() + "\n"]
    return "\n".join(lines[:start] + kept).rstrip() + "\n", archived


def cap_code_blocks(text: str, name: str) -> tuple[str, list[str]]:
    overflow: list[str] = []

    def repl(m: re.Match[str]) -> str:
        block = m.group(0)
        lines = block.splitlines()
        if len(lines) <= CODE_KEEP_LINES + 2:
            return block
        opening, content, closing = lines[0], lines[1:-1], lines[-1]
        keep = content[:CODE_KEEP_LINES]
        tail = content[CODE_KEEP_LINES:]
        overflow.append(
            f"## {name} — code overflow\n\n"
            "```text\n" + "\n".join(tail) + "\n```\n"
        )
        note = f"... [{len(tail)} lignes archivees : rules/_details_2026-12-25.md]"
        return "\n".join([opening, *keep, note, closing])

    return CODE_BLOCK_RE.sub(repl, text), overflow


def compact_table_line(line: str) -> str:
    """Retire les pipes externes et les espaces inutiles autour des cellules."""
    if not (line.startswith("|") or line.endswith("|")):
        return line
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return " | ".join(cells).strip()


def normalize(text: str, compact_tables: bool = False) -> str:
    out: list[str] = []
    prev = None
    in_fence = False
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            # Contenu de bloc de code : on garde l'indentation et les
            # caracteres significatifs (**kwargs, backticks, diagrammes).
            if not stripped:
                continue
            line = raw.rstrip()
            if line == prev:
                continue
            out.append(line)
            prev = line
            continue
        line = stripped
        if not line or line in ("---", "***", "___"):
            continue
        line = line.replace("**", "").replace("`", "")
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            continue
        if compact_tables:
            line = compact_table_line(line)
        if line == prev:
            continue
        out.append(line)
        prev = line
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="K001 compression des regles")
    ap.add_argument("--config", choices=["c1-normalize", "c2-archive", "c3-progressive"], required=True)
    ap.add_argument("--archive", default=str(DEFAULT_ARCHIVE))
    args = ap.parse_args(argv)

    archive_path = Path(args.archive)
    archive_parts: list[str] = [
        "# Details des regles — archive K001 (2026-12-25)\n",
        "",
        "Sections non normatives et details operationnels retires du flux injecte "
        "par la candidate K001. Le contenu n'est pas perdu : il reste consultable "
        "ici (progressive disclosure).\n",
        "",
    ]
    touched = 0
    for path in sorted(RULES_DIR.glob("rule_*.md")):
        original = path.read_text(encoding="utf-8")
        text = original
        if args.config in ("c2-archive", "c3-progressive"):
            extra_re = C3_EXTRA_RE if args.config == "c3-progressive" else None
            text, archived = archive_sections(path.name, text, extra_re)
            archive_parts.extend(archived)
            text, footer_archive = archive_footer(path.name, text)
            archive_parts.extend(footer_archive)
        if args.config == "c3-progressive":
            text, overflow = cap_code_blocks(text, path.name)
            archive_parts.extend(overflow)
        compressed = normalize(text, compact_tables=args.config == "c3-progressive")
        if not compressed.strip() or len(compressed.splitlines()) < 3 or not re.search(r"^#+\s", compressed, re.M):
            raise SystemExit(f"{path.name}: compression invalide (moins de 3 lignes ou sans heading)")
        if compressed != original:
            path.write_text(compressed, encoding="utf-8", newline="\n")
            touched += 1

    if args.config in ("c2-archive", "c3-progressive"):
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        archive_path.write_text("\n".join(archive_parts).rstrip() + "\n", encoding="utf-8", newline="\n")
    print(
        f"[k001] config={args.config} fichiers_modifies={touched} "
        f"archive={archive_path if args.config != 'c1-normalize' else 'aucune'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
