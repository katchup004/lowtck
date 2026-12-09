"""Minimal LLM client used to run the agents automatically.

Configured with environment variables (no SDK needed):

    ARQ_PROVIDER   anthropic (default) | openai
    ARQ_API_KEY    API key (falls back to ANTHROPIC_API_KEY / OPENAI_API_KEY)
    ARQ_MODEL      model name for the chosen provider (required)
    ARQ_BASE_URL   optional override, e.g. an OpenAI-compatible gateway
    ARQ_MAX_TOKENS optional, default 16000

If no key or model is set, ``load_config`` returns None and the web manager
leaves agents in manual mode.
"""
import json
import os
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    pass


def load_config(env=None):
    env = os.environ if env is None else env
    provider = (env.get("ARQ_PROVIDER") or "anthropic").strip().lower()
    if provider not in ("anthropic", "openai"):
        raise LLMError(f"ARQ_PROVIDER inválido: {provider}")
    key = env.get("ARQ_API_KEY") or (
        env.get("ANTHROPIC_API_KEY") if provider == "anthropic" else env.get("OPENAI_API_KEY")
    )
    model = env.get("ARQ_MODEL")
    if not key or not model:
        return None
    base = env.get("ARQ_BASE_URL") or (
        "https://api.anthropic.com" if provider == "anthropic" else "https://api.openai.com"
    )
    return {
        "provider": provider,
        "key": key,
        "model": model,
        "base_url": base.rstrip("/"),
        "max_tokens": int(env.get("ARQ_MAX_TOKENS") or 16000),
    }


def public_config(cfg):
    """Config safe to show in the UI (never includes the key)."""
    if not cfg:
        return {"configured": False}
    return {"configured": True, "provider": cfg["provider"], "model": cfg["model"]}


def complete(cfg, system, user, timeout=600):
    """Send one request and return the assistant text."""
    if cfg["provider"] == "anthropic":
        url = f"{cfg['base_url']}/v1/messages"
        headers = {
            "content-type": "application/json",
            "x-api-key": cfg["key"],
            "anthropic-version": "2023-06-01",
        }
        payload = {
            "model": cfg["model"],
            "max_tokens": cfg["max_tokens"],
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
    else:
        url = f"{cfg['base_url']}/v1/chat/completions"
        headers = {"content-type": "application/json", "authorization": f"Bearer {cfg['key']}"}
        payload = {
            "model": cfg["model"],
            "max_tokens": cfg["max_tokens"],
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise LLMError(f"HTTP {exc.code} do provedor: {detail}") from None
    except (urllib.error.URLError, TimeoutError) as exc:
        raise LLMError(f"falha de rede ao chamar o provedor: {exc}") from None

    if cfg["provider"] == "anthropic":
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if data.get("stop_reason") == "max_tokens":
            text += "\n\n<!-- saída truncada pelo limite de tokens (ARQ_MAX_TOKENS) -->"
    else:
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        if choice.get("finish_reason") == "length":
            text += "\n\n<!-- saída truncada pelo limite de tokens (ARQ_MAX_TOKENS) -->"
    if not text.strip():
        raise LLMError("o provedor devolveu uma resposta vazia")
    return text
