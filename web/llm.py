"""LLM client used to run the agents automatically.

Supports Anthropic's Messages API and any OpenAI-compatible Chat Completions
endpoint. The free providers from open-free-llm-api/awesome-freellm-apis are
built in (see web/free_providers.json) and only need their API key.

Environment variables
---------------------
ARQ_PROVIDER    one or more providers, comma-separated, tried in order:
                  anthropic | openai | <free provider slug>   (e.g. groq,openrouter)
                If unset, every provider that has its key configured is used,
                in catalog order (anthropic/openai only if ARQ_MODEL is set).

Keys can live in a `.env` file at the repository root (see .env.example); it is
loaded at startup and never overrides variables already set in the environment.
<KEY_ENV>       API key of each free provider (e.g. GROQ_API_KEY, OPENROUTER_API_KEY).
ARQ_API_KEY     key for anthropic/openai (falls back to ANTHROPIC_API_KEY/OPENAI_API_KEY)
ARQ_MODEL       model override. Required for anthropic/openai; optional for a single
                free provider (default: the catalog's model for that provider).
ARQ_BASE_URL    base URL override for anthropic/openai (e.g. a gateway).
ARQ_MAX_TOKENS  default 16000.

If a provider fails (rate limit, network, bad key...) the next one in the list is
tried. Keys are never exposed through the web API.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

CATALOG_FILE = Path(__file__).resolve().parent / "free_providers.json"
BUILTIN = {
    "anthropic": {"kind": "anthropic", "base_url": "https://api.anthropic.com", "key_env": "ANTHROPIC_API_KEY"},
    "openai": {"kind": "openai", "base_url": "https://api.openai.com/v1", "key_env": "OPENAI_API_KEY"},
}


class LLMError(RuntimeError):
    pass


# Rate limits (HTTP 429): wait and retry the same provider when the server says
# the window resets soon; longer waits (e.g. daily quota) fail over to the next one.
MAX_RETRIES = 4
MAX_WAIT_SECONDS = 120
# Transient server errors (overloaded / gateway): a short backoff, then failover.
TRANSIENT_WAITS = (5, 15)
TRANSIENT_MARKERS = ("HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504")
_sleep = time.sleep


def is_transient(message):
    return any(m in (message or "") for m in TRANSIENT_MARKERS)

_RETRY_RE = re.compile(r"try again in (?:(\d+(?:\.\d+)?)m(?!s))?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?", re.I)


def retry_after_seconds(message):
    """Parse 'Please try again in 11.055s' / '2m30s' / '250ms'. None if absent."""
    m = _RETRY_RE.search(message or "")
    if not m or not any(m.groups()):
        return None
    minutes, seconds, millis = (float(x) if x else 0.0 for x in m.groups())
    return minutes * 60 + seconds + millis / 1000


def load_dotenv(path):
    """Load KEY=VALUE lines into os.environ without overriding existing variables."""
    path = Path(path)
    if not path.exists():
        return []
    loaded = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and value and key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded


def _catalog():
    if not CATALOG_FILE.exists():
        return {}
    return {p["slug"]: p for p in json.loads(CATALOG_FILE.read_text(encoding="utf-8"))}


def available_providers():
    """Providers the UI can offer (no secrets)."""
    items = [{"slug": k, "name": k, "key_env": v["key_env"], "default_model": ""} for k, v in BUILTIN.items()]
    items += [{"slug": s, "name": p["name"], "key_env": p["key_env"],
               "default_model": p.get("default_model", ""), "api_key_url": p.get("api_key_url", "")}
              for s, p in _catalog().items()]
    return items


def model_env_name(slug):
    """Per-provider model override, e.g. ARQ_MODEL_GROQ or ARQ_MODEL_Z_AI_ZHIPU_AI."""
    return "ARQ_MODEL_" + re.sub(r"\W", "_", slug).upper()


def provider_catalog():
    """Every provider the UI can configure, with the info needed to show it."""
    items = []
    for slug, spec in BUILTIN.items():
        items.append({"slug": slug, "name": slug.capitalize(), "key_env": spec["key_env"],
                      "default_model": "", "api_key_url": "", "free_models": None,
                      "base_url": spec["base_url"], "builtin": True})
    for slug, prov in _catalog().items():
        items.append({"slug": slug, "name": prov["name"], "key_env": prov["key_env"],
                      "default_model": prov.get("default_model", ""),
                      "api_key_url": prov.get("api_key_url", ""),
                      "free_models": prov.get("free_models"), "base_url": prov["base_url"],
                      "builtin": False})
    return items


def resolve_provider(slug, env, single=True):
    """Public wrapper: the config for one provider, or raises LLMError."""
    return _resolve(slug, env, single=single)


def _resolve(name, env, single=False):
    max_tokens = int(env.get("ARQ_MAX_TOKENS") or 16000)
    if name in BUILTIN:
        spec = BUILTIN[name]
        key = env.get("ARQ_API_KEY") or env.get(spec["key_env"])
        model = env.get(model_env_name(name)) or (env.get("ARQ_MODEL") if single else None)
        if not key:
            raise LLMError(f"{name}: defina ARQ_API_KEY ou {spec['key_env']}")
        if not model:
            raise LLMError(f"{name}: defina ARQ_MODEL")
        base = env.get("ARQ_BASE_URL") or spec["base_url"]
        return {"name": name, "kind": spec["kind"], "key": key, "model": model,
                "base_url": base.rstrip("/"), "max_tokens": max_tokens}
    prov = _catalog().get(name)
    if prov is None:
        raise LLMError(f"provedor desconhecido: {name}")
    key = env.get(prov["key_env"])
    if not key:
        raise LLMError(f"{name}: defina {prov['key_env']}")
    model = env.get(model_env_name(name)) or (env.get("ARQ_MODEL") if single else None)
    model = model or prov.get("default_model")
    if not model:
        raise LLMError(f"{name}: defina ARQ_MODEL (o catálogo não traz um modelo padrão)")
    return {"name": name, "kind": "openai", "key": key, "model": model,
            "base_url": prov["base_url"], "max_tokens": max_tokens}


def load_config(env=None):
    """Return a list of usable provider configs in order, or None if none is usable.

    Providers that are missing a key are skipped; the reasons are kept in
    ``load_config.last_errors`` so the UI can show them.
    """
    env = os.environ if env is None else env
    raw = (env.get("ARQ_PROVIDER") or "").strip()
    if raw:
        names = [n.strip().lower() for n in raw.split(",") if n.strip()]
    else:
        names = auto_providers(env)
    if not names:
        load_config.last_errors = ["nenhuma chave de provedor encontrada (crie um arquivo .env, veja .env.example)"]
        return None
    env = dict(env)
    env["ARQ_PROVIDER"] = ",".join(names)
    configs, errors = [], []
    single = len(names) == 1
    for name in names:
        try:
            configs.append(_resolve(name, env, single=single))
        except LLMError as exc:
            errors.append(str(exc))
    load_config.last_errors = errors
    return configs or None


load_config.last_errors = []


def auto_providers(env):
    """Providers whose key is present, in preference order (anthropic/openai need ARQ_MODEL)."""
    names = []
    for name in ("anthropic", "openai"):
        spec = BUILTIN[name]
        if (env.get("ARQ_API_KEY") or env.get(spec["key_env"])) and env.get("ARQ_MODEL"):
            names.append(name)
    for slug, prov in _catalog().items():
        if env.get(prov["key_env"]):
            names.append(slug)
    return names


def public_config(configs):
    """Config safe to show in the UI (never includes keys)."""
    if not configs:
        return {"configured": False, "skipped": load_config.last_errors}
    return {
        "configured": True,
        "providers": [{"name": c["name"], "model": c["model"]} for c in configs],
        "skipped": load_config.last_errors,
    }


USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 arquiteto-de-ofertas"


def _call(cfg, system, user, timeout):
    if cfg["kind"] == "anthropic":
        url = f"{cfg['base_url']}/v1/messages"
        headers = {"content-type": "application/json", "x-api-key": cfg["key"],
                   "anthropic-version": "2023-06-01"}
        payload = {"model": cfg["model"], "max_tokens": cfg["max_tokens"], "system": system,
                   "messages": [{"role": "user", "content": user}]}
    else:
        base = cfg["base_url"]
        # Bases ending in a version segment (/v1, /v4, /v1beta/openai...) take /chat/completions.
        url = f"{base}/chat/completions" if re.search(r"/v\d+[a-z]*(/openai)?$", base) else f"{base}/v1/chat/completions"
        headers = {"content-type": "application/json", "authorization": f"Bearer {cfg['key']}"}
        payload = {"model": cfg["model"], "max_tokens": cfg["max_tokens"],
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    headers = {**headers, "user-agent": USER_AGENT, "accept": "application/json"}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise LLMError(f"HTTP {exc.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LLMError(f"falha de rede: {exc}") from None
    except json.JSONDecodeError:
        raise LLMError("resposta inválida (não é JSON)") from None

    if cfg["kind"] == "anthropic":
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        truncated = data.get("stop_reason") == "max_tokens"
    else:
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        truncated = choice.get("finish_reason") == "length"
    if truncated:
        text += "\n\n<!-- saída truncada pelo limite de tokens (ARQ_MAX_TOKENS) -->"
    if not text.strip():
        raise LLMError("resposta vazia")
    return text


def complete(configs, system, user, timeout=600):
    """Try each provider in order; return the first successful text.

    On HTTP 429 with a short retry hint, wait and retry the same provider
    (up to MAX_RETRIES times). Other errors, or long waits, move to the next one.
    """
    if isinstance(configs, dict):  # single config (backwards compatible)
        configs = [configs]
    failures = []
    for cfg in configs:
        attempt = 0
        transient = 0
        while True:
            try:
                return _call(cfg, system, user, timeout)
            except LLMError as exc:
                msg = str(exc)
                wait = retry_after_seconds(msg) if "HTTP 429" in msg else None
                if wait is not None and attempt < MAX_RETRIES and wait <= MAX_WAIT_SECONDS:
                    attempt += 1
                    _sleep(wait + 1)
                    continue
                if is_transient(msg) and transient < len(TRANSIENT_WAITS):
                    _sleep(TRANSIENT_WAITS[transient])
                    transient += 1
                    continue
                failures.append(f"{cfg['name']}: {exc}")
                break
    raise LLMError("todos os provedores falharam — " + " | ".join(failures))
