---
name: rule-135-product-research-radar
description: 'Recherche produit continue : radar hebdo de papiers scientifiques, preuve
  et DOI avant feature comportementale'
trigger: always
scope: company
priority: 3
status: active
---

<!-- Generated from rules/rule_135_product_research_radar.md — DO NOT EDIT. scope=company priority=3 status=active -->

# RULE 135: Product Research Radar — des papiers avant les features — MANDATORY

## Problem

Les produits s'améliorent vite quand les décisions produit sont confrontées à la
littérature scientifique. Sans habitude systématique, la recherche est faite en
rafale au moment d'un lancement puis oubliée : les features de comportement, les
prompts IA, les boucles de motivation et les métriques de rétention sont
inventées à l'intuition au lieu d'être adossées à des preuves.

## Rule

Chaque produit actif a une **veille scientifique continue** et **toute feature
comportementale, IA ou de rétention s'appuie sur au moins un papier pertinent**.

### 1. Radar hebdomadaire (cron)

- Script : `python scripts/product_research_radar.py`
- Tâche planifiée : `KuroResearchRadar` (hebdomadaire, mercredi 08:30).
- Thèmes par produit : `config/product_research_topics.json` (ajouter un bloc
  par produit actif : LifeTrack, NeuroDose, OpenQuant, etc.).
- Le script interroge Crossref (et peut être étendu à OpenAlex/PubMed/arXiv),
  déduplique par DOI, filtre les articles de journal récents (`--days 180` par
  défaut) et écrit :
  - `RESEARCH_MEMORY/product-research-YYYY-MM-DD.md`
  - `RESEARCH_MEMORY/product-research-latest.md`
- Une source en erreur (429, timeout, réseau) est ignorée sans casser le cron ;
  le rapport liste les thèmes sans résultat.

### 2. Avant d'implémenter une feature comportementale / IA

1. Lire le dernier `RESEARCH_MEMORY/product-research-latest.md` (+ le dossier
   `docs/research/` du produit s'il existe).
2. Choisir **≥ 1 papier pertinent** (revue systématique/méta-analyse/RCT >
   étude peer-reviewed > préprint — signaler les préprints).
3. Écrire une fiche courte dans
   `RESEARCH_MEMORY/<projet>-research-papers-YYYY-MM-DD.md` avec :
   - citation exacte (titre, auteurs, année, journal, DOI/URL) ;
   - constat principal en 1-2 phrases ;
   - implication concrète pour le produit ;
   - expérience/métrique pour vérifier l'effet (ou décision de ne pas faire).
4. Relier la décision au backlog (`PLAN.md` / issue / commit). Jamais de
   citation inventée ; ne pas présenter une corrélation comme une causalité.

### 3. Triage hebdomadaire (max 15 min)

Pour chaque produit, retenir au maximum 3 papiers par semaine et les classer :
- **BUILD** : à intégrer tout de suite ;
- **TEST** : hypothèse à expérimenter (N-of-1 ou cohorte interne) ;
- **IGNORE** : hors sujet / preuve trop faible (documenté en une ligne).

### 4. Sources et qualité

- Priorité : PubMed/Crossref/OpenAlex/arXiv (API publiques, sans clé).
- Vérifier DOI + titre + année + auteurs avant citation (API, pas de mémoire).
- Respecter les rate limits (retry/backoff, User-Agent avec contact).
- Ne pas confondre préprint et publication évaluée par les pairs.

## Lien avec les règles existantes

- R81 (Scientific Research Protocol) : protocole de recherche avant toute
  décision d'architecture ou de modèle.
- R75 (Deep Desk Research) : personas, marché, concurrence.
- R69 (Intelligence Harvester) : collecte de sources externes par milestone.

## Vérification

- La tâche `KuroResearchRadar` existe (`schtasks /Query /TN KuroResearchRadar`)
  et son log `logs/kuro-research-radar.log` avance chaque semaine.
- `RESEARCH_MEMORY/product-research-latest.md` a moins de 8 jours.
- Toute feature comportementale majeure cite son papier et son DOI dans la fiche
  de recherche ou le commit.
