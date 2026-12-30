# OpenTUI — interface terminale standard (R134)

Source : https://opentui.com/docs/ — toute nouvelle TUI Kuro passe par OpenTUI.

## Prerequisites

- Bun >= 1.3.14 (recommande) ou Node.js >= 26.4.0 (ESM + `--experimental-ffi`) ;
  Windows arm64 : Bun >= 1.4.0.
- Reseau pour `bun add` (ou cache local).
- Avoir lu `rules/rule_134_terminal_opentui.md`.

## Steps

### 1. Initialiser le projet

```bash
mkdir my-tui && cd my-tui
bun init -y
bun add @opentui/core
```

Remplacer `@opentui/core` par `@opentui/react` ou `@opentui/solid` pour une
application a etat.

### 2. Ecrire l'ecran avec cleanup garanti

```ts
import { TextRenderable, createCliRenderer } from "@opentui/core"

const renderer = await createCliRenderer({ exitOnCtrlC: true })
try {
  renderer.root.add(new TextRenderable(renderer, { content: "Hello, OpenTUI!" }))
  await renderer.idle()
} finally {
  renderer.destroy()
}
```

`createCliRenderer()` est la fabrique recommandee (elle nettoie un renderer
construit si le setup terminal echoue). Apres resolution, le code appelant
possede le renderer et doit appeler `renderer.destroy()` sur chaque sortie.

### 3. Lancer

```bash
bun index.ts
```

Verifier : touches actives, `q` quitte, Ctrl+C restaure le terminal, pas de
tracas au redimensionnement.

### 4. Tester sans terminal

`@opentui/core/testing` expose `createTestRenderer()` : un vrai `CliRenderer`
dont les frames partent vers un puits memoire (pas d'ecriture terminal).
Utiliser aussi `@opentui/keymap/testing` pour les couches de touches.

```ts
import { createTestRenderer } from "@opentui/core/testing"
```

### 5. Mode non-TTY

Si stdout/stdin n'est pas un TTY (pipe, CI, cron), afficher une frame texte
simple ou une sortie ligne et sortir — jamais de boucle interactive.

## Verification

- `bun index.ts` dans un vrai terminal : rendu, clavier, `q`/Ctrl+C.
- Test automatise avec `createTestRenderer()` (frame text, styled spans).
- Mode pipe : `bun index.ts | cat` sort sans bloquer.
- Ancien module supprime si l'ecran a ete migre (pas de double maintenance).

## Exemple de reference : apps/kuro-tui

Migration de l'ancien menu `scripts/kuro_tui.py` (12 actions Python) :

```powershell
cd apps/kuro-tui
bun install
bun start        # TUI interactive (OpenTUI)
bun start -- --lang en
bun test         # tests createTestRenderer + runner
bun x tsc --noEmit
```

En mode non-TTY (pipe, CI), `bun index.ts` affiche le menu texte une fois et
sort. Le code est decoupe en `menu.ts` (actions/commandes), `i18n.ts`
(libelles FR/EN), `runner.ts` (subprocess + timeout + troncature 6000 chars),
`app.ts` (UI OpenTUI + layout responsive 80x24), `index.ts` (entree + mode
non-TTY).

Langues : FR par defaut, `--lang en`, `KURO_LANG`/`LANG` (prefixe `en`/`fr`),
touche `l` pour basculer en direct (menu, titres, aides et statut traduits).

## Serveur : ouverture par defaut

```bash
ssh gad@192.168.1.84                             # lance kuro-tui (fr)
KURO_NO_TUI=1 ssh gad@192.168.1.84                # shell seul, sans TUI
KURO_TUI_LANG=en ssh gad@192.168.1.84             # TUI en anglais
ssh gad@192.168.1.84 '~/bin/kuro-tui --lang en'   # commande explicite
```

Installation reproductible sur le serveur :

```bash
cd ~/kuro-rules && bash scripts/install_kuro_tui_server.sh
```

Le script installe Bun dans `~/.bun/bin`, fait `bun install --frozen-lockfile`,
cree `~/bin/kuro-tui` et ajoute le bloc idempotent `kuro-tui-default` a
`~/.bashrc` (shell interactif + TTY uniquement ; `KURO_NO_TUI=1` et
`KURO_TUI_DONE=1` protegent les scripts et shells imbriques).
