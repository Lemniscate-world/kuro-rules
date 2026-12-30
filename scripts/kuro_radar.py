#!/usr/bin/env python3
"""kuro_radar.py — veille externe hebdomadaire (zéro dépendance).

Sources publiques sans clé :
    - Hacker News (Algolia API)        : signaux tech par mots-clés
    - Reddit (top semaine)             : communautés ML / algotrading / biohacking
    - GitHub Search (repos récents)    : nouveaux projets qui montent
    - arXiv (cs.AI)                    : papiers récents

Sorties :
    - console (toujours)
    - Discord ($DISCORD_WEBHOOK_URL si présent)
    - append dans TRUTH_DAILY.md (--append-truth)

Toute source en erreur est ignorée silencieusement : le radar ne casse jamais le robot.

Usage:
    python scripts/kuro_radar.py [--append-truth path/TRUTH_DAILY.md]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

UA = "Mozilla/5.0 (compatible; KuroRadar/1.0; lambda-Section)"
MIN_HN_POINTS = 60
MIN_REDDIT_SCORE = 30
MIN_GH_STARS = 120

HN_QUERIES = ["LLM", "quantitative trading", "biohacking", "MCP server", "agent skills"]
EXA_QUERIES = ["LLM", "quantitative trading", "MCP server", "agent skills"]
REDDIT_SUBS = ["MachineLearning", "algotrading", "Biohackers"]
ARXIV_QUERY = 'cat:cs.AI AND submittedDate:[{start} TO {end}]'
# (titre de section, requête GitHub, étoiles minimum, limite)
GITHUB_SEARCHES = [
    ("GitHub — nouveaux repos qui montent", "created:>{since} stars:>={min_stars}", 120, 6),
    ("MCP & Skills — nouveaux outils", "mcp created:>{since} stars:>={min_stars}", 20, 6),
    ("Skills & agents — frameworks", "agent skills created:>{since} stars:>={min_stars}", 20, 6),
]


def fetch_json(url: str, headers: dict | None = None) -> dict | list | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def week_ago_epoch() -> int:
    return int((datetime.now(timezone.utc) - timedelta(days=7)).timestamp())


def fetch_hn(query: str) -> list[dict]:
    filt = f"points>{MIN_HN_POINTS},created_at_i>{week_ago_epoch()}"
    url = (
        "https://hn.algolia.com/api/v1/search?"
        + urllib.parse.urlencode(
            {"query": query, "tags": "story", "numericFilters": filt, "hitsPerPage": 5}
        )
    )
    data = fetch_json(url)
    hits = data.get("hits", []) if isinstance(data, dict) else []
    return [
        {
            "title": h.get("title") or "",
            "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
            "score": h.get("points", 0),
        }
        for h in hits
        if h.get("title")
    ]


def fetch_reddit(sub: str) -> list[dict]:
    url = f"https://www.reddit.com/r/{sub}/top.json?t=week&limit=5"
    data = fetch_json(url)
    posts = []
    try:
        for child in data["data"]["children"]:
            d = child.get("data", {})
            title = d.get("title", "")
            score = d.get("score", 0)
            if title and score >= MIN_REDDIT_SCORE:
                posts.append(
                    {
                        "title": title,
                        "url": "https://reddit.com" + d.get("permalink", ""),
                        "score": score,
                    }
                )
    except Exception:
        pass
    return posts


def _github_token() -> str | None:
    """Token GitHub : env GH_TOKEN/GITHUB_TOKEN puis gh CLI authentifie."""
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok:
        return tok.strip()
    try:
        completed = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
        if completed.returncode == 0 and completed.stdout.strip():
            return completed.stdout.strip()
    except Exception:
        pass
    return None


def fetch_github(token: str | None, query: str, since: str,
                 min_stars: int, limit: int = 6) -> list[dict]:
    q_raw = query.format(since=since, min_stars=min_stars)
    q = urllib.parse.quote(q_raw)
    url = (
        f"https://api.github.com/search/repositories?q={q}"
        f"&sort=stars&order=desc&per_page={limit}"
    )
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = fetch_json(url, headers)
    if not isinstance(data, dict) or "items" not in data:
        # Repli gh CLI (auth keyring locale) quand l'API anonyme est limitee (403).
        try:
            completed = subprocess.run(
                ["gh", "api", f"search/repositories?q={q}&sort=stars&order=desc&per_page={limit}"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                data = json.loads(completed.stdout)
        except Exception:
            pass
    items = data.get("items", []) if isinstance(data, dict) else []
    return [
        {
            "title": f"{i.get('full_name')} ★{i.get('stargazers_count', 0)}",
            "url": i.get("html_url", ""),
            "score": i.get("stargazers_count", 0),
            "desc": (i.get("description") or "")[:110],
        }
        for i in items[:limit]
    ]


def fetch_arxiv() -> list[dict]:
    start = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y%m%d0000")
    end = datetime.now(timezone.utc).strftime("%Y%m%d2359")
    url = (
        "http://export.arxiv.org/api/query?search_query="
        + urllib.parse.quote(ARXIV_QUERY.format(start=start, end=end))
        + "&sortBy=submittedDate&sortOrder=descending&max_results=5"
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    out = []
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            root = ET.fromstring(resp.read())
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for entry in root.findall("a:entry", ns)[:4]:
            title = " ".join((entry.findtext("a:title", "", ns) or "").split())
            link = entry.findtext("a:id", "", ns)
            out.append({"title": title, "url": link, "score": 0})
    except Exception:
        pass
    return out


def fetch_exa(query: str) -> list[dict]:
    """Recherche sémantique Exa via mcporter (Agent Reach). Silencieux si absent (CI)."""
    if shutil.which("mcporter") is None:
        return []
    try:
        # mcporter est un .CMD sous Windows : passage par cmd.exe, et le code
        # de sortie n'est pas fiable -> on parse le stdout quoi qu'il arrive.
        completed = subprocess.run(
            f'mcporter call exa.web_search_exa "query={query} 2026" numResults=3 --timeout 60000',
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            check=False,
            shell=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out: list[dict] = []
        for m in re.finditer(r"Title: (.+)\nURL: (\S+)", completed.stdout or ""):
            out.append({"title": m.group(1).strip(), "url": m.group(2).strip(), "score": 0})
        return out
    except Exception:
        return []


def fetch_competitors() -> list[dict]:
    """Mouvements des concurrents suivis (strategy.local.json). Silencieux si absent (CI)."""
    strategy_file = Path(__file__).resolve().parent.parent / "strategy.local.json"
    try:
        data = json.loads(strategy_file.read_text(encoding="utf-8"))
    except Exception:
        return []
    out: list[dict] = []
    for c in (data.get("competitors") or [])[:5]:
        repo = c.get("github")
        if not repo:
            continue
        try:
            completed = subprocess.run(
                ["gh", "api", f"repos/{repo}"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if completed.returncode != 0:
                continue
            d = json.loads(completed.stdout)
            stars = d.get("stargazers_count", 0)
            pushed = str(d.get("pushed_at", ""))[:10]
            name = c.get("name") or repo
            out.append(
                {
                    "title": f"{name} ★{stars} — dernier push {pushed}",
                    "url": d.get("html_url", f"https://github.com/{repo}"),
                    "score": stars,
                    "desc": (c.get("url") and f"site: {c['url']}") or (d.get("description") or "")[:80],
                }
            )
        except Exception:
            continue
    return out


def collect(token: str | None) -> list[tuple[str, list[dict]]]:
    sections: list[tuple[str, list[dict]]] = []

    hn_items: list[dict] = []
    for q in HN_QUERIES:
        hn_items.extend(fetch_hn(q))
    hn_items.sort(key=lambda x: x["score"], reverse=True)
    sections.append(("Hacker News", hn_items[:5]))

    reddit_items: list[dict] = []
    for sub in REDDIT_SUBS:
        reddit_items.extend(fetch_reddit(sub))
    reddit_items.sort(key=lambda x: x["score"], reverse=True)
    sections.append(("Reddit", reddit_items[:5]))

    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    seen_gh: set[str] = set()
    for title, query, min_stars, limit in GITHUB_SEARCHES:
        items = [i for i in fetch_github(token, query, since, min_stars, limit)
                 if i.get("url") not in seen_gh]
        seen_gh.update(i.get("url") for i in items)
        if items:
            sections.append((title, items))
    sections.append(("arXiv cs.AI", fetch_arxiv()))

    exa_items: list[dict] = []
    seen_urls: set[str] = set()
    for q in EXA_QUERIES:
        for item in fetch_exa(q):
            if item["url"] not in seen_urls:
                seen_urls.add(item["url"])
                exa_items.append(item)
    sections.append(("Exa — veille sémantique web", exa_items[:5]))
    sections.append(("Concurrents suivis", fetch_competitors()))

    return [(name, items) for name, items in sections if items]


def render_section(name: str, items: list[dict]) -> str:
    lines = [f"**{name}**"]
    for it in items:
        extra = f" — _{it['desc']}_" if it.get("desc") else ""
        score = f" ({it['score']})" if it.get("score") else ""
        lines.append(f"- [{it['title']}]({it['url']}){score}{extra}")
    return "\n".join(lines)


STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "how",
    "why", "what", "when", "new", "using", "use", "build", "built", "building",
    "les", "des", "une", "pour", "avec", "dans", "sur", "est", "are", "can",
    "our", "out", "about", "more", "than", "then", "them", "they", "have",
    "been", "will", "would", "could", "should", "its", "his", "her", "not",
    "but", "all", "any", "you", "your", "get", "got", "one", "two", "app",
}

SECTION_LEXICON = {
    "1": {"llm", "model", "neural", "training", "inference", "agent", "agents",
          "rag", "debug", "dataset", "transformer", "embedding", "prompt",
          "network", "learning", "machine", "mcp", "skill", "skills"},
    "2": {"trading", "quant", "backtest", "market", "strategy", "markov",
          "portfolio", "alpha", "stock", "crypto"},
    "3": {"bio", "health", "sleep", "longevity", "nutrition", "wearable",
          "hrv", "fitness", "supplement"},
    "9": {"devops", "pipeline", "deploy", "monitoring", "docker", "mlops",
          "automation", "observability", "infrastructure", "mcp", "skill", "skills"},
}

STRONG = {
    "llm", "agent", "agents", "model", "models", "training", "inference",
    "prompt", "embedding", "benchmark", "claude", "gpt", "openai", "anthropic",
    "mcp", "skill", "skills", "plugin", "plugins", "sandbox", "workflow",
    "quant", "trading", "backtest", "market", "portfolio", "crypto",
    "health", "longevity", "sleep", "nutrition", "wearable",
    "devops", "mlops", "monitoring", "deploy", "pipeline", "automation",
}

FRENCH_MAP = {
    "apprentissage": "learning", "reseau": "network", "reseaux": "network",
    "entrainement": "training", "modele": "model", "modeles": "model",
    "marche": "market", "sante": "health", "sommeil": "sleep",
    "surveillance": "monitoring", "deploiement": "deploy",
    "automatisation": "automation", "donnees": "dataset",
}


def _tok(text: str) -> set[str]:
    import re

    raw = set(re.findall(r"[a-z]{3,}", text.lower()))
    mapped = {FRENCH_MAP.get(t, t) for t in raw}
    return mapped - STOPWORDS


def _section_num(name: str) -> str:
    import re

    m = re.search(r"section-(\d+)", name.lower())
    return m.group(1) if m else ""


def build_recommendations(
    sections: list[tuple[str, list[dict]]], epingle: Path | None
) -> list[str]:
    """Croise les signaux avec les projets (Epingle) : quoi intégrer / améliorer."""
    if not epingle or not epingle.exists():
        return []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from generate_portfolio import parse_epingle

        secs = parse_epingle(epingle)
    except Exception as exc:
        print(f"Advisor: parse Epingle impossible ({exc})")
        return []

    projects = []
    for sec in secs:
        num = _section_num(sec["name"])
        lex = SECTION_LEXICON.get(num, set())
        for p in sec["projects"]:
            status = p["status"].lower()
            if status.startswith("archive"):
                continue
            own = _tok(f"{p['name']} {p['desc']}")
            projects.append({"name": p["name"], "status": status,
                             "own": own, "tokens": own | lex,
                             "section": num, "pct": p["pct"]})

    recs: list[tuple[int, str]] = []
    idea_sections: dict[str, list[str]] = {}
    seen_projects: set[str] = set()
    for name, items in sections:
        for it in items:
            sig = _tok(f"{it['title']} {it.get('desc', '')}")
            strong_hits = sig & STRONG
            if not sig:
                continue
            best: list[tuple[int, dict, set[str]]] = []
            matched_any = False
            for prj in projects:
                if prj["name"] in seen_projects:
                    continue
                overlap_own = sig & prj["own"]
                overlap_lex = sig & (prj["tokens"] - prj["own"])
                if len(overlap_own) >= 2 or (overlap_own and overlap_lex):
                    matched_any = True
                    score = len(overlap_own) * 3 + len(overlap_lex)
                    best.append((score, prj, overlap_own | overlap_lex))
                elif overlap_lex and strong_hits:
                    matched_any = True
                    best.append((1, prj, overlap_lex))
            best.sort(key=lambda x: x[0], reverse=True)
            for score, prj, overlap in best[:1]:
                seen_projects.add(prj["name"])
                words = ", ".join(sorted(overlap)[:4])
                if score >= 3:
                    verb = "intégrer dans" if prj["pct"] >= 20 else "relancer avec"
                    recs.append((score, f"**{verb} `{prj['name']}`** ← [{it['title']}]({it['url']}) (mots : {words})"))
                else:
                    recs.append((1, f"**À surveiller pour `{prj['name']}`** ← [{it['title']}]({it['url']}) ({words})"))
            if not matched_any and len(strong_hits) >= 2:
                for num, lex in SECTION_LEXICON.items():
                    hits = strong_hits & lex
                    if len(hits) >= 2:
                        idea_sections.setdefault(num, []).append(
                            f"[{it['title']}]({it['url']})"
                        )
                        break

    seen = set()
    out = []
    for _, line in sorted(recs, key=lambda x: x[0], reverse=True)[:8]:
        key = line.split("<-")[0]
        if key not in seen:
            seen.add(key)
            out.append("- " + line)
    for num, ideas in idea_sections.items():
        sample = ideas[0]
        out.append(f"**Idée de nouveau repo pour la section S-{num}** : {sample}")
    return out


def ai_recommendations(
    sections: list[tuple[str, list[dict]]], epingle: Path | None
) -> str | None:
    """Analyse LLM des signaux vs projets. None si aucun moteur dispo."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from kuro_llm import ask
    except Exception:
        return None
    if epingle is None or not epingle.exists():
        return None

    sig_lines = []
    for name, items in sections:
        for it in items[:4]:
            desc = f" — {it['desc']}" if it.get("desc") else ""
            sig_lines.append(f"- [{name}] {it['title']}{desc} ({it['url']})")
    signals = "\n".join(sig_lines)[:2500]

    try:
        from generate_portfolio import parse_epingle

        proj_lines = []
        for sec in parse_epingle(epingle):
            for p in sec["projects"]:
                if p["status"].lower().startswith("archive"):
                    continue
                proj_lines.append(f"- {p['name']} ({p['pct']}%, {p['status']}) : {p['desc'][:90]}")
        projects = "\n".join(proj_lines)[:2500]
    except Exception:
        return None

    prompt = (
        "Voici des signaux techniques de la semaine (HN, GitHub, arXiv) :\n"
        f"{signals}\n\n"
        "Voici nos projets internes avec leur avancement :\n"
        f"{projects}\n\n"
        "En te basant sur ces deux listes, donne au maximum 8 recommandations "
        "concrètes : quel signal intégrer ou améliorer dans quel projet, ou quelle "
        "idée de nouveau projet créer pour quelle thématique. Format strict : "
        "une puce par ligne, '- **NomProjet** : action concrète ← signal concerné'. "
        "Réponds en français, sans préambule."
    )
    return ask(prompt, system="Tu es le conseiller stratégique du studio lambda-Section.")


def write_report(full_report: str, out_dir: str | None, stamp: str,
                 root: Path | None = None) -> Path | None:
    """Persiste le rapport radar (sinon il disparait avec TRUTH_DAILY le lendemain)."""
    if not out_dir:
        return None
    try:
        from kuro_paths import confine_arg

        root = root or Path(__file__).resolve().parent.parent
        out_path = confine_arg(out_dir, root, default="RESEARCH_MEMORY")
        out_path.mkdir(parents=True, exist_ok=True)
        safe_stamp = re.sub(r"[^0-9A-Za-z-]", "", stamp) or "latest"
        content = f"# Kuro Radar — {safe_stamp}\n\n{full_report}\n"
        target = out_path / f"radar-{safe_stamp}.md"
        target.write_text(content, encoding="utf-8")
        (out_path / "radar-latest.md").write_text(content, encoding="utf-8")
        print(f"RADAR report: {target}")
        return target
    except Exception as exc:
        print(f"RADAR report erreur: {exc}")
        return None


def post_discord(webhook: str, blocks: list[tuple[str, str]], max_chars: int) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ok = 0
    dead_webhook = False
    for title, body in blocks:
        if dead_webhook:
            break
        while body:
            chunk, body = body[:max_chars], body[max_chars:]
            payload = {
                "username": "Kuro",
                "embeds": [
                    {
                        "title": f"{title} — {stamp}",
                        "description": chunk,
                        "color": 3066993,
                    }
                ],
            }
            try:
                req = urllib.request.Request(
                    webhook,
                    data=json.dumps(payload).encode(),
                    method="POST",
                    headers={
                        "Content-Type": "application/json",
                        "User-Agent": "Kuro/1.0 (lambda-Section bot)",
                    },
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    ok += 1
                    if resp.status != 204:
                        print(f"Discord: HTTP {resp.status}")
            except urllib.error.HTTPError as exc:
                if exc.code in (404, 401, 403):
                    dead_webhook = True
                    print(f"Discord: webhook invalide/supprime (HTTP {exc.code}) — rapport conserve dans RESEARCH_MEMORY")
                else:
                    print(f"Discord erreur: {exc}")
                break
            except Exception as exc:
                print(f"Discord erreur: {exc}")
                break
    print(f"Discord: {ok} message(s) envoye(s)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Kuro Radar — veille hebdo")
    parser.add_argument("--append-truth", default=None, help="TRUTH_DAILY.md à enrichir")
    parser.add_argument("--epingle", default=None, help="Epingle_Projets.md pour l'advisor")
    parser.add_argument("--max-chars", type=int, default=1900)
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent / "RESEARCH_MEMORY"),
                        help="dossier du rapport radar persistant (defaut RESEARCH_MEMORY)")
    parser.add_argument("--no-report", action="store_true", help="ne pas ecrire de fichier rapport")
    args = parser.parse_args()

    token = _github_token()

    sections = collect(token)
    blocks: list[tuple[str, str]] = [
        ("[RADAR] " + name, render_section(name, items)) for name, items in sections
    ]

    recs = build_recommendations(sections, Path(args.epingle) if args.epingle else None)
    if recs:
        blocks.append(("[RADAR] Recommandations (règles)", "\n".join(recs)))

    ai_analysis = ai_recommendations(sections, Path(args.epingle) if args.epingle else None)
    if ai_analysis:
        blocks.append(("[RADAR] Analyse IA", ai_analysis))

    full_report = "\n\n".join(body for _, body in blocks)
    print(full_report)

    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if webhook:
        post_discord(webhook, blocks, args.max_chars)
    else:
        print("DISCORD_WEBHOOK_URL absent - signaux non postes")

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not args.no_report:
        write_report(full_report, args.out_dir, stamp)

    if args.append_truth and os.path.exists(args.append_truth):
        with open(args.append_truth, "a", encoding="utf-8") as fh:
            fh.write(f"\n## Signaux Radar + recommandations (semaine du {stamp})\n\n{full_report}\n")
        print(f"TRUTH_DAILY enriched: {args.append_truth}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
