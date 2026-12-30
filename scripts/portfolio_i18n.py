"""portfolio_i18n.py — traductions FR/EN du portfolio lambda-Section.

Source unique pour le dashboard, les mondes et le selecteur de langue.
Les noms de projets ne changent pas ; descriptions, statuts, themes, noms de
sections et libelles d'interface sont traduits.
"""
from __future__ import annotations

STATUS_EN = {
    "actif": "Active",
    "en pause": "Paused",
    "prototypage": "Prototype",
    "recherche": "Research",
    "validation": "Validation",
    "nouveau": "New",
    "archive": "Archived",
    "pivot": "Pivot",
    "outil": "Tool",
    "externe": "External",
}

SECTION_THEME_EN = {
    "1": "AI, Neural Networks",
    "2": "Algorithmic Trading, Mathematical Market Modelling",
    "3": "Biohacking, Nootropics, Sport, Biology-driven Discipline",
    "4": "Fintech",
    "5": "Aerospace Software Engineering",
    "6": "Experimental Video Games",
    "7": "Blockchain, Crypto, Decentralized Finance",
    "8": "Algorithms, Data Structures",
    "9": "Business Management, Automation, DevOps",
    "10": "Quantum Mechanics Research & Applications",
    "11": "Automated Rapid SaaS Creation & Management",
    "12": "Advanced Research in Physics & Mathematics",
    "13": "Ethical Hacking, CTFs, Zero-Day Discovery",
    "14": "Beatmaking, Art, Poetry, NFTs, Audio-Visual Experiments",
    "15": "CAD, Civil & Electromechanical Engineering",
    "labo": "Publishable personal research",
    "tiers": "External missions, non-proprietary",
}

SECTION_NAME_EN = {
    "labo": "Lab &mdash; Horcruxe Labs (Research)",
    "tiers": "Tiers &mdash; External Projects (Demeter Labs)",
}

TAGLINES = {
    "fr": {
        "1": "Réseaux de neurones, causalité, debugging",
        "2": "Trading quantitatif, modèles proba & Markov",
        "3": "Biohacking, focus, corps & esprit",
        "4": "Fintech Afrique, coordination terrain",
        "5": "Aérospatiale, propulsion, Rust",
        "7": "Blockchain Rust, libp2p, DeFi",
        "8": "Algorithmes, structures, visualisation",
        "9": "DevOps, MLOps, automatisation",
        "11": "Création rapide de SaaS",
        "12": "Physique, Minkowski, maths pures",
        "13": "Sécurité, CTF, reverse engineering",
        "14": "Beatmaking, art, NFTs",
        "15": "CAD, génie civil, biomimétisme",
        "tiers": "Missions externes & collaborations",
        "labo": "Recherche personnelle publiable, isolée du code prod",
    },
    "en": {
        "1": "Neural networks, causality, debugging",
        "2": "Quant trading, probabilistic & Markov models",
        "3": "Biohacking, focus, body & mind",
        "4": "African fintech, field coordination",
        "5": "Aerospace, propulsion, Rust",
        "7": "Rust blockchain, libp2p, DeFi",
        "8": "Algorithms, data structures, visualization",
        "9": "DevOps, MLOps, automation",
        "11": "Rapid SaaS creation",
        "12": "Physics, Minkowski, pure mathematics",
        "13": "Security, CTF, reverse engineering",
        "14": "Beatmaking, art, NFTs",
        "15": "CAD, civil engineering, biomimicry",
        "tiers": "External missions & collaborations",
        "labo": "Publishable personal research, isolated from prod code",
    },
}

PROJECT_DESC_EN = {
    "neuraldbg": "Causal debugger for PyTorch. 309 tests (92.6% coverage), 10 catalogued bugs, 3 upstream PRs (BUG-002 varlen_attn, BUG-006 svdvals, BUG-008 normalize). PR Gate system deployed (6 gates). v1.3.2 on PyPI. Engine 45 tests. Neural-Agent CPU pipeline validated. Upstream merge rate: 0% — goal: first merged PR.",
    "neuraldbg-engine": "Proprietary causal engine. v1.0.0 packaged (GitHub Packages). 45 tests (API contract, gradient, activation, data, coupling, full pipeline). Drop-in upgrade for NeuralDBG.",
    "neural-agent": "Self-correcting training agent for neural networks. 87 tests, CPU pipeline validated (tiny-gpt2 + LoRA, 5 steps). MHA rule wired. Model not trained yet (Kaggle notebook ready). Closed loop: NeuralDBG → Diagnosis → Fix.",
    "aladin": "Transformer architecture & LLM research.",
    "astral": "Multi-repo intelligence with Hindsight client. Data Gravity moat implemented, Next.js MVP.",
    "datalint": "kuro-rules governance + ML validation. 4 tests. sync-rules.ps1 alignment with projects.txt, workspace audit. R105 (Multi-Repo) + R87 (Ownership) deployed. 54 projects scanned.",
    "odin": "Fork/customisation of Open Interpreter — local code execution (Python, JS, Shell) via LLM. 1 test. Last upstream merge: PR #1686.",
    "neurodose": "Cognitive Supplement Tracker & Visualizer. Cognitive health optimization through pharmacokinetic modelling.",
    "aquarium": "Visual IDE (Tauri) for NeuralDBG. MVP shipped, dormant. JSON export + 14 Aquarium tests.",
    "damon": "Improved OS based on Arch Linux.",
    "metatron": "Multi-language debugger with abductive reasoning. Motto: “Buy time”.",
    "tokenwise": "LLM cost analysis and reduction. Credibility Acceleration validation phase.",
    "prompt2model": "Automatic ML model generation from text descriptions. Credibility Acceleration validation phase.",
    "automatons": "Agent orchestration and automation framework.",
    "onlook": "Visual monitoring / observability tool.",
    "verbose": "Logging / communication tool.",
    "vault": "Personal knowledge base (Obsidian).",
    "neural-again": "Neural network DSL. Obsolete, replaced by Keras/PyTorch + codegen.",
    "neural-research": "Advanced research on neural architectures.",
    "neuraldsl": "Domain-specific language for neural networks.",
    "neuralpaper": "Drafts and research for neural network papers.",
    "metatron-clean": "AI debugger that explains errors in plain language and tracks regressions. npm CLI, 13 commits/30d.",
    "neuralprune": "Non-destructive PyTorch pruning diagnostics (dead neurons, redundancy, quantization).",
    "github-profile": "Organisation profile README (portfolio showcase and dashboard).",
    "oblivion": "Tauri + Monaco IDE at 0 CFA (multi-provider router with automatic fallback, context engine). 14 commits/30d, 6 test files.",
    "haki": "Renamed **Oblivion** on 2026-09-21 (same 0 CFA IDE vision). See Oblivion.",
    "knowledgeos": "“GitHub for the Mind” — versioned, offline-first knowledge graph with AI tutor.",
    "openquant": "Quantitative trading with MiroFish (LLM swarm). 18+ test files, backtest harness + 1-year Gold validation, NewsAPI integrated. v0.3.0-kuro. Phase 4 backtest complete.",
    "console": "Development environment for quantitative and algorithmic trading tools.",
    "echox": "SRS with forgetting curves (PyQt6). Complete L1 validation ($23.9B market), desktop GUI operational. 6 tests. Tauri structure initialised.",
    "flow-regulator": "Premium productivity environment with adaptive Pomodoro, binaural beats, Philips Hue control and focus mode.",
    "charmed": "Spotify alarm project STOPPED (viability questioned). Research phase for a new problem.",
    "thanatos": "Mobile app mixing martial arts training and calisthenics.",
    "lifetrack": "Desktop habit tracker (Tauri v2 + React 19 + TypeScript). 559 tests, 14 data types, pastel UI. Local Ollama AI (Deep Analysis), 7-location auto-backup (Dropbox/OneDrive/Google Drive), urge surfing, habit stacking, mood tracking, N=1 experiments. Multi-OS: Windows MSI + NSIS. v0.3.2.",
    "bodydouble": "Free body doubling (subscription-free Focusmate alternative): queue + P2P WebRTC video. MVP.",
    "lifestack": "Empty scaffold — scope to be defined.",
    "hermes": "Delivery coordination tool for merchants in Grand Lomé, Togo. Landing page + automation pipeline (R84). Branch: validation/landing-deploy.",
    "g&s solutions": "Fintech in mind-mapping phase.",
    "iroko": "Fintech.",
    "kapok": "Insurtech.",
    "fci": "Accounting/Business solution for client FCI (ex-SOGEXCO).",
    "epure": "Hybrid AI Engineering firm (Togo, West Africa). AI-augmented design services. Frontend + backend + CAD service + Electron. Stack: React, TypeScript, Python, FreeCAD.",
    "forma": "Agentic insurance claims processing system (Vision + OCR, contract RAG, human validation). v0.12.1, 200+ test files, 25 commits/30d.",
    "devispro": "Quotes and invoices in 60 seconds for tradespeople (PDF, WhatsApp delivery).",
    "bad bunny": "Rocket propulsion simulation library in Rust.",
    "helium": "Rust blockchain with 4 crates (libp2p, WireGuard, Firecracker). Full MVP architecture, POC scripts ready. Strategic research integrated.",
    "galt-flatcoin-concept": "DeFi flatcoin concept (whitepaper draft, stability engine, tranches). 8 design docs.",
    "pofs": "Proof of Stake / File System research.",
    "dissect": "Audit and visualization tool for AI agent orchestration. 9 tests, branch: main.",
    "bloomdb": "Database for storing and managing probabilistic data.",
    "algoritmi": "Derived from Dissect, focused on algorithm visualization.",
    "kuroguardian": "Working MVP daemon (Python + watchdog + SQLite). 24/7 monitoring of SESSION_SUMMARY.md, auto parser, inactivity alerts, 21 projects indexed. Branch: master, recent commit: project health alerting.",
    "lambda-esn": "Private enterprise social network, custom Slack.",
    "saasx": "Research and implementation in progress.",
    "opencmo": "Removed: features migrated to OpenClaw server (strategy-monthly, radar, prospecting). Folder kept locally (no remote, uncommitted work) — do not delete.",
    "aether": "Minkowski Space-Time Visualizer, exploring other space-time geometries. 1 test. Branch: feat/setup-kuro-rules.",
    "logical calculus": "New infinitesimal calculus system based on logic and Newton's calculus. Formalisation in progress. → Horcruxe lab 002-calcul-logique.",
    "math. theorization of linguistics": "Mathematisation of language through Shannon theory and linguistic probability spaces. → Horcruxe lab 003-linguistique-mathematique.",
    "project-dirac": "Physics-inspired computational model.",
    "solaris": "Neuro-symbolic physics critic (PDB, symbolic reasoner, neural predictor). Phases 1-2 validated.",
    "sybil": "Exploration of neural network vulnerabilities.",
    "openmind": "Windows journaling app (WinUI 3) with AI analysis via Ollama, multiple exports and MSIX packaging.",
    "audio room visualizer": "Visualise music in space, 3D/2D/projections.",
    "interpoem": "Platform immersing the reader in a poem (music, 3D, VR, digital art).",
    "charles": "Music production through code and advanced electronics (SuperCollider, FL Studio plugins).",
    "journaux": "Archive of personal journaling / log system.",
    "driftscape": "100% local adaptive soundscape (Rust + Tauri, 44.1 kHz synthesis). Code uncommitted.",
    "mori": "Biomimetic architecture.",
    "horcruxe labs": "Personal research lab (one research topic = one isolated folder). Research 001 SpiderCache: web-shaped memory cache — Webs 1-3 proven in russel-agent (RAM <1ms, auto-refresh watchers, 60s warmup), Webs 4-7 to build (cross-domain Weaver, LRU 2.0, Mmap, cron) + draft-001 paper. Onboarded to Kuro on 2026-09-20 (SESSION_SUMMARY, indexed by daemon).",
    "russel-agent": "Origin agent of SpiderCache (memory/spider_cache.py, memory_tools, dashboard). Provenance reservoir for the lab — rule: never modified from Horcruxe Labs.",
    "devdemeterdao": "Governance framework for Demeter Labs. Hardened security (EOA→multisig, VeVotingPowerCondition).",
    "xp_farming_system": "Gamified contribution tracking for Demeter Labs.",
    "constant_yield": "DeFi protocol for Demeter Labs. Security audit and ModularYieldTokenizer in progress.",
    "nwt": "nw_wrld Modules Workspace (third-party).",
}

UI = {
    "fr": {
        "nav_sections": "Sections",
        "nav_worlds": "Mondes",
        "nav_blog": "Blog",
        "nav_github": "GitHub",
        "filter_placeholder": "Filtrer par nom, statut, description...",
        "lines": "lignes",
        "source": "source : Epingle_Projets.md",
        "profile": "profil GitHub",
        "back_registry": "retour au registre",
        "full_registry": "registre complet",
        "worlds": "mondes",
        "world": "Monde",
        "back": "Registre",
        "projects": "projets",
        "active": "Actifs",
        "validation": "Validation",
        "prototype": "Prototypage",
        "research": "Recherche",
        "new": "Nouveau",
        "archives": "Archives",
        "others": "Autres",
        "avg": "Moyen",
        "over70": "70%+",
        "table_project": "Projet",
        "table_progress": "Progression",
        "table_status": "Statut",
        "table_desc": "Description",
        "quickstart1": "NeuralDBG v1.3 — debugger causal PyTorch · PyPI",
        "quickstart2": "LifeTrack v0.3.2 — habit tracker desktop (Tauri)",
        "download": "Télécharger (Windows MSI/NSIS)",
        "source_link": "source",
        "community_title": "Communauté Discord lambda-Section",
        "community_text": "Salons par projet, updates factuelles. Lien d’invitation à configurer dans Epingle_Projets.md (clé : discord_invite).",
        "footer_compiled": "Compilé depuis Epingle_Projets.md",
        "worlds_over": "Registre des projets — Index des mondes",
        "worlds_title": "Mondes",
        "worlds_standfirst": "Chaque section du studio, avec ses projets et son avancement réel.",
        "ci_title": "Intégration continue",
        "ci_reached": "Relevé du",
        "ci_green": "checks verts",
        "ci_fail": "en échec",
        "ci_none": "aucun",
        "no_ci": "repo(s) sans CI (forks, archives)",
        "section_prefix": "λ-Section",
        "world_prefix": "Monde S-",
    },
    "en": {
        "nav_sections": "Sections",
        "nav_worlds": "Worlds",
        "nav_blog": "Blog",
        "nav_github": "GitHub",
        "filter_placeholder": "Filter by name, status, description...",
        "lines": "rows",
        "source": "source: Epingle_Projets.md",
        "profile": "GitHub profile",
        "back_registry": "back to registry",
        "full_registry": "full registry",
        "worlds": "worlds",
        "world": "World",
        "back": "Registry",
        "projects": "projects",
        "active": "Active",
        "validation": "Validation",
        "prototype": "Prototype",
        "research": "Research",
        "new": "New",
        "archives": "Archived",
        "others": "Other",
        "avg": "Average",
        "over70": "70%+",
        "table_project": "Project",
        "table_progress": "Progress",
        "table_status": "Status",
        "table_desc": "Description",
        "quickstart1": "NeuralDBG v1.3 — PyTorch causal debugger · PyPI",
        "quickstart2": "LifeTrack v0.3.2 — desktop habit tracker (Tauri)",
        "download": "Download (Windows MSI/NSIS)",
        "source_link": "source",
        "community_title": "lambda-Section Discord community",
        "community_text": "Per-project channels, factual updates. Invite link to configure in Epingle_Projets.md (key: discord_invite).",
        "footer_compiled": "Compiled from Epingle_Projets.md",
        "worlds_over": "Project registry — World index",
        "worlds_title": "Worlds",
        "worlds_standfirst": "Every studio section, with its projects and real progress.",
        "ci_title": "Continuous integration",
        "ci_reached": "Snapshot",
        "ci_green": "checks green",
        "ci_fail": "failing",
        "ci_none": "none",
        "no_ci": "repo(s) without CI (forks, archives)",
        "section_prefix": "λ-Section",
        "world_prefix": "World S-",
    },
}


def status_en(status: str) -> str:
    s = (status or "").strip()
    low = s.lower()
    if low in STATUS_EN:
        return STATUS_EN[low]
    if low.startswith("archive"):
        return s.replace("Archive", "Archived", 1)
    if low.startswith("en pause"):
        return s.replace("En Pause", "Paused", 1)
    return s


def desc_en(name: str, fallback: str) -> str:
    return PROJECT_DESC_EN.get((name or "").lower().strip(), fallback or "")


def section_name_en(name: str, sid: str) -> str:
    if sid in SECTION_NAME_EN:
        return SECTION_NAME_EN[sid]
    # Les noms de sections λ-Section-N sont des noms propres : on garde le meme libelle.
    return name


def theme_en(theme: str, sid: str) -> str:
    return SECTION_THEME_EN.get(sid, theme)


def script_json() -> str:
    import json
    return json.dumps(UI, ensure_ascii=False)
