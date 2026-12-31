"""portfolio_i18n.py — textes FR/EN simples et accessibles du portfolio lambda-Section.

Source unique pour le dashboard, les sections et le selecteur de langue.
Les descriptions sont volontairement ecrites en langage clair (pas de jargon
technique) pour etre comprises par tout le monde.
"""
from __future__ import annotations

STATUS_FR_PLAIN = {
    "actif": "Actif",
    "en pause": "En pause",
    "prototypage": "Prototype",
    "recherche": "Recherche",
    "validation": "En validation",
    "nouveau": "Nouveau",
    "archive": "Archivé",
    "pivot": "Pivot",
    "outil": "Outil",
    "externe": "Externe",
}

STATUS_EN = {
    "actif": "Active",
    "en pause": "Paused",
    "prototypage": "Prototype",
    "recherche": "Research",
    "validation": "In validation",
    "nouveau": "New",
    "archive": "Archived",
    "pivot": "Pivot",
    "outil": "Tool",
    "externe": "External",
}

SECTION_THEME_FR = {
    "1": "Intelligence artificielle et réseaux de neurones",
    "2": "Trading automatisé et modèles mathématiques",
    "3": "Santé, forme et discipline personnelle",
    "4": "Services financiers et numérique en Afrique",
    "5": "Aérospatiale et propulsion",
    "6": "Jeux vidéo expérimentaux",
    "7": "Blockchain et finance décentralisée",
    "8": "Algorithmes et visualisation de données",
    "9": "Automatisation, outils et supervision",
    "10": "Recherches en mécanique quantique",
    "11": "Création de services en ligne",
    "12": "Physique et mathématiques",
    "13": "Cybersécurité et défis techniques",
    "14": "Musique, art et création sonore",
    "15": "Conception 3D, génie civil et électronique",
    "labo": "Recherche personnelle ouverte à tous",
    "tiers": "Missions pour des partenaires extérieurs",
}

SECTION_THEME_EN = {
    "1": "Artificial intelligence and neural networks",
    "2": "Automated trading and mathematical models",
    "3": "Health, fitness and personal discipline",
    "4": "Financial services and digital tools in Africa",
    "5": "Aerospace and propulsion",
    "6": "Experimental video games",
    "7": "Blockchain and decentralised finance",
    "8": "Algorithms and data visualisation",
    "9": "Automation, tools and monitoring",
    "10": "Quantum mechanics research",
    "11": "Building online services",
    "12": "Physics and mathematics",
    "13": "Cybersecurity and technical challenges",
    "14": "Music, art and sound creation",
    "15": "3D design, civil engineering and electronics",
    "labo": "Personal research open to everyone",
    "tiers": "Missions for external partners",
}

SECTION_NAME_EN = {
    "labo": "Lab — Horcruxe Labs (Research)",
    "tiers": "Tiers — External Projects (Demeter Labs)",
}

TAGLINES = {
    "fr": {
        "1": "Comprendre et réparer les intelligences artificielles",
        "2": "Automatiser l'analyse des marchés",
        "3": "Mieux vivre et mieux se concentrer",
        "4": "Des outils numériques pour les commerces et les entreprises",
        "5": "Fusées et technologies spatiales",
        "7": "Un réseau et une monnaie sans intermédiaire",
        "8": "Comprendre les algorithmes en les voyant",
        "9": "Automatiser et surveiller les systèmes",
        "11": "Créer des services en ligne rapidement",
        "12": "Explorer les lois de la physique et des mathématiques",
        "13": "Tester la sécurité et apprendre en relevant des défis",
        "14": "Créer de la musique et des œuvres numériques",
        "15": "Concevoir des objets et des bâtiments",
        "tiers": "Projets réalisés pour des partenaires",
        "labo": "Recherche personnelle partagée avec tous",
    },
    "en": {
        "1": "Understanding and fixing artificial intelligence",
        "2": "Automating market analysis",
        "3": "Living better and focusing better",
        "4": "Digital tools for shops and businesses",
        "5": "Rockets and space technology",
        "7": "A network and money without middlemen",
        "8": "Understanding algorithms by seeing them",
        "9": "Automating and monitoring systems",
        "11": "Building online services quickly",
        "12": "Exploring physics and mathematics",
        "13": "Testing security and learning through challenges",
        "14": "Creating music and digital art",
        "15": "Designing objects and buildings",
        "tiers": "Projects delivered for partners",
        "labo": "Personal research shared with everyone",
    },
}

# Descriptions en francais simple, pour le grand public.
PROJECT_DESC_FR = {
    "neuraldbg": "Un outil qui aide à comprendre pourquoi l'entraînement d'une intelligence artificielle a mal tourné : il montre où et quand le problème est apparu, étape par étape.",
    "neuraldbg-engine": "Le moteur interne de NeuralDBG : il analyse le fonctionnement d'un modèle pour repérer les anomalies.",
    "neural-agent": "Un assistant qui propose et applique automatiquement des corrections quand un modèle d'intelligence artificielle s'entraîne mal.",
    "aladin": "Projet de recherche sur les architectures modernes d'intelligence artificielle et les grands modèles de langage.",
    "astral": "Une plateforme qui donne une vue d'ensemble du code et de l'activité de plusieurs projets au même endroit.",
    "datalint": "Un outil qui vérifie automatiquement la qualité des données avant de les utiliser pour entraîner une intelligence artificielle (erreurs, incohérences, valeurs anormales).",
    "odin": "Un assistant local qui exécute du code et des tâches sur l'ordinateur à partir d'instructions en langage naturel.",
    "neurodose": "Une application pour suivre et visualiser les compléments alimentaires et leurs effets sur la santé cognitive.",
    "aquarium": "Un environnement visuel pour dessiner, entraîner et suivre des réseaux de neurones sans écrire tout le code à la main.",
    "damon": "Un projet de système d'exploitation simplifié pour ordinateur, basé sur Linux (Arch).",
    "metatron": "Un assistant en ligne de commande qui découpe la génération de code par intelligence artificielle en trois étapes : expliquer, coder, vérifier.",
    "tokenwise": "Un outil pour estimer et réduire la dépense liée à l'utilisation de plusieurs modèles d'intelligence artificielle.",
    "prompt2model": "Une idée d'outil pour créer automatiquement un modèle d'intelligence artificielle à partir d'une simple description écrite.",
    "automatons": "Un cadre pour organiser et automatiser le travail de plusieurs agents et outils numériques.",
    "onlook": "Outil de surveillance visuelle pour suivre d'un coup d'œil l'état d'un système.",
    "verbose": "Outil de journalisation et de communication pour garder une trace claire de ce qui se passe.",
    "vault": "Une base de connaissances personnelle pour organiser ses notes et ses idées.",
    "neural-again": "Ancien langage de description pour réseaux de neurones, aujourd'hui remplacé par des outils plus récents.",
    "neural-research": "Notes et pistes de recherche sur de nouvelles façons de concevoir des réseaux de neurones.",
    "neuraldsl": "Ancien projet de langage dédié à la construction de réseaux de neurones.",
    "neuralpaper": "Recueils de brouillons et de recherches pour des articles sur les réseaux de neurones.",
    "metatron-clean": "Un outil en ligne de commande qui explique les erreurs de code en langage clair et suit les régressions.",
    "neuralprune": "Un outil pour repérer ce qui est inutile dans un réseau de neurones et l'alléger sans le casser.",
    "github-profile": "La page de présentation de l'organisation et sa vitrine de projets sur GitHub.",
    "oblivion": "Un éditeur de code anti-ADHD : l'IA détecte elle-même le problème, diagnostique et exécute les commandes, met les autres idées de côté, un souvenir typé après la clôture, temps suivi (WakaTime auto), en français ou en anglais.",
    "haki": "Ancien nom d'Oblivion, l'éditeur de code de bureau gratuit.",
    "knowledgeos": "Un espace personnel pour organiser ses idées sous forme de carte reliée et retrouver ses connaissances facilement.",
    "openquant": "Un projet de trading automatisé qui combine plusieurs modèles d'intelligence artificielle pour analyser les marchés et tester des stratégies.",
    "console": "Un espace de travail pour créer et tester des outils de trading automatisé.",
    "echox": "Une application de révision qui programme les rappels au bon moment pour aider la mémoire à long terme.",
    "flow-regulator": "Un outil pour rester concentré : minuteur de travail adapté, sons apaisants et contrôle de la lumière.",
    "charmed": "Projet de réveil connecté à Spotify, arrêté faute de viabilité ; recherche d'une nouvelle idée en cours.",
    "thanatos": "Une application mobile pour suivre ses entraînements d'arts martiaux et de musculation au poids du corps.",
    "lifetrack": "Une application d'ordinateur pour suivre ses habitudes et son humeur, avec des sauvegardes automatiques et des conseils par intelligence artificielle locale.",
    "bodydouble": "Une solution gratuite pour travailler en visioconférence avec quelqu'un qui fait la même chose en même temps.",
    "lifestack": "Un projet encore vide, dont le périmètre reste à définir.",
    "hermes": "Un outil pour aider les commerçants de Lomé à organiser et suivre leurs livraisons.",
    "g&s solutions": "Projet de société financière encore au stade de la réflexion.",
    "iroko": "Projet de service financier en phase d'esquisse.",
    "kapok": "Projet d'assurance en phase d'esquisse.",
    "fci": "Solution de comptabilité et de gestion pour une entreprise cliente.",
    "epure": "Un cabinet d'ingénierie qui utilise l'intelligence artificielle pour accélérer la conception de projets techniques, avec des outils 3D.",
    "forma": "Un système qui aide à traiter les dossiers de sinistre d'assurance en analysant les documents et en laissant la décision finale à un humain.",
    "devispro": "Un outil pour préparer rapidement devis et factures à destination des artisans.",
    "bad bunny": "Un projet de bibliothèque informatique pour simuler le fonctionnement de moteurs de fusée.",
    "helium": "Un projet de réseau décentralisé et de partage de puissance informatique entre plusieurs machines.",
    "galt-flatcoin-concept": "Concept de monnaie numérique stable, accompagné de notes de conception.",
    "pofs": "Recherche exploratoire sur les systèmes de stockage et de preuve de participation.",
    "dissect": "Un outil pour visualiser et comprendre comment plusieurs agents d'intelligence artificielle travaillent ensemble.",
    "bloomdb": "Une base de données pensée pour gérer des informations incertaines ou probabilistes.",
    "algoritmi": "Un projet dérivé de Dissect pour visualiser le fonctionnement des algorithmes.",
    "kuroguardian": "Un veilleur automatique qui surveille l'activité des projets et alerte quand quelque chose semble bloqué ou en panne.",
    "lambda-esn": "Un projet de réseau social privé pour les échanges internes d'une entreprise.",
    "saasx": "Recherches et premiers essais pour créer des services en ligne rapidement.",
    "opencmo": "Ancien projet de marketing automatisé, dont les fonctions ont été reprises ailleurs ; le dossier est conservé comme archive.",
    "aether": "Un outil visuel pour explorer la forme de l'espace-temps et d'autres modèles physiques.",
    "logical calculus": "Recherche sur une nouvelle façon de formaliser le calcul mathématique à partir de la logique.",
    "math. theorization of linguistics": "Recherche sur une description mathématique du langage et des probabilités des phrases.",
    "project-dirac": "Modèle informatique inspiré de la physique pour explorer de nouveaux calculs.",
    "solaris": "Recherche d'un système qui combine physique, raisonnement automatique et apprentissage pour vérifier des hypothèses scientifiques.",
    "sybil": "Exploration des points faibles des réseaux de neurones.",
    "openmind": "Une application Windows pour tenir un journal personnel et analyser ses textes avec une intelligence artificielle locale.",
    "audio room visualizer": "Un projet pour voir la musique dans l'espace, en 3D ou en projection.",
    "interpoem": "Une plateforme pour faire vivre un poème avec de la musique, des images et de la 3D.",
    "charles": "Création musicale assistée par code et outils électroniques avancés.",
    "journaux": "Archive personnelle de journaux et de notes.",
    "driftscape": "Un paysage sonore qui s'adapte à l'ambiance, fonctionnant entièrement sur l'ordinateur sans connexion.",
    "mori": "Recherche sur une architecture inspirée de la nature.",
    "horcruxe labs": "Un laboratoire de recherche personnelle ; chaque sujet a son dossier. Exemple : un système de mémoire rapide inspiré d'une toile d'araignée, déjà testé en partie.",
    "russel-agent": "L'agent informatique d'origine du système de mémoire « toile d'araignée » ; il sert de référence pour le laboratoire.",
    "devdemeterdao": "Outil de gouvernance pour une organisation partenaire (Demeter Labs), avec des règles de vote et de sécurité.",
    "xp_farming_system": "Système de suivi et de récompense des contributions pour Demeter Labs.",
    "constant_yield": "Protocole de finance décentralisée pour Demeter Labs, avec audit de sécurité en cours.",
    "nwt": "Espace de travail d'un tiers, suivi de loin.",
}

# Plain-English descriptions for everyone.
PROJECT_DESC_EN = {
    "neuraldbg": "A tool that explains why an AI model's training went wrong, showing where and when the problem appeared, step by step.",
    "neuraldbg-engine": "The engine inside NeuralDBG that analyses how a model behaves and spots anomalies.",
    "neural-agent": "An assistant that suggests and applies fixes automatically when an AI model trains poorly.",
    "aladin": "Research on modern AI architectures and large language models.",
    "astral": "A platform that gives one clear overview of the code and activity across several projects.",
    "datalint": "A tool that automatically checks data quality before it is used to train AI (errors, inconsistencies, outliers).",
    "odin": "A local assistant that runs code and tasks on your computer from plain-language instructions.",
    "neurodose": "An app to track and visualise supplements and their effects on cognitive health.",
    "aquarium": "A visual environment to design, train and monitor neural networks without writing all the code by hand.",
    "damon": "A simplified Linux-based operating system project for computers (Arch).",
    "metatron": "A command-line assistant that splits AI code generation into three steps: explain, code, verify.",
    "tokenwise": "A tool to estimate and reduce spending across multiple AI models.",
    "prompt2model": "An idea for a tool that builds an AI model automatically from a written description.",
    "automatons": "A framework to coordinate and automate the work of multiple digital agents and tools.",
    "onlook": "A visual monitoring tool to see the state of a system at a glance.",
    "verbose": "A logging and communication tool to keep a clear record of what happens.",
    "vault": "A personal knowledge base for organising notes and ideas.",
    "neural-again": "An early language for describing neural networks, now replaced by newer tools.",
    "neural-research": "Notes and research leads on new ways to design neural networks.",
    "neuraldsl": "An earlier project for a language dedicated to building neural networks.",
    "neuralpaper": "A collection of drafts and research for papers on neural networks.",
    "metatron-clean": "A command-line tool that explains code errors in plain language and tracks regressions.",
    "neuralprune": "A tool to find what is unnecessary in a neural network and slim it down without breaking it.",
    "github-profile": "The organisation's GitHub profile page and project showcase.",
    "oblivion": "An anti-ADHD code editor: the AI detects the problem, diagnoses and runs commands itself, parks other ideas, one typed memory after closing, time tracked (WakaTime auto), in French or English.",
    "haki": "The former name of Oblivion, the free desktop code editor.",
    "knowledgeos": "A personal space to organise ideas as a linked map and retrieve knowledge easily.",
    "openquant": "An automated trading project that combines several AI models to analyse markets and test strategies.",
    "console": "A workspace for building and testing automated trading tools.",
    "echox": "A study app that schedules reviews at the right time to support long-term memory.",
    "flow-regulator": "A focus tool with an adaptive work timer, calming sounds and light control.",
    "charmed": "A Spotify alarm clock project, stopped because it was not viable; a new direction is being explored.",
    "thanatos": "A mobile app to track martial arts and bodyweight training.",
    "lifetrack": "A desktop app to track habits and mood, with automatic backups and advice from a local AI.",
    "bodydouble": "A free way to work on video alongside someone doing the same task at the same time.",
    "lifestack": "An early empty project whose scope is still to be defined.",
    "hermes": "A tool to help merchants in Lomé organise and track their deliveries.",
    "g&s solutions": "A financial company project still at the brainstorming stage.",
    "iroko": "A financial services project at an early sketch stage.",
    "kapok": "An insurance project at an early sketch stage.",
    "fci": "An accounting and business management solution for a client company.",
    "epure": "An engineering firm that uses AI to speed up technical design work, with 3D tools.",
    "forma": "A system that helps process insurance claims by reading documents while leaving the final decision to a person.",
    "devispro": "A tool to quickly prepare quotes and invoices for tradespeople.",
    "bad bunny": "A software library project for simulating rocket engines.",
    "helium": "A decentralised network project for sharing computing power between machines.",
    "galt-flatcoin-concept": "A concept for a stable digital currency, with design notes.",
    "pofs": "Exploratory research on storage and proof-of-stake systems.",
    "dissect": "A tool to visualise and understand how multiple AI agents work together.",
    "bloomdb": "A database designed to handle uncertain or probabilistic information.",
    "algoritmi": "A project derived from Dissect to visualise how algorithms work.",
    "kuroguardian": "An automatic watcher that monitors project activity and alerts when something looks stuck or broken.",
    "lambda-esn": "A private social network project for internal company communication.",
    "saasx": "Research and early experiments for building online services quickly.",
    "opencmo": "An earlier automated marketing project whose features moved elsewhere; the folder is kept as an archive.",
    "aether": "A visual tool for exploring the shape of space-time and other physics models.",
    "logical calculus": "Research on a new way to formalise mathematical calculus from logic.",
    "math. theorization of linguistics": "Research on a mathematical description of language and sentence probabilities.",
    "project-dirac": "A physics-inspired computing model for exploring new calculations.",
    "solaris": "Research on a system combining physics, automated reasoning and learning to check scientific hypotheses.",
    "sybil": "Exploration of weaknesses in neural networks.",
    "openmind": "A Windows journaling app that analyses your writing with a local AI.",
    "audio room visualizer": "A project to visualise music in space, in 3D or as projections.",
    "interpoem": "A platform that brings a poem to life with music, images and 3D.",
    "charles": "Music creation assisted by code and advanced electronic tools.",
    "journaux": "A personal archive of journals and notes.",
    "driftscape": "An adaptive soundscape that runs entirely on your computer without an internet connection.",
    "mori": "Research on architecture inspired by nature.",
    "horcruxe labs": "A personal research lab with one folder per topic. Example: a fast memory system inspired by a spider web, partly tested.",
    "russel-agent": "The original software agent behind the spider-web memory system; it serves as a reference for the lab.",
    "devdemeterdao": "A governance tool for partner organisation Demeter Labs, with voting and security rules.",
    "xp_farming_system": "A contribution tracking and reward system for Demeter Labs.",
    "constant_yield": "A decentralised finance protocol for Demeter Labs, with a security audit under way.",
    "nwt": "A third-party workspace, tracked from a distance.",
}

UI = {
    "fr": {
        "nav_sections": "Projets",
        "nav_worlds": "Sections",
        "nav_blog": "Blog",
        "nav_github": "GitHub",
        "filter_placeholder": "Rechercher un projet, un thème...",
        "lines": "projets",
        "source": "source : registre des projets",
        "profile": "page GitHub",
        "back_registry": "retour au portfolio",
        "full_registry": "voir tout le portfolio",
        "worlds": "sections",
        "world": "Section",
        "back": "Portfolio",
        "projects": "projets",
        "active": "Actifs",
        "validation": "En validation",
        "prototype": "Prototypes",
        "research": "Recherche",
        "new": "Nouveaux",
        "archives": "Archivés",
        "others": "Autres",
        "avg": "avancement moyen",
        "over70": "70% et plus",
        "table_project": "Projet",
        "table_progress": "Avancement",
        "table_status": "Statut",
        "table_desc": "À quoi ça sert",
        "quickstart1": "NeuralDBG — comprendre pourquoi une intelligence artificielle échoue",
        "quickstart2": "LifeTrack — suivre ses habitudes sur ordinateur",
        "download": "Télécharger pour Windows",
        "source_link": "code source",
        "community_title": "Communauté Discord lambda-Section",
        "community_text": "Des salons par projet et des nouvelles concrètes. Le lien d’invitation est à ajouter dans le registre des projets.",
        "footer_compiled": "Mis à jour automatiquement depuis le registre des projets",
        "worlds_over": "Tous les domaines du studio, en un coup d'œil",
        "worlds_title": "Sections du studio",
        "worlds_standfirst": "Chaque partie du studio, avec ses projets et leur avancement réel.",
        "ci_title": "État des vérifications",
        "ci_reached": "Mis à jour le",
        "ci_green": "vérifications réussies",
        "ci_fail": "en échec",
        "ci_none": "aucune",
        "no_ci": "dépôt(s) sans vérification automatique",
        "active_title": "Projets actifs en ce moment",
        "active_sub": "Vérifiés par une activité réelle au cours des 30 derniers jours.",
        "active_cta": "Voir le projet",
        "panel_label": "Registre vivant",
        "panel_project_label": "projets suivis",
        "panel_active": "actifs vérifiés",
        "panel_sections": "sections",
        "panel_freshness": "mis à jour chaque jour",
        "panel_footer_left": "λ — Portfolio public",
        "hero_cta_projects": "Explorer les projets",
        "hero_cta_sections": "Voir les sections",
        "arch_title": "Architecture du studio",
        "arch_sub": "Toutes les sections, tous les projets, un seul registre.",
        "tools_title": "Démarrer en une commande",
        "tools_sub": "Deux projets prêts à essayer tout de suite.",
        "registry_title": "Registre complet",
        "registry_sub": "Tous les projets, section par section, avec leur avancement réel.",
        "section_prefix": "Section",
        "world_prefix": "Section S-",
    },
    "en": {
        "nav_sections": "Projects",
        "nav_worlds": "Sections",
        "nav_blog": "Blog",
        "nav_github": "GitHub",
        "filter_placeholder": "Search a project or topic...",
        "lines": "projects",
        "source": "source: project registry",
        "profile": "GitHub page",
        "back_registry": "back to portfolio",
        "full_registry": "view the full portfolio",
        "worlds": "sections",
        "world": "Section",
        "back": "Portfolio",
        "projects": "projects",
        "active": "Active",
        "validation": "In validation",
        "prototype": "Prototypes",
        "research": "Research",
        "new": "New",
        "archives": "Archived",
        "others": "Other",
        "avg": "average progress",
        "over70": "70% and above",
        "table_project": "Project",
        "table_progress": "Progress",
        "table_status": "Status",
        "table_desc": "What it does",
        "quickstart1": "NeuralDBG — understand why an AI model fails",
        "quickstart2": "LifeTrack — track your habits on your computer",
        "download": "Download for Windows",
        "source_link": "source code",
        "community_title": "lambda-Section Discord community",
        "community_text": "Per-project channels and plain updates. The invitation link can be added to the project registry.",
        "footer_compiled": "Automatically updated from the project registry",
        "worlds_over": "Every studio area at a glance",
        "worlds_title": "Studio sections",
        "worlds_standfirst": "Each part of the studio, with its projects and real progress.",
        "ci_title": "Checks status",
        "ci_reached": "Updated on",
        "ci_green": "checks passed",
        "ci_fail": "failing",
        "ci_none": "none",
        "no_ci": "repos without automated checks",
        "active_title": "Projects active right now",
        "active_sub": "Verified by real activity over the last 30 days.",
        "active_cta": "View project",
        "panel_label": "Living registry",
        "panel_project_label": "tracked projects",
        "panel_active": "verified active",
        "panel_sections": "sections",
        "panel_freshness": "updated every day",
        "panel_footer_left": "λ — Public portfolio",
        "hero_cta_projects": "Explore projects",
        "hero_cta_sections": "Browse sections",
        "arch_title": "Studio architecture",
        "arch_sub": "Every section, every project, one registry.",
        "tools_title": "Start in one command",
        "tools_sub": "Two projects ready to try right now.",
        "registry_title": "Full registry",
        "registry_sub": "All projects, section by section, with real progress.",
        "section_prefix": "Section",
        "world_prefix": "Section S-",
    },
}


def status_fr(status: str) -> str:
    s = (status or "").strip()
    low = s.lower()
    if low in STATUS_FR_PLAIN:
        return STATUS_FR_PLAIN[low]
    if low.startswith("archive"):
        return s.replace("Archive", "Archivé", 1)
    if low.startswith("en pause"):
        return s.replace("En Pause", "En pause", 1)
    return s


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


def desc_fr(name: str, fallback: str) -> str:
    return PROJECT_DESC_FR.get((name or "").lower().strip(), fallback or "")


def desc_en(name: str, fallback: str) -> str:
    return PROJECT_DESC_EN.get((name or "").lower().strip(), fallback or "")


def section_name_en(name: str, sid: str) -> str:
    if sid in SECTION_NAME_EN:
        return SECTION_NAME_EN[sid]
    return name


def theme_fr(theme: str, sid: str) -> str:
    return SECTION_THEME_FR.get(sid, theme)


def theme_en(theme: str, sid: str) -> str:
    return SECTION_THEME_EN.get(sid, theme)


def script_json() -> str:
    import json
    return json.dumps(UI, ensure_ascii=False)
