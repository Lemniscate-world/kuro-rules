---
type: decision
scope: company
applies_to: ["rules/rule_134_terminal_opentui.md", "runbooks/opentui-tui.md", "apps/kuro-tui/", "scripts/install_kuro_tui_server.sh", "src/kuro_dashboard/tui.py", "src/kuro_dashboard/tui_textual.py"]
why: standard unique OpenTUI pour toutes les interfaces terminales Kuro (demande explicite du 2026-12-30)
promote_to_rule: true
---

# 2026-12-30 — OpenTUI standard des interfaces terminales (R134)

## Decision

- Toute nouvelle TUI Kuro utilise OpenTUI (https://opentui.com) :
  `@opentui/core`, `@opentui/react` ou `@opentui/solid`, ou le crate Rust
  `opentui` si aucun runtime JS n'est disponible.
- Interdit pour une nouvelle TUI : ANSI/`input()` maison, curses, urwid,
  Textual, Rich, questionary, inquirer, blessed, ink.
- Runtime : Bun >= 1.3.14 (recommande) ou Node >= 26.4.0 avec
  `--experimental-ffi` ; Windows arm64 : Bun >= 1.4.0.
- `createCliRenderer()` + `renderer.destroy()` dans un `finally` sur toute
  sortie ; mode non-TTY obligatoire ; tests via `createTestRenderer()` de
  `@opentui/core/testing`.

## How to apply

- Lire `rules/rule_134_terminal_opentui.md` avant toute TUI ou refonte.
- Procedure et exemples : `runbooks/opentui-tui.md`.
- Premier ecran migre : `apps/kuro-tui` (remplace `scripts/kuro_tui.py`
  supprime) — Bun + `@opentui/core`, tests `bun test` via
  `createTestRenderer()`, mode non-TTY texte.
- UI bilingue FR/EN : `--lang fr|en`, `KURO_LANG`/`LANG`, touche `l` (bascule
  en direct), `i18n.ts` porte tous les libelles/titres/statuts. Layout
  responsive : menu reduit avec scroll indicator sous 24 lignes, padding
  sortie, aides courtes, PgUp/PgDn defilent.
- Serveur `gad@192.168.1.84` : Bun installe, `~/bin/kuro-tui` et bloc
  `.bashrc` `kuro-tui-default` (interactif + TTY seulement) ouvrent le TUI par
  defaut en FR ; `KURO_NO_TUI=1` desactive, `KURO_TUI_LANG=en` passe en EN.
  Installateur : `scripts/install_kuro_tui_server.sh`.
- Legacy restants a migrer progressivement (ne pas y ajouter de
  fonctionnalite) : `src/kuro_dashboard/tui.py`,
  `src/kuro_dashboard/tui_textual.py`.
