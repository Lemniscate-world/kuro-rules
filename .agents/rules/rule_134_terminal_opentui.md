---
name: rule-134-terminal-opentui
description: 'Interfaces terminales : OpenTUI obligatoire, lifecycle/destroy, tests
  createTestRenderer, legacy a migrer'
trigger: always
scope: company
priority: 3
status: active
---

<!-- Generated from rules/rule_134_terminal_opentui.md — DO NOT EDIT. scope=company priority=3 status=active -->

# RULE 134: Interfaces terminales — OpenTUI par défaut — MANDATORY

## Problem

Les interfaces terminales Kuro étaient dispersées : menus Python stdlib
(ancien `scripts/kuro_tui.py`, migré vers `apps/kuro-tui`), Xenon ANSI maison
(`src/kuro_dashboard/tui.py`), variante Textual opt-in
(`src/kuro_dashboard/tui_textual.py`). Chaque nouvel outil réinventait son
rendu, ses raccourcis clavier et ses tests ; la dette s'accumule et
l'expérience varie d'un écran à l'autre. OpenTUI (https://opentui.com)
fournit un moteur natif Zig, la mise en page Flexbox, des composants
clavier/souris et un rendu testable en mémoire, déjà utilisé en production
par OpenCode.

## Rule

Construire toute interface terminale Kuro (TUI) avec OpenTUI.

### 1. Standard unique

- Nouvelle TUI (menu interactif, dashboard live, écran plein terminal,
  formulaire clavier/souris) : OpenTUI obligatoirement.
- Choisir le binding selon le projet : `@opentui/core` (TypeScript impératif,
  défaut), `@opentui/react` ou `@opentui/solid` pour une application à état,
  crate Rust `opentui` si aucun runtime JavaScript n'est disponible.
- Interdit pour une nouvelle TUI : ANSI/`input()` fait main, `curses`,
  `urwid`, `Textual`, `Rich`/`questionary`/`inquirer`/`blessed`/`ink`.
- Une CLI linéaire (flags + sortie texte parsable, sans écran interactif)
  n'est pas une TUI : elle reste en argparse/texte et n'a pas à migrer.

### 2. Runtime et installation

- `@opentui/core` exige Bun >= 1.3.14 (recommandé) ou Node.js >= 26.4.0
  (ESM + `--experimental-ffi`) ; Windows arm64 : Bun >= 1.4.0.
- Installer dans le projet : `bun add @opentui/core` (ou `@opentui/react`,
  `@opentui/solid`).
- Exception explicite seulement si l'hôte cible n'a ni Bun ni Node
  compatible : documenter la raison et l'alternative retenue dans le
  PR/commit.

### 3. Cycle de vie et robustesse

- Créer le renderer via `createCliRenderer()` et appeler `renderer.destroy()`
  dans un `finally` sur TOUTE sortie (touche q, Ctrl+C, EOF, erreur) : le
  terminal doit être restauré.
- Prévoir un mode non-TTY (pipe, CI, cron) : une frame texte ou une sortie
  simple, jamais de boucle infinie ni de crash.
- Rester lisible et utilisable en 80x24 et après redimensionnement.

### 4. Tests

- Tester le rendu avec `createTestRenderer()` de `@opentui/core/testing`
  (rendu en mémoire, assertions/snapshots) — pas uniquement à la main.
- Vérifier au minimum : démarrage, touche quitter, `destroy()` (terminal
  restauré), mode non-TTY.

### 5. Legacy et migration

- Exemple de référence migré : `apps/kuro-tui` (OpenTUI + Bun, tests
  `createTestRenderer()`, mode non-TTY) remplace l'ancien
  `scripts/kuro_tui.py` supprimé.
- Legacy restants : `src/kuro_dashboard/tui.py`,
  `src/kuro_dashboard/tui_textual.py`.
- Ne pas ajouter de fonctionnalité TUI dans ces fichiers legacy ; toute
  nouvelle fonctionnalité ou refonte passe par OpenTUI.
- Migration progressive écran par écran avec parité fonctionnelle et tests ;
  supprimer l'ancien module une fois migré (pas de double maintenance).

### 6. Serveur et langues

- Sur le serveur `gad@192.168.1.84`, `kuro-tui` s'ouvre par défaut dans toute
  session shell interactive (bloc `kuro-tui-default` dans `~/.bashrc`) ;
  `KURO_NO_TUI=1` désactive l'ouverture (scripts/agents), `KURO_TUI_LANG=en`
  choisit l'anglais (défaut `fr`).
- L'installation serveur est reproductible via
  `scripts/install_kuro_tui_server.sh` (Bun + `bun install` + `~/bin/kuro-tui`
  + bloc `.bashrc` idempotent).
- Toute TUI Kuro expose au minimum FR et EN : `--lang fr|en`, détection
  `KURO_LANG`/`LANG`, bascule clavier `l` en direct, libellés et titres
  traduits (pas de texte français codé en dur dans l'UI anglaise).

## Référence

- Documentation : https://opentui.com/docs/
- Procédure : `runbooks/opentui-tui.md`
- Implémentation de référence : `apps/kuro-tui`
