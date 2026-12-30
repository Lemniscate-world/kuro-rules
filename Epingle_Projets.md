# Épinglé Projets — Portfolio lambda-Section

> **Dernière mise à jour** : 2026-09-21 (14 projets réintégrés au total : +8 sans-remote OWNED présumés — Oblivion, Haki, KnowledgeOS, DevisPro, OpenCMO, bodydouble, driftscape, LifeStack — R80/R85/R87)
> **Source** : `~/Documents/kuro-rules/Epingle_Projets.md`
> **Méthode** : Audit live — git log + tests vérifiés (R85 + R86)

---

## ⚡ Livrables Mensuels — Ne Jamais Oublier (R90)

> Ces projets ont des engagements récurrents. Tout agent IA DOIT vérifier leur statut
> à chaque session portfolio ou session sur l'un de ces projets.
> Voir `rules/rule_90_livrables_mensuels.md`.

| Projet | Section | Livrable | Fréquence | Partie prenante |
|--------|---------|----------|-----------|-----------------|
| **OpenQuant** | λ-2 | Modèle de trading (backtest validé) | ~1 tous les 2 mois (5/an) | Interne |
| **DevDemeterDAO** | Externe | Governance report / release | Mensuel | Demeter Labs |
| **Constant_Yield** | Externe | Protocol milestone / audit | Mensuel | Demeter Labs |
| **XP_Farming_System** | Externe | Contribution tracking release | Mensuel | Demeter Labs |
| **Hermes** | λ-4 | Validation terrain update | Mensuel | Commerçants Lomé |

---

## Liens

- **🌐 Portfolio Dashboard** : [lemniscate-world.github.io/Lemniscate-world](https://lemniscate-world.github.io/Lemniscate-world/) (auto-généré depuis ce fichier)
- **Liste Google Doc** : [Google Doc](https://docs.google.com/document/d/1PGyC-3tWttGNy-hpDLSWdRqEa1CKrsEAj1TkmdL7iRw/edit) (miroir manuel)
- **Organisation GitHub** : [LambdaSection](https://github.com/LambdaSection)
- **Work Calendar Team** : [Google Doc](https://docs.google.com/document/d/15kyBC9w7NM5bIHkEw5qQv7zLRulgfcyj9iIoFUVkXds/edit)

---

## λ-Section-1 — User Lambda Enter Real AI

> AI, Réseaux de Neurones

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **NeuralDBG** |  45%  | Actif | Debugger causal pour PyTorch. 309 tests (92.6% coverage), 10 bugs catalogués, 3 PRs upstream (BUG-002 varlen_attn, BUG-006 svdvals, BUG-008 normalize). PR Gate system déployé (6 gates). v1.3.2 sur PyPI. Engine 45 tests. Neural-Agent pipeline CPU validé. Merge rate upstream: 0% — objectif: 1ère PR mergée. |
| **NeuralDBG-Engine** |  29%  | Actif | Moteur causal propriétaire. v1.0.0 packagé (GitHub Packages). 45 tests (API contract, gradient, activation, data, coupling, full pipeline). Drop-in upgrade pour NeuralDBG. |
| **Neural-Agent** |  37%  | Actif | Agent auto-correcteur pour entraînement RN. 87 tests, pipeline CPU validé (tiny-gpt2 + LoRA, 5 steps). Règle MHA wired. Modèle pas encore entraîné (Kaggle notebook prêt). Boucle fermée : NeuralDBG → Diagnostic → Fix. |
| **Aladin** | 40% | Actif | Architecture Transformer & recherche LLM. |
| **Astral** |  5%  | En Pause | Multi-repo intelligence avec client Hindsight. Data Gravity moat implémenté, Next.js MVP. |
| **DataLint** |  7%  | En Pause | Gouvernance kuro-rules + validation ML. 4 tests. Alignement sync-rules.ps1 avec projects.txt, workspace audit. R105 (Multi-Repo) + R87 (Ownership) déployées. 54 projets scannés. |
| **Odin** |  7%  | En Pause | Fork/customisation d'Open Interpreter — exécution locale de code (Python, JS, Shell) via LLM. 1 test. Dernier merge upstream: PR #1686. |
| **NeuroDose** |  27%  | Actif | Cognitive Supplement Tracker & Visualizer. Optimisation santé cognitive via modélisation pharmacocinétique. |
| **Aquarium** |  2%  | Prototypage | IDE visuel (Tauri) pour NeuralDBG. MVP livré, dormant. Export JSON + 14 tests Aquarium. |
| **Damon** |  0%  | Nouveau | OS Amélioré basé sur Arch Linux. |
| **Metatron** |  2%  | Prototypage | Multi-language debugger with abductive reasoning. Motto : « Buy time ». |
| **TokenWise** |  1%  | En Pause | Analyse et réduction du coût par tokens utilisés. Phase validation Credibility Acceleration. |
| **Prompt2Model** | 0% | Validation | Génération automatique de modèles ML à partir de descriptions textuelles. Phase validation Credibility Acceleration. |
| **Automatons** |  5%  | En Pause | Agent orchestration and automation framework. |
| **Onlook** | 0% | Prototypage | Visual monitoring / observability tool. |
| **Verbose** |  0%  | En Pause | Logging / communication tool. |
| Vault |  0%  | Outil | Base de connaissances personnelle (Obsidian). |
| Neural-Again |  0%  | Archive | DSL pour réseaux de neurones. Obsolète, remplacé par Keras/PyTorch + code gen. |
| Neural-Research |  0%  | Archive | Recherches avancées sur les architectures neuronales. |
| NeuralDSL | 0% | Archive | Domain Specific Language for neural networks. |
| NeuralPaper | 0% | Archive | Drafts and research for neural network papers. |
| **Metatron-clean** |  17%  | Actif | Debugger IA qui explique les erreurs en langage clair et suit les régressions. CLI npm, 13 commits 30j. |
| **NeuralPrune** |  0%  | En Pause | Diagnostic de pruning PyTorch non-destructif (neurones morts, redondance, quantification). |
| **github-profile** |  0%  | Outil | README de profil de l'organisation (vitrine portfolio et dashboard). |
| **Oblivion** |  30%  | Actif | IDE Tauri + Monaco à 0 FCFA (routeur multi-providers avec fallback auto, moteur de contexte). 14 commits 30j, 6 fichiers de test. |
| Haki | 0% | Archive | Renommé **Oblivion** le 2026-09-21 (même vision IDE 0 FCFA). Voir Oblivion. |
| **KnowledgeOS** |  5%  | En Pause | « GitHub for the Mind » — graphe de connaissances versionné, offline-first, tuteur IA. |

---

## λ-Section-2 — Quant-Search

> Trading Algorithmique, Modélisation Mathématique de Marchés

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **OpenQuant** |  55%  | Actif | Trading quantitatif avec MiroFish (swarm LLM). 18+ fichiers de test, backtest harness + 1-year Gold validation, NewsAPI integre. v0.3.0-kuro. Phase 4 backtest complete. |
| Console |  2%  | Prototypage | Environnement de développement d'outils de trading quantitatifs et algorithmiques. |

**Objectif 2026 — 5 modèles/an :**
1. Transformer Probabiliste pour Prédiction de Prix
2. Machine Learning pour prédiction des prix d'actifs
3. Modèle de Markov pour détection de changements de régimes

---

## λ-Section-3 — Hackin Life

> Biohacking, Nootropiques, Sport, Discipline par Biologie

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **EchoX** |  12%  | En Pause | SRS avec forgetting curves (PyQt6). Validation L1 complète ($23.9B marché), GUI desktop opérationnelle. 6 tests. Structure Tauri initialisée. |
| **Flow-Regulator** | 5% | Actif | Environnement de productivité premium avec Pomodoro adaptatif, binaural beats, contrôle Philips Hue et focus mode. |
| Charmed |  0%  | Pivot | Projet réveil Spotify ARRÊTÉ (viabilité remise en cause). Phase recherche nouveau problème. |
| Thanatos | 0% | Prototypage | Application mobile mixant entraînements arts martiaux et callisthénie. |
| **LifeTrack** |  38%  | Actif | Desktop habit tracker (Tauri v2 + React 19 + TypeScript). 559 tests, 14 types de donnees, UI pastel. Ollama AI local (Deep Analysis), 7-location auto-backup (Dropbox/OneDrive/Google Drive), urge surfing, habit stacking, mood tracking, N=1 experiments. Multi-OS: Windows MSI + NSIS. v0.3.2. |
| **bodydouble** |  0%  | En Pause | Body doubling libre (alternative Focusmate sans abonnement) : file d'attente + visio WebRTC P2P. MVP. |
| LifeStack |  2%  | Prototypage | Scaffold vide — périmètre à définir. |

> **Note** : NeuroDose est listé dans λ-Section-1 (AI). Son axe biohacking est couvert par le même projet.

---

## λ-Section-4 — G&S Solutions

> Fintech

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **Hermes** |  12%  | Validation | Outil de coordination des livraisons pour commerçants du Grand Lomé, Togo. Landing page + pipeline automation (R84). Branch: validation/landing-deploy. |
| G&S Solutions | 6% | Actif | Fintech en phase de mindmapping. |
| Iroko |  2%  | Prototypage | Fintech. |
| Kapok |  2%  | Prototypage | Insurtech. |
| FCI | 0% | Prototypage | Accounting/Business solution pour client FCI (ex-SOGEXCO). |
| **Epure** |  50%  | Actif | Cabinet d'Ingénierie Hybride IA (Togo, West Africa). Services de conception augmentés par IA. Frontend + backend + CAD service + Electron. Stack: React, TypeScript, Python, FreeCAD. |
| **Forma** |  45%  | Actif | Système agentique de traitement des sinistres assurance (Vision + OCR, RAG sur contrats, validation humaine). v0.12.1, 200+ fichiers de test, 25 commits 30j. |
| **DevisPro** |  0%  | En Pause | Devis et factures en 60 secondes pour artisans (PDF, envoi WhatsApp). |

---

## λ-Section-5 — Eclipse

> Ingénierie Informatique Aérospatiale

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| Bad Bunny | 0% | Prototypage | Bibliothèque pour simulation de propulseurs de fusées en Rust. |

---

## λ-Section-6 — Paranoid

> Développement de jeux vidéo expérimentaux

*(En cours de définition)*

---

## λ-Section-7 — Helium Chain

> Blockchain, Crypto, Finance Décentralisée

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **Helium** |  17%  | Actif | Blockchain Rust avec 4 crates (libp2p, WireGuard, Firecracker). Architecture MVP complète, POC scripts prêts. Recherches stratégiques intégrées. |
| **GALT-Flatcoin-Concept** |  2%  | Prototypage | Concept de flatcoin DeFi (whitepaper draft, stability engine, tranches). 8 docs de conception. |
| POFS | 0% | Prototypage | Proof of Stake / File System research. |

---

## λ-Section-8 — AI8 (Algorithmic Intelligence 8)

> Algorithmes, Structures de Données

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **Dissect** |  17%  | En Pause | Outil d'audit et de visualisation de l'orchestration des agents IA. 9 tests, branch: main. |
| BloomDB |  5%  | Prototypage | Base de données pour stockage et gestion de données probabilistes. |
| Algoritmi | 0% | Prototypage | Dérivé de Dissect, centré sur la visualisation des algorithmes. |

---

## λ-Section-9 — Network Euler

> Gestion d'entreprise, Automatisations, DevOps

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **KuroGuardian** | 8% | Actif | Daemon MVP fonctionnel (Python + watchdog + SQLite). Surveillance 24/7 SESSION_SUMMARY.md, parser auto, alertes inactivité, 21 projets indexés. Branch: master, commit récent: project health alerting. |
| lambda-ESN | 0% | Prototypage | Réseau social d'entreprise privé, Slack personnalisé. |

---

## λ-Section-10 — QuSolve

> Recherches et Applications en Mécanique Quantique

- Étude de systèmes non hermitiens.

---

## λ-Section-11 — SaaS X

> Création Automatisée et Rapide avec Gestion de SaaS

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| SaasX |  0%  | Recherche | Recherches et implémentations en cours. |
| **OpenCMO** |  0%  | Archive (2026-09-28) | Retiré : features migrées vers OpenClaw serveur (strategy-monthly, radar, prospection). Dossier conservé localement (sans remote, travail non committé) — ne pas supprimer. |

---

## λ-Section-12 — Hypatia

> Recherches Avancées en Physique & Mathématiques

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **AEther** |  0%  | En Pause | Minkowski Space-Time Visualizer, orienté exploration d'autres espaces-temps. 1 test. Branch: feat/setup-kuro-rules. |
| Logical Calculus | 0% | Recherche | Nouveau système de calcul infinitésimal basé sur la logique et le calcul de Newton. Formalisation en cours. → labo Horcruxe 002-calcul-logique. |
| Math. Theorization of Linguistics | 0% | Recherche | Mathématisation du langage par théorie de Shannon, espaces de probabilités linguistiques. → labo Horcruxe 003-linguistique-mathematique. |
| Project-Dirac |  2%  | Prototypage | Physics-inspired computational model. |
| **SOLARIS** |  1%  | En Pause | Critique physique neuro-symbolique (PDB, raisonneur symbolique, prédicteur neuronal). Phases 1-2 validées. |

---

## λ-Section-13 — Dexter.pwn

> Hacking Éthique, CTFs, Découverte de Failles Zero Day

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| Sybil |  0%  | Recherche | Exploration des failles de réseaux de neurones. |

---

## λ-Section-14 — Charles

> BeatMaking, Art, Poésie, NFTs, Expériences Audio-Visuelles

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **OpenMind** | 15% | Actif | Application de journaling Windows (WinUI 3) avec analyse IA via Ollama, exports multiples et packaging MSIX. |
| Audio Room Visualizer | 0% | Prototypage | Visualiser la musique dans l'espace, en 3D/2D/projections. |
| Interpoem | 0% | Prototypage | Plateforme d'immersion du lecteur dans un poème (musique, 3D, VR, art digital). |
| Charles | 0% | Prototypage | Production musicale par code et électronique avancée (SuperCollider, plugins FL Studio). |
| Journaux | 0% | Archive | Archive of personal journaling / log system. |
| **driftscape** |  2%  | Prototypage | Soundscape adaptatif 100 % local (Rust + Tauri, synthèse 44,1 kHz). Code non commité. |

---

## λ-Section-15 — XCAD

> CAD, Génie Civil et Électromécanique

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| Mori | 0% | Prototypage | Architecture biomimétique. |

> Note : Epure est suivi dans λ-Section-4 (G&S Solutions) — voir tableau principal (R80 anti-duplicat).

---

## Laboratoire — Horcruxe Labs (Recherche)

> Recherche personnelle publiable, isolée du code prod

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **Horcruxe Labs** |  55%  | Actif | Labo de recherches personnelles (une recherche = un dossier isolé). Recherche 001 SpiderCache : cache mémoire en toile d'araignée — Toiles 1-3 prouvées dans russel-agent (RAM <1ms, watchers auto-refresh, warmup 60s), Toiles 4-7 à construire (Weaver cross-domain, LRU 2.0, Mmap, cron) + papier draft-001. Onboardé Kuro le 2026-09-20 (SESSION_SUMMARY, indexé daemon). |
| **russel-agent** |  37%  | Actif | Agent d'origine de SpiderCache (memory/spider_cache.py, memory_tools, dashboard). Réservoir de provenance pour le labo — règle : on ne le modifie jamais depuis Horcruxe Labs. |

---

## Projets Tiers / Externes (Non-Propriétaire)

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **DevDemeterDAO** |  10%  | Actif | Governance framework pour Demeter Labs. Sécurité hardened (EOA→multisig, VeVotingPowerCondition). |
| **XP_Farming_System** |  10%  | Actif | Gamified contribution tracking pour Demeter Labs. |
| **Constant_Yield** | 18% | Actif | DeFi protocol pour Demeter Labs. Audit sécurité et ModularYieldTokenizer en cours. |
| Nwt | — | Externe | nw_wrld Modules Workspace (Third-party). |

---

## Projets en Réflexion

- Semantica · Robust Lambda · Mathematical Spaces Study · CodeBase As Math
- Intelligent Autonomous Laboratory (IAL) — Domotique
- Embeddings Visualizer · Spotipom · Open-Source Heptabase · Logos
- Urge Surfing App · SERVERIA (Hyper Evolutive Connected Server)
- Open-Source AI Accounting · Fo Nu NLP · Level Up Habit Tracking
- Startup : Agriculture (Togo/Afrique)
- Startup : Transports
- Startup : Personnes à faible agency
- Startup : Recherche scientifique / papiers de recherche
- Startup : Protection contre IA défaillantes (Police IA)
- YC Startups Requests
- BioX