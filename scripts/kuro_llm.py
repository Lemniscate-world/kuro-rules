#!/usr/bin/env python3
"""kuro_llm.py — client LLM unifié pour l'intelligence Kuro (zéro dépendance).

Chaîne de moteurs (defaut, sans routeur) :
    1. OpenRouter ($OPENROUTER_API_KEY, $OPENROUTER_MODEL + cascade :free)
    2. Groq gratuit ($GROQ_API_KEY, defaut llama-3.3-70b-versatile)
    3. DeepSeek ($DEEPSEEK_API_KEY)
    4. Ollama local, modele explicite $OLLAMA_MODEL non-:cloud (ex: qwen3:8b)
    5. Ollama cloud (:cloud, quota mensuel starter)
    6. Pollinations sans cle (copie OpenQuant, kill-switch KURO_POLLINATIONS=0)
    7. Aucun -> retourne None ; les appelants restent en mode déterministe.
    Quand DeepSeek tombe, la chaine continue seule : local -> cloud ->
    pollinations -> file d attente -> rejouable (--drain).

Tiers (ask tier=) : auto (ordre ci-dessus), routine (gratuit d abord :
local, pollinations, ...), dur (costaud d abord : openrouter, ...).

Routeur opt-in : KURO_ROUTER=litellm (lib optionnelle, jamais obligatoire).
Dernier moteur utilise ecrit dans ~/.kuro/llm_last.json (lu par Xenon).

Usage:
    from kuro_llm import ask
    reply = ask("Résume ces échecs CI...", system="Tu es l'analyste du studio lambda-Section.")
"""

import hashlib
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def _load_dotenv() -> None:
    """Repli .env local (racine repo) si les cles ne sont pas dans l'environnement.

    setdefault uniquement : l'environnement reel gagne toujours (jamais d'ecrasement),
    jamais de secret journalise, jamais d'exception. Sans ce repli, tout affichage
    lance depuis un contexte sans env (Xenon, doctor, API redemarree) voit le
    cerveau "tout off" alors que les cles sont dans .env.
    """
    try:
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if not env_path.exists():
            return
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key and key not in os.environ:
                os.environ[key] = value.strip().strip('"').strip("'")
    except Exception:
        pass


_load_dotenv()

DEFAULT_OPENROUTER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
DEFAULT_OPENROUTER_BASE = "https://openrouter.ai/api/v1"
DEFAULT_DEEPSEEK_BASE = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"
DEFAULT_GROQ_BASE = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_OLLAMA_URL = "http://localhost:11434"

# Cascade gratuite OpenRouter (verifiee le 2026-12-12 via /models) :
# le 1er qui repond gagne. Anciens slugs retires car 404 / devenus payants :
# qwen3-coder:free, deepseek-v4-flash:free, glm-4.5-air:free,
# nemotron-3-super-120b-a12b:free.
# Surchargeable via $OPENROUTER_MODELS (csv). $OPENROUTER_MODEL reste prioritaire.
FREE_OPENROUTER_CASCADE = [
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
    "meta/muse-ember-1.1:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "google/gemma-4-26b-a4b-it:free",
    "openrouter/free",
]

# Uniquement des modèles cloud Ollama (suffixe :cloud) — jamais les locaux.
# Ordre de préférence ; les modèles 403 (abonnement) / 410 (retirés) sont sautés.
CLOUD_PRIORITY = [
    "minimax-m3",
    "kimi-k2.7",
    "glm-5.2",
    "deepseek-v4-pro",
    "minimax-m2.7",
    "glm-5.1",
    "deepseek-v4-flash",
]


def _post(url: str, payload: dict, headers: dict, timeout: int) -> str | None:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Content-Type": "application/json", **headers},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return data
    except Exception:
        return None


def _openrouter_models() -> list[str]:
    """Modeles OpenRouter a essayer dans l ordre (1er qui repond gagne)."""
    raw = os.environ.get("OPENROUTER_MODELS", "")
    models = [m.strip() for m in raw.split(",") if m.strip()]
    if not models:
        primary = os.environ.get("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL)
        models = [primary] + [m for m in FREE_OPENROUTER_CASCADE if m != primary]
    return models


def _openrouter(prompt: str, system: str) -> tuple[str | None, str]:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        return None, "no-key"
    base = os.environ.get("OPENROUTER_BASE", DEFAULT_OPENROUTER_BASE)
    last_status = "no-attempt"
    for model in _openrouter_models():
        data = _post(
            f"{base}/chat/completions",
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": int(os.environ.get("OPENROUTER_MAX_TOKENS", "2500")),
                "temperature": 0.3,
            },
            {"Authorization": f"Bearer {key}",
             "HTTP-Referer": os.environ.get("OPENROUTER_REFERER", "https://github.com/kuro-rules"),
             "X-Title": "Kuro"},
            timeout=120,
        )
        if not data:
            last_status = f"error({model})"
            continue
        _TLS.usage = _openai_usage(data)
        try:
            msg = data["choices"][0]["message"]
            text = (msg.get("content") or "").strip()
            if not text:
                # Modele de raisonnement : le contenu peut rester en 'reasoning'
                text = (msg.get("reasoning") or "").strip()
            if text:
                if model != os.environ.get("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL):
                    print(f"kuro_llm: openrouter cascade = {model}")
                return text, "ok"
            last_status = f"empty({model})"
        except Exception:
            last_status = f"bad-shape({model})"
    return None, last_status


def _groq(prompt: str, system: str) -> tuple[str | None, str]:
    """Jambe gratuite rapide : Groq (compatible OpenAI, free tier genereux)."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return None, "no-key"
    base = os.environ.get("GROQ_BASE", DEFAULT_GROQ_BASE)
    model = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    data = _post(
        f"{base}/chat/completions",
        {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": int(os.environ.get("GROQ_MAX_TOKENS", "2500")),
            "temperature": 0.3,
        },
        {"Authorization": f"Bearer {key}"},
        timeout=120,
    )
    if not data:
        return None, "error"
    _TLS.usage = _openai_usage(data)
    try:
        text = (data["choices"][0]["message"].get("content") or "").strip()
        return (text, "ok") if text else (None, "empty")
    except Exception:
        return None, "bad-shape"


def _deepseek(prompt: str, system: str) -> tuple[str | None, str]:
    """Fallback payant : API DeepSeek (compatible OpenAI)."""
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        return None, "no-key"
    base = os.environ.get("DEEPSEEK_BASE", DEFAULT_DEEPSEEK_BASE)
    model = os.environ.get("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL)
    data = _post(
        f"{base}/chat/completions",
        {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": int(os.environ.get("DEEPSEEK_MAX_TOKENS", "2500")),
            "temperature": 0.3,
        },
        {"Authorization": f"Bearer {key}"},
        timeout=120,
    )
    if not data:
        return None, "error"
    _TLS.usage = _openai_usage(data)
    try:
        msg = data["choices"][0]["message"]
        text = (msg.get("content") or "").strip()
        if not text:
            # Modeles raisonnants (v4-pro) : la reponse reste en reasoning_content
            # si max_tokens trop bas pour finir le raisonnement.
            text = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
        return (text, "ok") if text else (None, "empty")
    except Exception:
        return None, "bad-shape"


def _get_json(url: str, timeout: int = 5):
    req = urllib.request.Request(url, headers={"User-Agent": "Kuro/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def cloud_candidates(base: str) -> list[str]:
    """Liste ordonnée des modèles :cloud disponibles (jamais les locaux)."""
    data = _get_json(f"{base}/api/tags")
    names = [m.get("name", "") for m in (data or {}).get("models", []) if m.get("name")]
    cloud = [n for n in names if n.endswith(":cloud")]
    forced = os.environ.get("OLLAMA_MODEL")
    ordered: list[str] = []
    if forced and forced.endswith(":cloud") and forced in cloud:
        ordered.append(forced)
    for pref in CLOUD_PRIORITY:
        for n in cloud:
            if n.startswith(pref) and n not in ordered:
                ordered.append(n)
    for n in cloud:
        if n not in ordered:
            ordered.append(n)
    return ordered


def _ollama(prompt: str, system: str) -> tuple[str | None, str]:
    base = os.environ.get("OLLAMA_URL", DEFAULT_OLLAMA_URL)
    candidates = cloud_candidates(base)
    if not candidates:
        return None, "no-cloud-model"
    last_status = "no-attempt"
    for model in candidates:
        data = _post(
            f"{base}/api/generate",
            {"model": model, "prompt": f"{system}\n\n{prompt}", "stream": False},
            {},
            timeout=300,
        )
        if not data:
            last_status = f"unreachable({model})"
            continue
        try:
            text = data.get("response", "").strip()
            if text:
                print(f"kuro_llm: moteur ollama cloud = {model}")
                return text, "ok"
            last_status = f"empty({model})"
        except Exception:
            last_status = f"bad-shape({model})"
    return None, last_status


def _local_ollama(prompt: str, system: str) -> tuple[str | None, str]:
    """Jambe locale : modele Ollama NON-cloud explicite via $OLLAMA_MODEL.

    Jamais d auto-choix (un 17 Go ou un embedding par defaut = piege).
    Exemple : OLLAMA_MODEL=qwen3:8b (5 Go, tient en VRAM 8 Go).
    """
    model = os.environ.get("OLLAMA_MODEL")
    if not model:
        return None, "no-local-model"
    if model.endswith(":cloud"):
        return None, "cloud-not-here"
    base = os.environ.get("OLLAMA_URL", DEFAULT_OLLAMA_URL)
    tags = _get_json(f"{base}/api/tags") or {}
    names = [m.get("name", "") for m in tags.get("models", []) if m.get("name")]
    if model not in names:
        return None, f"not-pulled({model})"
    data = _post(
        f"{base}/api/generate",
        {"model": model, "prompt": f"{system}\n\n{prompt}", "stream": False,
         "options": {"num_predict": int(os.environ.get("OLLAMA_MAX_TOKENS", "1200"))}},
        {},
        timeout=300,
    )
    if not data:
        return None, f"unreachable({model})"
    _TLS.usage = _ollama_usage(data)
    try:
        text = data.get("response", "").strip()
        return (text, "ok") if text else (None, f"empty({model})")
    except Exception:
        return None, f"bad-shape({model})"


def _llm_last_path() -> Path:
    return Path.home() / ".kuro" / "llm_last.json"


def _prompt_hash(prompt: str) -> str:
    try:
        return hashlib.sha256(prompt.encode("utf-8", "ignore")).hexdigest()[:16]
    except Exception:
        return "unhashable"


def _cache_path() -> Path:
    return Path.home() / ".kuro" / "llm_cache.json"


def _cache_load() -> dict:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _cache_lookup(prompt: str) -> str | None:
    """Reponse exacte en cache (TTL defaut 7 j). Jamais d exception."""
    if os.environ.get("KURO_CACHE", "1") == "0":
        return None
    try:
        entry = _cache_load().get(_prompt_hash(prompt)) or {}
        ttl = int(os.environ.get("KURO_CACHE_TTL", "604800"))
        if ttl <= 0 or time.time() - float(entry.get("at", 0)) > ttl:
            return None
        return entry.get("text") or None
    except Exception:
        return None


def _cache_store(prompt: str, text: str) -> None:
    try:
        cache = _cache_load()
        cache[_prompt_hash(prompt)] = {"text": text, "at": time.time()}
        while len(cache) > 200:  # borne memoire : on oublie le plus vieux
            cache.pop(next(iter(cache)))
        _cache_path().write_text(json.dumps(cache), encoding="utf-8")
    except Exception:
        pass


def _queue_path() -> Path:
    return Path.home() / ".kuro" / "llm_queue.jsonl"


def _queue_pending(prompt: str, system: str, tier: str) -> None:
    """File d attente des appels sans cerveau (dedup par hash, cap 100)."""
    try:
        wanted = _prompt_hash(prompt)
        kept: list[dict] = []
        attempts = 0
        path = _queue_path()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    item = json.loads(line)
                except Exception:
                    continue
                if not isinstance(item, dict):
                    continue
                if item.get("hash") == wanted:
                    attempts = int(item.get("attempts", 0))
                    continue
                kept.append(item)
        kept.append({"hash": wanted, "prompt": prompt[:2000], "system": system[:500],
                     "tier": tier, "attempts": attempts + 1, "at": time.time()})
        path.write_text("\n".join(json.dumps(i) for i in kept[-100:]), encoding="utf-8")
    except Exception:
        pass


def drain_queue(limit: int = 5) -> list[dict]:
    """Rejoue la file quand un cerveau est revenu. Jamais d exception."""
    try:
        path = _queue_path()
        items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        items = [i for i in items if isinstance(i, dict)]
    except Exception:
        return []
    # On libere d abord : les echecs se re-file via ask() (attempts+1).
    todo, later = items[: max(1, limit)], items[max(1, limit):]
    try:
        path.write_text("\n".join(json.dumps(i) for i in later), encoding="utf-8")
    except Exception:
        pass
    results: list[dict] = []
    for item in todo:
        text = ask(item.get("prompt", ""), system=item.get("system", ""),
                   tier=item.get("tier", "auto"))
        if text:
            results.append({"prompt": item.get("prompt", "")[:120],
                            "engine": "drained", "text": text[:500]})
    return results


def _record_brain(engine: str | None, seconds: float, prompt: str = "",
                  model: str = "") -> None:
    """Dernier cerveau utilise (lu par Xenon). Jamais bloquant.

    prompt_hash = empreinte 16 hex (pas le texte : pas de fuite).
    model = label complet ("openrouter/nvidia/...:free", "" si routeur/cache).
    Sert a mesurer le taux de repetition avant tout cache (cf. GPTCache).
    """
    try:
        path = _llm_last_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        digest = _prompt_hash(prompt)
        path.write_text(
            json.dumps({"engine": engine or "deterministe",
                        "model": model or "",
                        "latency_s": round(seconds, 1),
                        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "prompt_hash": digest}),
            encoding="utf-8",
        )
    except Exception:
        pass


def _usage_path() -> Path:
    return _llm_last_path().parent / "llm_usage.jsonl"


# Cout estime $ / 1M tokens (mix entree+sortie, ordre de grandeur, variable
# selon modele exact — affiche comme ~est dans le TUI, jamais facture).
# Regle d honestete : 0.0 = vraiment gratuit (tiers :free, local, cache),
# None = prix inconnu (le TUI affiche ~$? au lieu de mentir $0.0000).
# Table versionnee dans llm_pricing.json (repli integre si absent) :
# mettre a jour version+date a chaque revision des prix.
_USAGE_COST_PER_MTOK = {
    "groq": 0.0,
    "nvidia": 0.0,
    "gemini": 0.0,
    "hf": 0.0,
    "mistral": 0.0,
    "deepseek": 1.0,
    "ollama-cloud": 2.0,
    "litellm:openrouter": 0.0,
    "litellm:groq": 0.0,
    "litellm:nvidia": 0.0,
    "litellm:gemini": 0.0,
    "litellm:huggingface": 0.0,
    "litellm:mistral": 0.0,
    "litellm:deepseek": 1.0,
    "pollinations": 0.0,
    "cache": 0.0,
    "deterministe": 0.0,
    "ollama-local": 0.0,
    "ollama": 0.0,
    "local": 0.0,
}
_PRICING_CACHE: dict = {}
_FREE_LEG_NAMES = {"ollama-local", "ollama", "local", "pollinations",
                   "groq", "nvidia", "gemini", "hf", "mistral",
                   "cache", "deterministe"}


def _pricing_doc() -> dict:
    """Document prix complet (rates legacy + models in/cached/out), avec repli."""
    if _PRICING_CACHE.get("rates"):
        return _PRICING_CACHE
    try:
        path = Path(__file__).resolve().parent / "llm_pricing.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        rates = data.get("rates") if isinstance(data, dict) else None
        if not isinstance(rates, dict) or not rates:
            raise ValueError("table vide")
        _PRICING_CACHE.update({
            "rates": rates,
            "version": int(data.get("version", 0) or 0),
            "updated": str(data.get("updated") or "?"),
            "models": data.get("models") if isinstance(data.get("models"), dict) else {},
            "free_providers": data.get("free_providers")
            if isinstance(data.get("free_providers"), list) else [],
            "providers": data.get("providers")
            if isinstance(data.get("providers"), dict) else {},
        })
        return _PRICING_CACHE
    except Exception:
        _PRICING_CACHE.update({
            "rates": dict(_USAGE_COST_PER_MTOK),
            "version": 0,
            "updated": "built-in",
            "models": {},
            "free_providers": [],
            "providers": {},
        })
        return _PRICING_CACHE


def _pricing_table() -> tuple[dict, int, str]:
    """(rates, version, updated) depuis llm_pricing.json, sinon repli integre."""
    doc = _pricing_doc()
    return doc["rates"], doc["version"], doc["updated"]


def pricing_version() -> str:
    """'v1 @2026-10-07' pour affichage (jamais d exception)."""
    try:
        _, version, updated = _pricing_table()
        return f"v{version} @{updated}"
    except Exception:
        return "v? @?"


def _model_rate(model: str, engine: str | None) -> float | None:
    """$/MTok blended pour un appel, ou None si prix inconnu.

    Le modele exact decide, pas la jambe : un :free OpenRouter coute 0
    (vrai zero) mais un modele payant non tarife rend None — le TUI
    affiche alors un compteur "cout inconnu" au lieu de $0.0000.
    """
    m = (model or "").lower()
    if ":free" in m:
        return 0.0
    rates, _version, _updated = _pricing_table()
    leg = ((engine or "").split("/")[0].split(":")[0] or "").lower()
    if leg in ("", "cache", "deterministe", "local", "ollama-local",
               "ollama", "pollinations",
               "groq", "nvidia", "gemini", "hf", "mistral"):
        return 0.0
    if leg in rates:
        return rates[leg]
    if leg == "cloud":
        return rates.get("ollama-cloud")
    if (engine or "").lower().startswith("litellm:"):
        return rates.get(engine.lower().split("/")[0], None)
    return None


def _provider_of(engine: str | None, model: str = "") -> str:
    """Provider normalise (litellm: prefix retire, camp de l URL retire)."""
    e = (engine or "").strip().lower()
    if e.startswith("litellm:"):
        e = e.split(":", 1)[1]
    e = e.split("/")[0].strip()
    if e in ("", "?"):
        m = (model or "").strip().lower()
        if "/" in m:
            e = m.split("/", 1)[0]
    return e


def _model_rates(model: str, engine: str | None) -> dict | None:
    """Tarifs par tokens {input, cached_input, output} $/MTok, ou None.

    Regle honnete : modele :free / provider gratuit -> zero explicite ;
    provider payant (openrouter/gpt-4o, modal inconnu...) -> None.
    """
    m = (model or "").strip().lower()
    if ":free" in m or m in ("openrouter/free", "free"):
        return {"input": 0.0, "cached_input": 0.0, "output": 0.0,
                "key": m or "free", "label": m}
    doc = _pricing_doc()
    models = doc.get("models") or {}
    provider = _provider_of(engine, model)
    slug = m
    if provider and slug.startswith(provider + "/"):
        slug = slug[len(provider) + 1:]
    candidates: list[str] = []
    if provider and slug:
        candidates.append(f"{provider}/{slug}")
    if provider and m:
        candidates.append(m)
    if m:
        candidates.append(m)
    for cand in candidates:
        entry = models.get(cand)
        if isinstance(entry, dict):
            try:
                inp = float(entry.get("input", 0.0))
                out = float(entry.get("output", 0.0))
                cached = float(entry.get("cached_input", inp))
                return {
                    "input": inp, "cached_input": cached, "output": out,
                    "key": cand.lower(),
                    "label": str(entry.get("label") or cand),
                }
            except (TypeError, ValueError):
                continue
    if slug and "/" not in slug:
        matches = [k for k in models if k.lower().endswith("/" + slug)]
        if len(matches) == 1 and isinstance(models[matches[0]], dict):
            entry = models[matches[0]]
            try:
                inp = float(entry.get("input", 0.0))
                out = float(entry.get("output", 0.0))
                cached = float(entry.get("cached_input", inp))
                return {
                    "input": inp, "cached_input": cached, "output": out,
                    "key": matches[0].lower(),
                    "label": str(entry.get("label") or matches[0]),
                }
            except (TypeError, ValueError):
                pass
    free_providers = {str(x).lower() for x in (doc.get("free_providers") or [])}
    if provider in _FREE_LEG_NAMES or provider in free_providers:
        return {"input": 0.0, "cached_input": 0.0, "output": 0.0,
                "key": provider, "label": provider}
    return None


def _usage_cost(model: str, engine: str | None, total_tokens: int,
                in_tok: int | None = None, out_tok: int | None = None,
                cached_tokens: int = 0) -> tuple[float | None, str]:
    """(cout_usd, methode) : per_token > gratuit > blended legacy > inconnu."""
    rates = _model_rates(model, engine)
    if rates is not None:
        if rates["input"] == 0.0 and rates["output"] == 0.0:
            return 0.0, "free"
        if in_tok is not None and out_tok is not None:
            inp = max(0, int(in_tok))
            out = max(0, int(out_tok))
            cached = max(0, min(int(cached_tokens or 0), inp))
            raw = ((inp - cached) * rates["input"]
                   + cached * rates["cached_input"]
                   + out * rates["output"])
            return round(raw / 1_000_000, 6), "per_token"
    rate = _model_rate(model, engine)
    if rate is None:
        return None, "unknown"
    cost = round(max(0, int(total_tokens or 0)) * rate / 1_000_000, 6)
    return cost, ("free" if rate == 0.0 else "blended")


# Compteurs reels du dernier appel, par thread (l API est multi-thread) :
# les jambes y deposent {"total_tokens": N, "prompt_tokens": ..,
# "completion_tokens": .., "cached_tokens": ..}, _done les consomme et efface.
_TLS = threading.local()


def _int_or_none(value) -> int | None:
    try:
        return None if value is None else int(value)
    except (TypeError, ValueError):
        return None


def _openai_usage(data: dict) -> dict | None:
    """Tokens d une reponse OpenAI-like, separes in/out/cached (None si absent)."""
    try:
        u = data.get("usage") or {}
        if not isinstance(u, dict):
            return None
        prompt = _int_or_none(u.get("prompt_tokens"))
        completion = _int_or_none(u.get("completion_tokens"))
        total = _int_or_none(u.get("total_tokens"))
        if not total or total <= 0:
            total = (prompt or 0) + (completion or 0)
        if total <= 0:
            return None
        details = u.get("prompt_tokens_details") or u.get("input_tokens_details") or {}
        cached = 0
        if isinstance(details, dict):
            cached = _int_or_none(details.get("cached_tokens")) or 0
        if not cached:
            cached = (_int_or_none(u.get("prompt_cache_hit_tokens"))
                      or _int_or_none(u.get("cached_tokens")) or 0)
        return {
            "total_tokens": total,
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "cached_tokens": max(0, int(cached or 0)),
        }
    except Exception:
        return None


def _ollama_usage(data: dict) -> dict | None:
    """Tokens d une reponse Ollama /api/generate (None si absent)."""
    try:
        prompt = int(data.get("prompt_eval_count", 0) or 0)
        completion = int(data.get("eval_count", 0) or 0)
        total = prompt + completion
        return ({"total_tokens": total, "prompt_tokens": prompt,
                 "completion_tokens": completion, "cached_tokens": 0}
                if total > 0 else None)
    except Exception:
        return None


def _record_usage(engine: str | None, seconds: float, prompt: str = "",
                  text: str | None = None, total_tokens: int | None = None,
                  legs: list | None = None, model: str = "",
                  usage: dict | None = None) -> None:
    """Une ligne JSON par appel LLM (lu par Xenon : couts estimes).

    Tokens reels si fournis (in/out/cached separes quand le provider les
    expose), sinon estimes ~ caracteres/4 (convention).
    legs = [[jambe, statut]...] de la tentative (vide si routeur/cache).
    model = label complet pour le cout et l affichage ("" si inconnu).
    est_cost_usd = null quand le prix est inconnu (jamais 0 par defaut).
    Jamais bloquant, jamais d exception.
    """
    try:
        prompt_chars = len(prompt or "")
        resp_chars = len(text or "")
        u = usage if isinstance(usage, dict) else {}
        in_tok = _int_or_none(u.get("prompt_tokens"))
        out_tok = _int_or_none(u.get("completion_tokens"))
        cached = max(0, int(_int_or_none(u.get("cached_tokens")) or 0))
        if total_tokens is None:
            total_tokens = round((prompt_chars + resp_chars) / 4)
            reels = False
            if in_tok is None:
                in_tok = round(prompt_chars / 4)
                out_tok = max(0, total_tokens - in_tok)
            elif out_tok is None:
                out_tok = max(0, total_tokens - in_tok)
        else:
            reels = True
            if in_tok is not None and out_tok is None:
                out_tok = max(0, int(total_tokens) - in_tok)
            elif out_tok is not None and in_tok is None:
                in_tok = max(0, int(total_tokens) - out_tok)
        if cached and in_tok is not None:
            cached = min(cached, max(0, int(in_tok)))
        cost, cost_method = _usage_cost(
            model, engine, int(total_tokens or 0), in_tok, out_tok, cached)
        path = _usage_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"day": time.strftime("%Y-%m-%d"),
                 "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "engine": engine or "deterministe",
                 "provider": _provider_of(engine, model),
                 "model": model or "",
                 "latency_s": round(seconds, 1),
                 "prompt_chars": prompt_chars, "resp_chars": resp_chars,
                 "tokens": total_tokens,
                 "tokens_in": in_tok,
                 "tokens_out": out_tok,
                 "tokens_cached": cached,
                 "tokens_reels": reels,
                 "ok": text is not None,
                 "legs": [[str(a), str(b)] for a, b in (legs or [])][:8],
                 "price_version": pricing_version(),
                 "cost_method": cost_method,
                 "est_cost_usd": cost}
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        # borne : garde les 2000 dernieres lignes
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > 2000:
                path.write_text("\n".join(lines[-2000:]) + "\n", encoding="utf-8")
        except Exception:
            pass
    except Exception:
        pass


def _litellm_router(prompt: str, system: str) -> tuple[str | None, str]:
    """Routeur externe opt-in (KURO_ROUTER=litellm). Toujours sans crash.

    Ordre = chaine Kuro (openrouter, groq, deepseek, local). Absent ou non
    configure -> repli sur la chaine interne (l appelant continue).
    """
    if os.environ.get("KURO_ROUTER") != "litellm":
        return None, "router-off"
    fallbacks: list[str] = []
    local_model = os.environ.get("OLLAMA_MODEL")
    if local_model and not local_model.endswith(":cloud"):
        fallbacks.append(f"ollama/{local_model}")
    if os.environ.get("OPENROUTER_API_KEY"):
        fallbacks.append("openrouter/" + os.environ.get(
            "OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL))
    if os.environ.get("GROQ_API_KEY"):
        fallbacks.append("groq/" + os.environ.get(
            "GROQ_MODEL", DEFAULT_GROQ_MODEL))
    if os.environ.get("NVIDIA_API_KEY"):
        fallbacks.append("nvidia_nim/" + os.environ.get(
            "NVIDIA_MODEL", "moonshotai/kimi-k3"))
    if os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_AI_KEY", ""):
        fallbacks.append("gemini/" + os.environ.get(
            "GEMINI_MODEL", "gemini-2.5-flash"))
    if os.environ.get("HF_TOKEN", "") or os.environ.get("HUGGINGFACE_API_KEY", ""):
        fallbacks.append("huggingface/" + os.environ.get(
            "HF_MODEL", "zai-org/GLM-5.3"))
    if os.environ.get("MISTRAL_API_KEY"):
        fallbacks.append("mistral/" + os.environ.get(
            "MISTRAL_MODEL", "mistral-small-latest"))
    if os.environ.get("DEEPSEEK_API_KEY"):
        fallbacks.append("deepseek/" + os.environ.get(
            "DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL))
    if not fallbacks:
        return None, "router-empty"
    try:
        import litellm
    except ImportError:
        return None, "no-litellm"
    if "OLLAMA_API_BASE" not in os.environ:
        os.environ["OLLAMA_API_BASE"] = os.environ.get("OLLAMA_URL", DEFAULT_OLLAMA_URL)
    primary, rest = fallbacks[0], fallbacks[1:]
    try:
        resp = litellm.completion(
            model=primary,
            fallbacks=rest or None,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=2500,
            timeout=150,
        )
        text = (resp.choices[0].message.content or "").strip()
        try:
            raw = resp.usage
            prompt_tok = _int_or_none(getattr(raw, "prompt_tokens", None))
            completion_tok = _int_or_none(getattr(raw, "completion_tokens", None))
            cached = 0
            details = getattr(raw, "prompt_tokens_details", None)
            if details is not None:
                cached = _int_or_none(getattr(details, "cached_tokens", None)) or 0
            total_tok = (prompt_tok or 0) + (completion_tok or 0)
            _TLS.usage = {
                "total_tokens": total_tok,
                "prompt_tokens": prompt_tok,
                "completion_tokens": completion_tok,
                "cached_tokens": max(0, cached),
            } if total_tok > 0 else None
        except Exception:
            _TLS.usage = None
        if text:
            return text, f"litellm:{primary}"
        return None, "litellm-empty"
    except Exception as exc:
        return None, f"litellm-error({type(exc).__name__})"


def _pollinations(prompt: str, system: str) -> tuple[str | None, str]:
    """Filet sans cle, copie du pattern OpenQuant (1 req/15s anonyme).

    Kill-switch : KURO_POLLINATIONS=0. Jamais avant les jambes avec cle.
    """
    if os.environ.get("KURO_POLLINATIONS", "1") == "0":
        return None, "disabled"
    data = _post(
        "https://text.pollinations.ai/openai",
        {"model": "openai",
         "messages": [{"role": "system", "content": system},
                      {"role": "user", "content": prompt}],
         "max_tokens": int(os.environ.get("POLLINATIONS_MAX_TOKENS", "1200")),
         "temperature": 0.3},
        {},
        timeout=120,
    )
    if not data:
        return None, "error"
    _TLS.usage = _openai_usage(data)
    try:
        msg = data["choices"][0]["message"]
        text = (msg.get("content") or msg.get("reasoning") or "").strip()
        return (text, "ok") if text else (None, "empty")
    except Exception:
        return None, "bad-shape"


# Disjoncteur (copie du pattern OpenQuant) : 3 echecs reels consecutifs
# -> jambe sautee pendant KURO_CB_COOLDOWN (defaut 1800 s). Les statuts
# de non-configuration ne comptent jamais (pas de inutile).
_CB_FAILS = 3
_CB_CONFIG_STATUSES = {"no-key", "no-local-model", "cloud-not-here", "disabled",
                       "not-pulled", "no-cloud-model", "router-off", "no-litellm",
                       "router-empty"}


def _breaker_path() -> Path:
    return Path.home() / ".kuro" / "llm_breaker.json"


def _breaker_cooldown() -> int:
    try:
        return max(60, int(os.environ.get("KURO_CB_COOLDOWN", "1800")))
    except Exception:
        return 1800


def _breaker_skip(label: str) -> str | None:
    """Message restant si disjoncte, sinon None. Jamais d exception."""
    try:
        state = json.loads(_breaker_path().read_text(encoding="utf-8"))
        entry = state.get(label) or {}
        left = float(entry.get("cool_until", 0) or 0) - time.time()
        if left > 0:
            return f"breaker {max(1, round(left / 60))} min restantes"
        return None
    except Exception:
        return None


def _breaker_note(label: str, failed: bool) -> None:
    """Succes -> reset ; echec reel -> compteur, disjoncte apres 3."""
    try:
        path = _breaker_path()
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(state, dict):
                state = {}
        except Exception:
            state = {}
        if failed:
            entry = state.get(label) or {}
            fails = int(entry.get("fails", 0) or 0) + 1
            entry = {"fails": fails, "cool_until": 0.0}
            if fails >= _CB_FAILS:
                entry["cool_until"] = time.time() + _breaker_cooldown()
            state[label] = entry
        else:
            state.pop(label, None)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass


def _chat_completions(base: str, model: str, key: str, prompt: str,
                      system: str, timeout: int = 120,
                      extra_headers: dict | None = None,
                      max_tokens: int = 1200) -> tuple[str | None, str]:
    """Appel OpenAI chat/completions generique (copie du pattern OpenQuant).

    Retourne (texte, "ok") ou (None, statut). Jamais d exception levee
    (les erreurs reseau remontent en "error" via _post).
    """
    if not key:
        return None, "no-key"
    headers = {"Authorization": f"Bearer {key}"}
    if extra_headers:
        headers.update(extra_headers)
    data = _post(
        f"{base.rstrip('/')}/chat/completions",
        {"model": model,
         "messages": [{"role": "system", "content": system},
                      {"role": "user", "content": prompt}],
         "max_tokens": int(os.environ.get("KURO_CHAT_MAX_TOKENS", str(max_tokens))),
         "temperature": 0.3},
        headers,
        timeout=timeout,
    )
    if not data:
        return None, "error"
    _TLS.usage = _openai_usage(data)
    try:
        msg = data["choices"][0]["message"]
        text = (msg.get("content") or msg.get("reasoning") or "").strip()
        return (text, "ok") if text else (None, "empty")
    except Exception:
        return None, "bad-shape"


def _nvidia(prompt: str, system: str) -> tuple[str | None, str]:
    """NVIDIA Build gratuit (Kimi K3, le + intelligent gratuit)."""
    return _chat_completions(
        os.environ.get("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        os.environ.get("NVIDIA_MODEL", "moonshotai/kimi-k3"),
        os.environ.get("NVIDIA_API_KEY", ""), prompt, system, timeout=150)


def _gemini(prompt: str, system: str) -> tuple[str | None, str]:
    """Gemini gratuit permanent (1M ctx). Cle : aistudio.google.com."""
    return _chat_completions(
        os.environ.get("GEMINI_BASE_URL",
                       "https://generativelanguage.googleapis.com/v1beta/openai/"),
        os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
        os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_AI_KEY", ""),
        prompt, system, timeout=120)


def _hf(prompt: str, system: str) -> tuple[str | None, str]:
    """HuggingFace Inference Providers (free tier + credits mensuels)."""
    return _chat_completions(
        os.environ.get("HF_BASE_URL", "https://router.huggingface.co/v1"),
        os.environ.get("HF_MODEL", "zai-org/GLM-5.3"),
        os.environ.get("HF_TOKEN", "") or os.environ.get("HUGGINGFACE_API_KEY", ""),
        prompt, system, timeout=150)


def _mistral(prompt: str, system: str) -> tuple[str | None, str]:
    """Mistral free tier (quotas justes). Cle : console.mistral.ai."""
    return _chat_completions(
        os.environ.get("MISTRAL_BASE_URL", "https://api.mistral.ai/v1"),
        os.environ.get("MISTRAL_MODEL", "mistral-small-latest"),
        os.environ.get("MISTRAL_API_KEY", ""), prompt, system, timeout=120)


def _legs_for_tier(tier: str) -> list[tuple]:
    """Ordre des jambes par besoin : routine=gratuit d abord, dur=costaud d abord."""
    g = globals()  # resolu a l appel (les tests monkeypatchent ces noms)
    table = {
        "openrouter": (g["_openrouter"],
                       "openrouter/" + os.environ.get(
                           "OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL),
                       {"no-key"}),
        "groq": (g["_groq"],
                 "groq/" + os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL),
                 {"no-key"}),
        "nvidia": (g["_nvidia"],
                   "nvidia/" + os.environ.get("NVIDIA_MODEL", "moonshotai/kimi-k3"),
                   {"no-key"}),
        "gemini": (g["_gemini"],
                   "gemini/" + os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
                   {"no-key"}),
        "hf": (g["_hf"],
               "hf/" + os.environ.get("HF_MODEL", "zai-org/GLM-5.3"),
               {"no-key"}),
        "mistral": (g["_mistral"],
                    "mistral/" + os.environ.get("MISTRAL_MODEL", "mistral-small-latest"),
                    {"no-key"}),
        "deepseek": (g["_deepseek"],
                     "deepseek/" + os.environ.get(
                         "DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
                     {"no-key"}),
        "local": (g["_local_ollama"], "ollama-local",
                  {"no-local-model", "cloud-not-here"}),
        "cloud": (g["_ollama"], "ollama-cloud", set()),
        "pollinations": (g["_pollinations"], "pollinations", {"disabled"}),
    }
    orders = {
        "routine": ["local", "pollinations", "groq", "nvidia", "gemini",
                    "hf", "mistral", "openrouter", "deepseek", "cloud"],
        "dur": ["openrouter", "deepseek", "nvidia", "groq", "gemini", "hf",
                "mistral", "cloud", "local", "pollinations"],
        "auto": ["openrouter", "groq", "deepseek", "nvidia", "gemini", "hf",
                 "mistral", "local", "cloud", "pollinations"],
    }
    return [table[name] for name in orders.get(tier, orders["auto"])]


def _alert_brain_down() -> None:
    """Discord : cerveau indisponible (cycle complet uniquement, 1 fois / 24h max).

    La sentinelle 30min tourne sur VM fraiche (/tmp vide) : sans ce garde, chaque
    run re-poste l'alerte. KURO_FULL vaut 'false' en sentinelle, 'true' en cycle
    complet, absent en local (alerte autorisee).
    """
    if os.environ.get("KURO_FULL") == "false":
        return
    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook:
        return
    import tempfile

    marker = Path(tempfile.gettempdir()) / "kuro_brain_alert.timestamp"
    now = time.time()
    try:
        if marker.exists() and now - float(marker.read_text().strip() or 0) < 86400:
            return
        marker.write_text(str(now))
    except Exception:
        pass
    payload = {
        "username": "Kuro",
        "embeds": [
            {
                "title": "[ALERTE] Cerveau LLM indisponible",
                "description": (
                    f"OpenRouter ({os.environ.get('OPENROUTER_MODEL', DEFAULT_OPENROUTER_MODEL)}) "
                    "et Ollama cloud injoignables. "
                    + ("DeepSeek : cle absente — `gh secret set DEEPSEEK_API_KEY --repo Lemniscate-world/kuro-rules`. "
                       if not os.environ.get("DEEPSEEK_API_KEY") else "DeepSeek : cle presente mais appel en echec. ")
                    + "Le robot continue en mode déterministe."
                ),
                "color": 16098851,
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
        with urllib.request.urlopen(req, timeout=15):
            print("kuro_llm: alerte cerveau postée")
    except Exception as exc:
        print(f"kuro_llm: alerte impossible ({exc})")


def ask(prompt: str, system: str = "Tu es l'analyste du studio lambda-Section.",
        tier: str = "auto") -> str | None:
    """Chaîne : routeur opt-in, puis jambes dans l ordre du tier."""
    start = time.monotonic()

    def _done(text: str | None, engine: str, trail: list | None = None,
              model: str = "") -> str | None:
        seconds = time.monotonic() - start
        usage = getattr(_TLS, "usage", None)
        _TLS.usage = None
        tokens = None
        try:
            tokens = int((usage or {}).get("total_tokens", 0)) or None
        except Exception:
            tokens = None
        _record_brain(engine if text else None, seconds, prompt, model)
        _record_usage(engine if text else None, seconds, prompt, text, tokens,
                      trail or [], model, usage=usage)
        if text:
            _cache_store(prompt, text)
        return text

    text, status = _litellm_router(prompt, system)
    if text:
        print(f"kuro_llm: routeur litellm ok ({status})")
        return _done(text, status, [], model=status)
    if status not in ("router-off", "no-litellm", "router-empty"):
        print(f"kuro_llm: routeur litellm indisponible ({status})")
    cached = _cache_lookup(prompt)
    if cached:
        print("kuro_llm: cache exact ok (0 appel)")
        return _done(cached, "cache", [])
    trail: list = []
    for _fn, label, quiet in _legs_for_tier(tier):
        short = label.split("/")[0]
        skip_msg = _breaker_skip(short)
        if skip_msg is not None:
            trail.append([short, "breaker-cool"])
            continue
        text, status = _fn(prompt, system)
        trail.append([short, status])
        if text:
            print(f"kuro_llm: {label} ok")
            _breaker_note(short, False)
            return _done(text, short, trail, model=label)
        _breaker_note(short, status not in quiet
                      and status not in _CB_CONFIG_STATUSES)
        if status not in quiet:
            print(f"kuro_llm: {label} indisponible ({status})")
    print("kuro_llm: toutes jambes epuisees, mode deterministe")
    _queue_pending(prompt, system, tier)
    _alert_brain_down()
    return _done(None, None, trail)


def _recent_leg_outcomes(limit: int = 60) -> dict[str, str]:
    """Dernier statut connu par jambe (historique local). Jamais d exception."""
    out: dict[str, str] = {}
    try:
        lines = _usage_path().read_text(encoding="utf-8").splitlines()[-limit:]
    except Exception:
        return out
    for line in lines:
        try:
            entry = json.loads(line)
        except Exception:
            continue
        if not isinstance(entry, dict):
            continue
        for pair in entry.get("legs") or []:
            try:
                out[str(pair[0])] = str(pair[1])
            except Exception:
                continue
    return out


def _norm_leg(engine: str | None) -> str:
    name = (engine or "").strip()
    if name.startswith("litellm:"):
        name = name[len("litellm:"):]
    return name.split("/")[0] or "?"


def brain_status() -> list[dict]:
    """Etat live des jambes SANS depenser de tokens (cles + tags + historique).

    state : ok (prouve recent) | down (echec recent) | off (non configure) |
    unknown (configure jamais teste) | on (toujours pret). Jamais d exception.
    """
    rows: list[dict] = []
    try:
        recent = _recent_leg_outcomes()

        def _keyed(name: str, var: str, var2: str = "") -> None:
            key = os.environ.get(var, "") or (os.environ.get(var2, "") if var2 else "")
            if not key:
                rows.append({"leg": name, "state": "off", "detail": "pas de cle"})
            elif recent.get(name) == "ok":
                rows.append({"leg": name, "state": "ok", "detail": "repond"})
            elif recent.get(name):
                rows.append({"leg": name, "state": "down",
                             "detail": str(recent[name])[:40]})
            else:
                rows.append({"leg": name, "state": "unknown",
                             "detail": "configure, jamais teste"})

        _keyed("openrouter", "OPENROUTER_API_KEY")
        _keyed("groq", "GROQ_API_KEY")
        _keyed("nvidia", "NVIDIA_API_KEY")
        _keyed("gemini", "GEMINI_API_KEY", "GOOGLE_AI_KEY")
        _keyed("hf", "HF_TOKEN", "HUGGINGFACE_API_KEY")
        _keyed("mistral", "MISTRAL_API_KEY")
        _keyed("deepseek", "DEEPSEEK_API_KEY")

        model = os.environ.get("OLLAMA_MODEL")
        if not model or model.endswith(":cloud"):
            rows.append({"leg": "local", "state": "off",
                         "detail": "OLLAMA_MODEL absent"})
        else:
            tags = _get_json(
                f"{os.environ.get('OLLAMA_URL', DEFAULT_OLLAMA_URL)}/api/tags") or {}
            names = [m.get("name", "") for m in tags.get("models", [])]
            if not tags:
                rows.append({"leg": "local", "state": "down",
                             "detail": "daemon injoignable"})
            elif model in names:
                rows.append({"leg": "local", "state": "ok",
                             "detail": f"modele {model}"})
            else:
                rows.append({"leg": "local", "state": "off",
                             "detail": "non telecharge"})

        if cloud_candidates(os.environ.get("OLLAMA_URL", DEFAULT_OLLAMA_URL)):
            rows.append({"leg": "ollama-cloud", "state": "unknown",
                         "detail": "quota starter ?"})
        else:
            rows.append({"leg": "ollama-cloud", "state": "off",
                         "detail": "aucun modele :cloud"})

        if os.environ.get("KURO_POLLINATIONS", "1") == "0":
            rows.append({"leg": "pollinations", "state": "off",
                         "detail": "desactive"})
        else:
            rows.append({"leg": "pollinations", "state": "unknown",
                         "detail": "1 req/15s, jamais sonde"})

        if os.environ.get("KURO_ROUTER") != "litellm":
            rows.append({"leg": "litellm", "state": "off",
                         "detail": "routeur non arme"})
        else:
            try:
                import litellm  # noqa: F401

                rows.append({"leg": "litellm", "state": "on",
                             "detail": "routeur arme"})
            except ImportError:
                rows.append({"leg": "litellm", "state": "down",
                             "detail": "lib absente"})
    except Exception:
        pass
    return rows


def available() -> str | None:
    """Nom du moteur dispo sans consommer d'appel."""
    if os.environ.get("OPENROUTER_API_KEY"):
        return "openrouter"
    if os.environ.get("GROQ_API_KEY"):
        return "groq"
    if os.environ.get("DEEPSEEK_API_KEY"):
        return "deepseek"
    local_model = os.environ.get("OLLAMA_MODEL")
    if local_model and not local_model.endswith(":cloud"):
        tags = _get_json(
            f"{os.environ.get('OLLAMA_URL', DEFAULT_OLLAMA_URL)}/api/tags") or {}
        if local_model in [m.get("name", "") for m in tags.get("models", [])]:
            return "ollama-local"
    if cloud_candidates(os.environ.get("OLLAMA_URL", DEFAULT_OLLAMA_URL)):
        return "ollama-cloud"
    return None


def _read_usage_rows(since: str = "", until: str = "", limit: int = 2000) -> list[dict]:
    """Lignes du journal d usage dans la fenetre [since, until] (inclus)."""
    try:
        lines = _usage_path().read_text(encoding="utf-8").splitlines()[-limit:]
    except Exception:
        lines = []
    rows: list[dict] = []
    for line in lines:
        try:
            entry = json.loads(line)
        except Exception:
            continue
        if not isinstance(entry, dict):
            continue
        day = str(entry.get("day") or "")
        if since and day < since:
            continue
        if until and day > until:
            continue
        rows.append(entry)
    return rows


def _entry_tokens(entry: dict) -> tuple[int, int, int, int]:
    """(total, in, out, cached) ; split estime par chars pour lignes legacy."""
    total = _int_or_none(entry.get("tokens"))
    in_tok = _int_or_none(entry.get("tokens_in"))
    out_tok = _int_or_none(entry.get("tokens_out"))
    cached = max(0, int(_int_or_none(entry.get("tokens_cached")) or 0))
    if in_tok is None and out_tok is None:
        total = int(total or 0)
        pchars = _int_or_none(entry.get("prompt_chars")) or 0
        rchars = _int_or_none(entry.get("resp_chars")) or 0
        if total > 0 and (pchars + rchars) > 0:
            in_tok = round(total * pchars / (pchars + rchars))
            out_tok = total - in_tok
        else:
            in_tok, out_tok = total, 0
    else:
        in_tok = int(in_tok or 0)
        out_tok = int(out_tok or 0)
        if total is None or total <= 0:
            total = in_tok + out_tok
    cached = min(cached, max(0, in_tok))
    return int(total or 0), int(in_tok or 0), int(out_tok or 0), cached


def _new_stat_slot() -> dict:
    return {"calls": 0, "failures": 0, "fallbacks": 0, "cost": 0.0,
            "unknown": 0, "tokens": 0, "tokens_in": 0, "tokens_out": 0,
            "tokens_cached": 0, "lat": []}


def _accumulate_stat(slot: dict, entry: dict) -> None:
    slot["calls"] += 1
    total, in_tok, out_tok, cached = _entry_tokens(entry)
    slot["tokens"] += total
    slot["tokens_in"] += in_tok
    slot["tokens_out"] += out_tok
    slot["tokens_cached"] += cached
    legs = entry.get("legs") or []
    if entry.get("fallback") or len(legs) > 1:
        slot["fallbacks"] += 1
    raw = entry.get("est_cost_usd")
    if raw is None:
        slot["unknown"] += 1
    else:
        try:
            slot["cost"] += float(raw or 0.0)
        except (TypeError, ValueError):
            slot["unknown"] += 1
    try:
        slot["lat"].append(float(entry.get("latency_s") or 0.0))
    except (TypeError, ValueError):
        pass


def _finalize_stat_slots(slots: dict[str, dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for key, slot in slots.items():
        lats = sorted(slot.pop("lat"))
        item = dict(slot)
        item["cost"] = round(float(slot["cost"]), 6)
        item["p50"] = lats[len(lats) // 2] if lats else None
        item["p95"] = lats[min(len(lats) - 1, int(len(lats) * 0.95))] if lats else None
        out[key] = item
    return out


def stats_command(since: str = "", as_json: bool = False, until: str = "") -> int:
    """Stats du journal d usage : appels/couts/tokens/latence par moteur,
    provider et modele (+ cache et echecs a part).

    Meme regle d honestete que le TUI : seuls les vrais appels comptent,
    couts inconnus comptes a part, jamais $0 menteur.
    """
    rows = _read_usage_rows(since=since, until=until)
    real: list[dict] = []
    failures = 0
    cache = 0
    estimated_split = 0
    by_leg: dict[str, dict[str, int]] = {}
    for entry in rows:
        for pair in entry.get("legs") or []:
            try:
                leg, status = str(pair[0]), str(pair[1])
            except Exception:
                continue
            bucket = by_leg.setdefault(leg, {})
            bucket[status] = bucket.get(status, 0) + 1
        eng = str(entry.get("engine") or "?")
        if eng == "cache":
            cache += 1
            continue
        if eng in ("", "deterministe"):
            failures += 1
            continue
        if entry.get("ok") is False:
            failures += 1
            continue
        real.append(entry)
        if entry.get("tokens_in") is None:
            estimated_split += 1

    by_engine: dict[str, dict] = {}
    by_model: dict[str, dict] = {}
    by_provider: dict[str, dict] = {}
    for entry in real:
        eng = str(entry.get("engine") or "?")
        model = str(entry.get("model") or "?")
        provider = str(entry.get("provider") or _provider_of(eng, model) or "unknown")
        for bucket, key in ((by_engine, eng), (by_model, model), (by_provider, provider)):
            slot = bucket.get(key)
            if slot is None:
                slot = bucket[key] = _new_stat_slot()
            _accumulate_stat(slot, entry)
    final_engine = _finalize_stat_slots(by_engine)
    final_model = _finalize_stat_slots(by_model)
    final_provider = _finalize_stat_slots(by_provider)
    totals = _new_stat_slot()
    for entry in real:
        _accumulate_stat(totals, entry)
    total_slot = _finalize_stat_slots({"@": totals})["@"]
    fallback_calls = int(total_slot.get("fallbacks", 0))
    payload = {
        "entries": len(rows),
        "real_calls": len(real),
        "failed_calls": failures,
        "cache_hits": cache,
        "success_rate": round(len(real) / (len(real) + failures), 3)
        if (len(real) + failures) else None,
        "fallback_calls": fallback_calls,
        "split_estimated_calls": estimated_split,
        "tokens": {
            "input": total_slot["tokens_in"],
            "cached_input": total_slot["tokens_cached"],
            "output": total_slot["tokens_out"],
            "total": total_slot["tokens"],
        },
        "by_engine": final_engine,
        "by_model": final_model,
        "by_provider": final_provider,
        "by_leg": by_leg,
        "pricing": pricing_version(),
    }
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    print(f"Journal : {len(rows)} entrees ({len(real)} appels reels, "
          f"{failures} echecs, {cache} hits cache)")
    for eng in sorted(final_engine, key=lambda k: -final_engine[k]["calls"]):
        s = final_engine[eng]
        unk = f" +{s['unknown']} cout inconnu" if s["unknown"] else ""
        print(f"  {eng:<16} {s['calls']:>4} appels  ~${s['cost']:.4f}{unk}  "
              f"in={s['tokens_in']} out={s['tokens_out']} cached={s['tokens_cached']}  "
              f"p50 {s['p50']}s p95 {s['p95']}s")
    if len(final_model) > 1 or (final_model and next(iter(final_model)) != "?"):
        print("Par modele :")
        for key in sorted(final_model, key=lambda k: -final_model[k]["calls"]):
            s = final_model[key]
            unk = f" +{s['unknown']} inconnu" if s["unknown"] else ""
            print(f"  {key:<40} {s['calls']:>4} appels  ~${s['cost']:.4f}{unk}  "
                  f"in={s['tokens_in']} out={s['tokens_out']} cached={s['tokens_cached']}")
    print(f"Tarifs : {payload['pricing']}")
    return 0


def _period_days(rows: list[dict], since: str = "", until: str = "") -> int:
    from datetime import date

    dates = []
    for entry in rows:
        raw = str(entry.get("day") or "")[:10]
        try:
            dates.append(date.fromisoformat(raw))
        except Exception:
            continue
    today = date.today()
    try:
        start = date.fromisoformat(since[:10]) if since else (min(dates) if dates else today)
    except Exception:
        start = min(dates) if dates else today
    if until:
        try:
            end = date.fromisoformat(until[:10])
        except Exception:
            end = max(dates) if dates else today
    else:
        end = today if since else (max(dates) if dates else start)
    return max(1, (end - start).days + 1)


def compare_command(models: str, since: str = "", as_json: bool = False,
                    until: str = "") -> int:
    """What-if : applique le volume reel observe aux prix de modeles candidats."""
    specs = [m.strip() for m in (models or "").split(",") if m.strip()]
    rows = _read_usage_rows(since=since, until=until)
    real = [e for e in rows
            if str(e.get("engine") or "?") not in ("", "cache", "deterministe")
            and e.get("ok") is not False]
    obs_in = obs_out = obs_cached = 0
    obs_cost = 0.0
    obs_unknown = 0
    for entry in real:
        total, in_tok, out_tok, cached = _entry_tokens(entry)
        obs_in += in_tok
        obs_out += out_tok
        obs_cached += cached
        raw = entry.get("est_cost_usd")
        if raw is None:
            obs_unknown += 1
        else:
            try:
                obs_cost += float(raw or 0.0)
            except (TypeError, ValueError):
                obs_unknown += 1
    period_days = _period_days(real, since=since, until=until)
    candidates: list[dict] = []
    for spec in specs:
        provider = spec.split("/")[0] if "/" in spec else spec
        rates = _model_rates(spec, provider)
        if rates is not None:
            key = str(rates.get("key") or spec)
            prov, _, slug = key.partition("/")
            cached = min(obs_cached, max(0, obs_in))
            raw_cost = ((max(0, obs_in - cached) * rates["input"]
                         + cached * rates["cached_input"]
                         + max(0, obs_out) * rates["output"]) / 1_000_000)
            cost = round(raw_cost, 6)
            candidates.append({
                "spec": spec, "priced": True,
                "provider": prov, "model": slug,
                "label": rates.get("label") or key,
                "pricing_mode": "per_token",
                "cost_usd": cost,
                "monthly_usd": round(cost * 30 / period_days, 6),
                "price": {
                    "input": rates["input"],
                    "cached_input": rates["cached_input"],
                    "output": rates["output"],
                },
            })
            continue
        legacy_rate = _model_rate(spec if "/" in spec else "", provider) if provider else None
        if legacy_rate is not None:
            cost = round((obs_in + obs_out) * legacy_rate / 1_000_000, 6)
            candidates.append({
                "spec": spec, "priced": True,
                "provider": provider,
                "model": spec.partition("/")[2] if "/" in spec else spec,
                "label": spec, "pricing_mode": "blended",
                "cost_usd": cost,
                "monthly_usd": round(cost * 30 / period_days, 6),
                "price": None, "blended_per_mtok": legacy_rate,
            })
        else:
            candidates.append({
                "spec": spec, "priced": False, "cost_usd": None,
                "monthly_usd": None, "price": None,
            })
    payload = {
        "pricing": pricing_version(),
        "since": since,
        "until": until,
        "period_days": period_days,
        "observed": {
            "calls": len(real),
            "tokens_in": obs_in,
            "tokens_cached": obs_cached,
            "tokens_out": obs_out,
            "cost_usd": round(obs_cost, 6),
            "unknown_cost_calls": obs_unknown,
        },
        "candidates": candidates,
    }
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    print(f"What-if {since or '?'} -> {until or '?'} ({period_days} j) "
          f"— {len(real)} appels, in={obs_in} cached={obs_cached} out={obs_out}")
    for cand in candidates:
        if not cand.get("priced"):
            print(f"  {cand['spec']:<36} prix inconnu (non chiffre)")
            continue
        mode = cand.get("pricing_mode")
        extra = ""
        price = cand.get("price")
        if price:
            extra = (f" (${price['input']}/${price['cached_input']}/"
                     f"${price['output']} par MTok)")
        elif mode == "blended":
            extra = f" (~${cand.get('blended_per_mtok')}/MTok blend)"
        print(f"  {cand['spec']:<36} ~${cand['cost_usd']:.6f} /periode  "
              f"~${cand['monthly_usd']:.4f} /30j{extra}")
    print(f"Tarifs : {payload['pricing']}")
    return 0


if __name__ == "__main__":
    if "--drain" in sys.argv:
        drained = drain_queue()
        for item in drained:
            print(f"[drained] {item['prompt'][:80]} -> {item['text'][:200]}")
        print(f"file traitee : {len(drained)} reponse(s)")
    elif "--stats" in sys.argv:
        try:
            since = sys.argv[sys.argv.index("--stats") + 1]
            if since.startswith("-"):
                since = ""
        except (ValueError, IndexError):
            since = ""
        raise SystemExit(stats_command(
            since=since, as_json="--json" in sys.argv))
    elif "--compare" in sys.argv:
        try:
            models = sys.argv[sys.argv.index("--compare") + 1]
            if models.startswith("-"):
                models = ""
        except (ValueError, IndexError):
            models = ""
        since = ""
        until = ""
        if "--since" in sys.argv:
            try:
                since = sys.argv[sys.argv.index("--since") + 1]
            except (ValueError, IndexError):
                since = ""
        if "--until" in sys.argv:
            try:
                until = sys.argv[sys.argv.index("--until") + 1]
            except (ValueError, IndexError):
                until = ""
        raise SystemExit(compare_command(
            models, since=since, as_json="--json" in sys.argv, until=until))
    else:
        engine = available()
        print(f"moteur disponible: {engine or 'aucun (mode déterministe)'}")
