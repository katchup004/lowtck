#!/usr/bin/env python3
"""Generate web/free_providers.json from a clone of open-free-llm-api/awesome-freellm-apis.

    git clone --depth 1 https://github.com/open-free-llm-api/awesome-freellm-apis.git /tmp/fllm
    python3 web/build_providers.py /tmp/fllm

Only providers that expose an OpenAI Chat Completions endpoint with a fixed
base URL are kept, because that is the protocol web/llm.py speaks.
"""
import json
import re
import sys
from pathlib import Path

# Overrides where the catalog's base URL is not the OpenAI-compatible root.
BASE_OVERRIDES = {"google-gemini": "https://generativelanguage.googleapis.com/v1beta/openai"}
# First catalog model is not a chat model for these; pick a chat model or leave
# empty so the user must set ARQ_MODEL.
MODEL_OVERRIDES = {"agnes-ai": "agnes-3.0-flash", "siliconflow": ""}
# Env var holding the key (one per provider, so several keys can coexist).
KEY_ENV = {
    "nvidia-nim": "NVIDIA_API_KEY", "modelscope": "MODELSCOPE_API_KEY",
    "openrouter": "OPENROUTER_API_KEY", "opencode": "OPENCODE_API_KEY",
    "kilo-code": "KILO_API_KEY", "google-gemini": "GEMINI_API_KEY",
    "llm7-io": "LLM7_API_KEY", "mistral-ai": "MISTRAL_API_KEY", "groq": "GROQ_API_KEY",
    "ovhcloud-ai-endpoints": "OVHCLOUD_API_KEY", "agnes-ai": "AGNES_API_KEY",
    "gonka-broker": "GONKA_API_KEY", "z-ai-zhipu-ai": "ZHIPU_API_KEY",
    "chutes-ai": "CHUTES_API_KEY", "glhf-chat": "GLHF_API_KEY", "grok-(xai)": "XAI_API_KEY",
    "siliconflow": "SILICONFLOW_API_KEY", "ollama-cloud": "OLLAMA_API_KEY",
}


def best_models(readme_text):
    """Map provider name -> first model id from the 'Best Free Models' table."""
    block = readme_text.split("<!-- BEGIN_BEST_MODELS -->", 1)[1].split("<!-- END_BEST_MODELS -->", 1)[0]
    result, current = {}, None
    for line in block.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0].startswith("---") or cells[0] == "Provider":
            continue
        if cells[0]:
            current = cells[0]
        m = re.search(r"`([^`]+)`", cells[2] if len(cells) > 2 else "")
        if current and m and current not in result:
            result[current] = m.group(1)
    return result


def main(repo_dir):
    repo = Path(repo_dir)
    status = json.loads((repo / "status.json").read_text(encoding="utf-8"))
    defaults = best_models((repo / "README.md").read_text(encoding="utf-8"))
    out = []
    for p in status["providers"]:
        slug = p["slug"]
        protocols = " ".join(p.get("verified_protocols", []))
        if "OpenAI" not in protocols or slug not in KEY_ENV:
            continue
        base = BASE_OVERRIDES.get(slug, p.get("base_url") or "")
        if not base or "{" in base:
            continue
        out.append({
            "slug": slug,
            "name": p["provider"],
            "base_url": base.rstrip("/"),
            "key_env": KEY_ENV[slug],
            "default_model": MODEL_OVERRIDES.get(slug, defaults.get(p["provider"], "")),
            "free_models": p.get("free_models_count"),
            "api_key_url": p.get("api_key_url", ""),
            "source": "open-free-llm-api/awesome-freellm-apis status.json (catalog 2026-12-09)",
        })
    target = Path(__file__).resolve().parent / "free_providers.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(out)} provedores gravados em {target}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/fllm")
