---
name: rule-137-docs-autosync
description: 'Docs auto-synchronisees : hook post-commit + cron KuroDocsSync, README/docs/CHANGELOG
  toujours a jour, releases tracees'
trigger: always
scope: company
priority: 3
status: active
---

<!-- Generated from rules/rule_137_docs_autosync.md — DO NOT EDIT. scope=company priority=3 status=active -->

# RULE 137: Documentation auto-synchronisée — README, docs, CHANGELOG & releases — MANDATORY

## Problem

Un README, un dossier `docs/` ou un `CHANGELOG.md` qui n'est mis à jour que
« quand on y pense » dérive en quelques semaines : fonctionnalités disparues,
versions incohérentes, setups introuvables, nouveaux arrivants bloqués. La règle
R131 dit ce qu'il faut faire ; R137 garantit que c'est fait **automatiquement,
pour tous les projets**, après chaque modification et à chaque release.

## Rule

Chaque dépôt Git d'un projet sous `~/Documents` maintient automatiquement sa
documentation : **README.md**, **docs/README.md** et **CHANGELOG.md** sont
toujours présents et à jour, sans intervention manuelle.

### 1. Blocs gérés (seule zone réécrite automatiquement)

Le script `scripts/docs_autosync.py` ne réécrit que les blocs délimités par :

```markdown
<!-- kuro-docs:start -->
... snapshot factuel : description, version + source, stack, commandes,
dernière release/tag, dernier changement, liens docs ...
<!-- kuro-docs:end -->
```

- Le texte écrit à la main autour des marqueurs n'est **jamais** écrasé.
- Si `README.md`, `docs/README.md` ou `CHANGELOG.md` manque, le script crée un
  squelette propre à partir des faits détectés (package.json, pyproject.toml,
  Cargo.toml, VERSION, tauri.conf.json, scripts npm, tests, etc.).
- `docs/README.md` est un index auto-mis à jour de toutes les pages `docs/**/*.md`.
- `CHANGELOG.md` doit toujours contenir `## [Unreleased]` ; si un tag de release
  n'a pas de section correspondante, le script la génère depuis les commits
  depuis le tag précédent.

### 2. Après chaque modification : hook post-commit

Le hook Git `post-commit` (template `templates/git-hooks/post-commit.sh`,
déployé par `python scripts/install_hooks.py --upgrade`) exécute :

```sh
python scripts/docs_autosync.py --repo <repo> --apply --staged
```

puis amende le commit fraîchement créé avec les fichiers docs modifiés
(`README.md`, `docs/README.md`, `CHANGELOG.md`) : **la doc est dans le même
commit que le code**. Le hook est sans effet sur les merges, rebases,
cherry-picks, et se protège de la récursion.

### 3. Quotidiennement : tâche planifiée KuroDocsSync

- Script : `python scripts/docs_autosync.py --apply --commit --push`
- Tâche Windows : **`KuroDocsSync`**, tous les jours à **06:15** (créée par
  `scripts/Install-KuroScheduledTask.ps1`, présente dans `HIDDEN_TASKS` de
  `kuro_doctor.py`).
- Le mode auto-commit est sûr : il ne touche jamais un dépôt dont l'arbre de
  travail suivi est sale, ne pousse que sur une branche dont l'upstream est
  exactement synchronisé, et ne commite que les fichiers docs gérés
  (`docs: auto-sync README and docs`, `--no-verify`).
- Les dépôts sales ou divergents sont signalés dans le log et rattrapés par le
  hook post-commit au prochain commit, ou par le prochain run une fois propre.

### 4. Releases et versions (R91)

- La dernière release/tag (`git tag --sort=-creatordate`) apparaît dans le
  snapshot README ; le `CHANGELOG.md` reçoit la section de version manquante.
- Après une release : relancer le sync ou laisser `KuroDocsSync` passer (≤ 24 h).
- Les versions détectées dans `package.json`, `pyproject.toml`, `Cargo.toml`,
  `src-tauri/Cargo.toml`, `tauri.conf.json`, `VERSION` et
  `.release-please-manifest.json` doivent être cohérentes ; toute divergence est
  affichée avec ⚠️ dans le snapshot README.
- Commande release explicite (workflow ou manuelle) :
  `python scripts/docs_autosync.py --repo . --release vX.Y.Z --apply --commit --push`.

### 5. Nouveau projet

Un nouveau dépôt doit avoir `README.md`, `docs/README.md`, `CHANGELOG.md` et le
hook `post-commit`. `docs_autosync.py --repo . --apply` crée les manquants ;
`install_hooks.py` déploie le hook.

## Enforcement

- **VIOLATION** : dépôt sans `README.md`, `docs/README.md` ou `CHANGELOG.md` ;
  README sans bloc `kuro-docs` ; `## [Unreleased]` absent ; snapshot dont la
  version diverge des sources ; release/tag non reflétée après 24 h.
- **VIOLATION** : `KuroDocsSync` absente ou non cachée (R125), hook
  `post-commit` absent là où aucun hook étranger ne l'empêche.
- **VIOLATION** : un setup/release GitHub publié sans README à jour.
- Vérification : `python scripts/docs_autosync.py --root ~/Documents --dry-run`
  doit ne rapporter que des dépôts `clean` ou des skips justifiés (sale,
  upstream absent/divergent).

## Lien avec les règles existantes

- **R131** : documentation propre à mise à jour progressive (définition du
  contenu et des sources de vérité).
- **R91** : intégrité des versions (sources alignées avant release).
- **R117** : rebuild + réinstallation de l'app desktop après modification.
- **R125** : les tâches planifiées doivent être cachées (KuroDocsSync dans
  `HIDDEN_TASKS`).
- **R132** : nettoyage de dépôt (pas de fichiers étrangers suivis, ex. Goblin).
- **R136** : posture co-fondateur (le travail inclut la doc et la release).

## Verification

- [ ] `python scripts/docs_autosync.py --repo <repo> --dry-run` → `clean`.
- [ ] Hook `post-commit` présent et testé sur un dépôt temporaire (commit →
      README/docs/CHANGELOG inclus dans le même commit).
- [ ] `schtasks /Query /TN KuroDocsSync` → tâche prête, planifiée à 06:15.
- [ ] `python scripts/kuro_doctor.py` → `KuroDocsSync` listée dans les tâches
      cachées.
