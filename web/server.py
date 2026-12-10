#!/usr/bin/env python3
"""Web manager for the Arquiteto de Ofertas agents.

Standard library only (no install step). Run:

    python3 web/server.py --port 8000

Features
--------
* Lists every section of ``arquiteto-de-ofertas.md`` (the six agents plus the
  core/system sections) and lets you edit their prompt text. Each save keeps a
  timestamped backup under ``data/backups``.
* Creates "projects" (one product idea) and walks them through the six agents
  in order: compose the prompt for an agent, paste the agent's output back, and
  mark it as done/approved. Outputs are stored under ``data/projects``.
"""
import argparse
import copy
import json
import os
import re
import secrets
import shutil
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import llm
from store import JsonFile

REPO = Path(__file__).resolve().parent.parent
SKILL_FILE = Path(os.environ.get("SKILL_FILE", REPO / "arquiteto-de-ofertas.md"))
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO / "data"))
STATIC_DIR = Path(__file__).resolve().parent / "static"

PROJECT_FIELDS = [
    "name", "niche", "problem", "audience", "product",
    "price", "language", "platform", "assets", "competitors",
]
STATUSES = ("pending", "running", "done", "approved", "error")
LLM_CONFIG = None  # set by main() from environment (see web/llm.py)
_active_runs = set()
_active_lock = threading.Lock()

_lock = threading.Lock()
_HEADER_RE = re.compile(r"^# (?!#)\S.*$")
_AGENT_RE = re.compile(r"^AGENT (\d+):\s*(.+?)\s*$")
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


# ---------------------------------------------------------------------------
# Skill file parsing
# ---------------------------------------------------------------------------

def parse_skill(text):
    """Split the skill into (preamble_lines, [section]).

    A section starts at a level-1 heading that is outside a fenced code block.
    Keeping the raw header line and body lines lets ``render_skill`` reproduce
    the original file byte-for-byte when nothing was edited.
    """
    preamble, sections, current, in_fence = [], [], None, False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and _HEADER_RE.match(line):
            current = {"header": line, "lines": []}
            sections.append(current)
        elif current is None:
            preamble.append(line)
        else:
            current["lines"].append(line)
    return preamble, sections


def render_skill(preamble, sections):
    out = list(preamble)
    for sec in sections:
        out.append(sec["header"])
        out.extend(sec["lines"])
    return "\n".join(out)


def describe_section(sec):
    title = sec["header"][2:].strip()
    m = _AGENT_RE.match(title)
    if m:
        number = int(m.group(1))
        return {
            "id": f"agent-{number}",
            "number": number,
            "kind": "agent",
            "title": title,
            "name": m.group(2),
        }
    return {
        "id": slugify(title),
        "number": None,
        "kind": "section",
        "title": title,
        "name": title,
    }


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "item"


def read_skill():
    return SKILL_FILE.read_text(encoding="utf-8")


def list_sections():
    _, sections = parse_skill(read_skill())
    result = []
    for sec in sections:
        info = describe_section(sec)
        body = "\n".join(sec["lines"])
        info["chars"] = len(body)
        result.append(info)
    return result


def get_section(section_id):
    _, sections = parse_skill(read_skill())
    for sec in sections:
        info = describe_section(sec)
        if info["id"] == section_id:
            info["body"] = "\n".join(sec["lines"])
            return info
    return None


def update_section(section_id, body):
    with _lock:
        text = read_skill()
        preamble, sections = parse_skill(text)
        for sec in sections:
            if describe_section(sec)["id"] == section_id:
                backup_skill(text)
                sec["lines"] = body.replace("\r\n", "\n").split("\n")
                SKILL_FILE.write_text(render_skill(preamble, sections), encoding="utf-8")
                info = describe_section(sec)
                info["body"] = "\n".join(sec["lines"])
                return info
    return None


def backup_skill(text):
    backups = DATA_DIR / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (backups / f"{SKILL_FILE.stem}-{stamp}-{secrets.token_hex(2)}.md").write_text(
        text, encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# Storage: projects and settings live in JSON files under data/
# ---------------------------------------------------------------------------

PROJECTS_DB = JsonFile(DATA_DIR / "projects.json", {"version": 1, "projects": {}})
SETTINGS = JsonFile(DATA_DIR / "settings.json", {"keys": {}, "models": {}}, private=True)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}


def _check_id(project_id):
    if not _ID_RE.match(project_id or ""):
        raise ValueError("invalid project id")
    return project_id


def migrate_legacy_projects():
    """Import projects saved by the first version (data/projects/<id>/project.json)."""
    legacy = DATA_DIR / "projects"
    if not legacy.is_dir():
        return 0
    imported = 0

    def mutate(db):
        nonlocal imported
        for folder in sorted(legacy.iterdir()):
            meta = folder / "project.json"
            if not (_ID_RE.match(folder.name) and meta.exists()):
                continue
            project = json.loads(meta.read_text(encoding="utf-8"))
            for n, state in project.get("agents", {}).items():
                out = folder / f"agent-{n}.md"
                state["output"] = out.read_text(encoding="utf-8") if out.exists() else ""
                state.setdefault("error", None)
            db["projects"].setdefault(project["id"], project)
            imported += 1

    PROJECTS_DB.update(mutate)
    if imported:
        legacy.rename(DATA_DIR / "projects_migrated")
    return imported


def _agent_numbers():
    return [s["number"] for s in list_sections() if s["kind"] == "agent"]


def create_project(data):
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("name is required")
    inputs = {f: str(data.get(f, "")).strip() for f in PROJECT_FIELDS}
    inputs["name"] = name
    project = {
        "id": f"{slugify(name)[:40]}-{secrets.token_hex(3)}",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "inputs": inputs,
        "agents": {str(n): {"status": "pending", "output": "", "error": None, "updated": None}
                   for n in _agent_numbers()},
    }
    PROJECTS_DB.update(lambda db: db["projects"].__setitem__(project["id"], project))
    return project


def project_summary(project):
    agents = project["agents"]
    return {
        "id": project["id"],
        "name": project["inputs"]["name"],
        "niche": project["inputs"].get("niche", ""),
        "created": project["created"],
        "approved": sum(1 for a in agents.values() if a["status"] == "approved"),
        "done": sum(1 for a in agents.values() if a["status"] in ("done", "approved")),
        "total": len(agents),
        "statuses": [agents[k]["status"] for k in sorted(agents, key=int)],
    }


def list_projects():
    projects = PROJECTS_DB.read()["projects"].values()
    return [project_summary(p) for p in sorted(projects, key=lambda p: p["created"], reverse=True)]


def get_project(project_id):
    _check_id(project_id)
    project = PROJECTS_DB.read()["projects"].get(project_id)
    return copy.deepcopy(project) if project else None


def update_project(project_id, data):
    _check_id(project_id)

    def mutate(db):
        project = db["projects"].get(project_id)
        if project is None:
            return None
        for field in PROJECT_FIELDS:
            if field in data:
                project["inputs"][field] = str(data[field]).strip()
        if not project["inputs"].get("name"):
            raise ValueError("name is required")
        return True

    if PROJECTS_DB.update(mutate) is None:
        return None
    return get_project(project_id)


def delete_project(project_id):
    _check_id(project_id)

    def mutate(db):
        return db["projects"].pop(project_id, None) is not None

    return PROJECTS_DB.update(mutate)


def save_agent_output(project_id, number, content, status):
    _check_id(project_id)
    if status not in STATUSES:
        raise ValueError("invalid status")
    key = str(int(number))

    def mutate(db):
        project = db["projects"].get(project_id)
        if project is None:
            return False
        if key not in project["agents"]:
            raise ValueError("unknown agent")
        project["agents"][key].update(
            output=content, status=status, error=None,
            updated=time.strftime("%Y-%m-%dT%H:%M:%S"),
        )
        return True

    if not PROJECTS_DB.update(mutate):
        return None
    return get_project(project_id)


AUTO_INSTRUCTION = (
    "MODO AUTOMÁTICO: não há humano disponível para aprovar etapas. Execute o agente "
    "por completo e entregue o resultado final, sem perguntas e sem pedir aprovação. "
    "Você não tem acesso à web nesta execução: quando depender de dados de mercado "
    "que não consegue verificar, use estimativas claramente marcadas como \"[a validar]\"."
)


def build_parts(project, number, auto=False):
    """Return (system, user) messages for agent ``number`` of a project dict."""
    key = str(int(number))
    if key not in project["agents"]:
        raise ValueError("unknown agent")
    _, sections = parse_skill(read_skill())
    by_id = {describe_section(s)["id"]: s for s in sections}
    agent = by_id.get(f"agent-{key}")
    if agent is None:
        raise ValueError("agent section not found")
    core = by_id.get("core-principles")

    system = ["Você é o Arquiteto de Ofertas. Siga as instruções abaixo.", ""]
    if core:
        system += ["## Princípios centrais", "\n".join(core["lines"]).strip(), ""]
    system += [f"## Instruções do Agente {key}", "\n".join(agent["lines"]).strip()]

    user = []
    inputs = project["inputs"]
    labels = {
        "name": "Nome do projeto", "niche": "Nicho/Mercado", "problem": "Problema específico",
        "audience": "Público-alvo", "product": "Tipo de produto", "price": "Preço",
        "language": "Idioma", "platform": "Plataforma de venda",
        "assets": "Assets existentes", "competitors": "Concorrentes",
    }
    user.append("## Inputs do projeto")
    for field in PROJECT_FIELDS:
        if inputs.get(field):
            user.append(f"- **{labels[field]}:** {inputs[field]}")
    user.append("")
    for n in sorted(project["agents"], key=int):
        if int(n) >= int(key):
            break
        prev = project["agents"][n]
        if prev["status"] in ("done", "approved") and prev.get("output"):
            user += [f"## Saída aprovada do Agente {n}", prev["output"].strip(), ""]
    if auto:
        user += ["---", AUTO_INSTRUCTION]
    return "\n".join(system), "\n".join(user)


def build_prompt(project_id, number):
    """Single text prompt for manual copy/paste (used by the UI)."""
    project = get_project(project_id)
    if project is None:
        return None
    system, user = build_parts(project, number)
    return system + "\n\n" + user


def _set_agent_state(project_id, key, **fields):
    def mutate(db):
        project = db["projects"].get(project_id)
        if project is not None:
            project["agents"][key].update(fields)

    PROJECTS_DB.update(mutate)


def _run_pipeline(project_id, start):
    try:
        cfg = LLM_CONFIG
        for n in range(start, 7):
            key = str(n)
            project = get_project(project_id)  # includes saved outputs
            if project is None:
                return
            _set_agent_state(project_id, key, status="running", error=None)
            try:
                system, user = build_parts(project, n, auto=True)
                text = llm.complete(cfg, system, user)
            except (llm.LLMError, ValueError) as exc:
                _set_agent_state(project_id, key, status="error", error=str(exc))
                return
            _set_agent_state(
                project_id, key, status="done", error=None, output=text,
                updated=time.strftime("%Y-%m-%dT%H:%M:%S"),
            )
    finally:
        with _active_lock:
            _active_runs.discard(project_id)


def start_pipeline(project_id, start=1):
    """Run agents ``start``..6 in the background. Returns (started, reason)."""
    if LLM_CONFIG is None:
        return False, "provedor de IA não configurado — adicione uma chave na aba Chaves de API"
    if get_project(project_id) is None:
        raise KeyError("project not found")
    start = int(start)
    if not 1 <= start <= 6:
        raise ValueError("agent must be between 1 and 6")
    with _active_lock:
        if project_id in _active_runs:
            return False, "o projeto já está em execução"
        _active_runs.add(project_id)
    threading.Thread(target=_run_pipeline, args=(project_id, start), daemon=True).start()
    return True, "execução iniciada"


def reset_stale_runs():
    """After a restart nothing is really running: clear 'running' markers."""
    def mutate(db):
        for project in db["projects"].values():
            for state in project["agents"].values():
                if state["status"] == "running":
                    state["status"] = "pending"

    PROJECTS_DB.update(mutate)


# ---------------------------------------------------------------------------
# Provider settings (API keys entered in the interface)
# ---------------------------------------------------------------------------

def mask_key(value):
    if not value:
        return ""
    return "••••" + value[-4:] if len(value) > 8 else "••••"


def effective_env(settings=None):
    """os.environ overlaid with keys/models saved in the interface (interface wins)."""
    stored = SETTINGS.read() if settings is None else settings
    env = dict(os.environ)
    env.update({k: v for k, v in stored.get("keys", {}).items() if v})
    for slug, model in stored.get("models", {}).items():
        if model:
            env[llm.model_env_name(slug)] = model
    return env


def refresh_llm_config():
    """Rebuild the provider chain from the current keys (called after changes)."""
    global LLM_CONFIG
    LLM_CONFIG = llm.load_config(effective_env())
    return LLM_CONFIG


def _catalog_entry(slug):
    for item in llm.provider_catalog():
        if item["slug"] == slug:
            return item
    raise KeyError("provider not found")


def provider_status():
    stored = SETTINGS.read()
    env = effective_env(stored)
    items = []
    for item in llm.provider_catalog():
        slug, key_env = item["slug"], item["key_env"]
        from_ui = bool(stored.get("keys", {}).get(key_env))
        from_env = bool(os.environ.get(key_env))
        value = env.get(key_env, "")
        items.append({
            "slug": slug,
            "name": item["name"],
            "key_env": key_env,
            "builtin": item["builtin"],
            "api_key_url": item["api_key_url"],
            "free_models": item["free_models"],
            "base_url": item["base_url"],
            "default_model": item["default_model"],
            "model": stored.get("models", {}).get(slug, ""),
            "configured": bool(value),
            "masked_key": mask_key(value),
            "source": "interface" if from_ui else (".env/ambiente" if from_env else None),
        })
    return items


def save_provider_settings(slug, data):
    item = _catalog_entry(slug)

    def mutate(stored):
        keys = stored.setdefault("keys", {})
        models = stored.setdefault("models", {})
        if data.get("clear_key"):
            keys.pop(item["key_env"], None)
        elif data.get("api_key"):
            value = str(data["api_key"]).strip()
            if len(value) < 8 or any(c.isspace() for c in value):
                raise ValueError("chave inválida: cole a chave completa, sem espaços")
            keys[item["key_env"]] = value
        if "model" in data:
            model = str(data.get("model") or "").strip()
            if model:
                models[slug] = model
            else:
                models.pop(slug, None)

    SETTINGS.update(mutate)
    refresh_llm_config()
    return next(p for p in provider_status() if p["slug"] == slug)


def test_provider(slug):
    """Send a tiny request with the saved key to check that it works."""
    _catalog_entry(slug)
    try:
        cfg = llm.resolve_provider(slug, effective_env(), single=True)
    except llm.LLMError as exc:
        return {"ok": False, "error": str(exc)}
    try:
        reply = llm._call({**cfg, "max_tokens": 16}, "Responda apenas com a palavra OK.", "Diga OK.", 60)
    except llm.LLMError as exc:
        message = str(exc)
        if llm.is_transient(message):
            # The request reached the provider, so the key was accepted: it is busy, not invalid.
            return {"ok": False, "key_accepted": True, "model": cfg["model"],
                    "error": "Chave aceita, mas o provedor está sobrecarregado agora (erro temporário do servidor). "
                             "Aguarde alguns minutos e teste de novo. O sistema também tenta outros provedores automaticamente.",
                    "detail": message[:300]}
        return {"ok": False, "error": message, "model": cfg["model"]}
    return {"ok": True, "reply": reply.strip()[:120], "model": cfg["model"]}


# ---------------------------------------------------------------------------
# HTTP layer
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "ArquitetoWeb/1.0"

    def log_message(self, fmt, *args):  # quieter default logging
        if os.environ.get("WEB_DEBUG"):
            super().log_message(fmt, *args)

    # -- helpers -----------------------------------------------------------
    def _send(self, status, body, ctype="application/json; charset=utf-8"):
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False))

    def _error(self, status, message):
        self._json(status, {"error": message})

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 2_000_000:
            raise ValueError("payload too large")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def _require_local(self):
        """Key changes are only accepted when the page was opened on this machine.

        The preview URL is public; its Host header is not localhost, so it is refused.
        """
        host = (self.headers.get("Host") or "").strip()
        if host.startswith("["):
            name = host[: host.find("]") + 1]
        else:
            name = host.split(":")[0]
        if name.lower() not in LOCAL_HOSTS:
            raise PermissionError("Para alterar chaves, abra o gerenciador em http://localhost:<porta> neste computador.")

    def _static(self, rel):
        target = (STATIC_DIR / rel).resolve()
        if STATIC_DIR.resolve() not in target.parents or not target.is_file():
            return self._error(404, "not found")
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
        }.get(target.suffix, "application/octet-stream")
        self._send(200, target.read_bytes(), ctype)

    # -- routing -----------------------------------------------------------
    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        try:
            if path in ("/", "/index.html"):
                return self._static("index.html")
            if path.startswith("/static/"):
                return self._static(path[len("/static/"):])
            if path == "/api/settings/providers":
                return self._json(200, {"providers": provider_status()})
            if path == "/api/config":
                return self._json(200, llm.public_config(LLM_CONFIG))
            if path == "/api/health":
                return self._json(200, {"ok": True, "skill": str(SKILL_FILE.name)})
            if path == "/api/agents":
                return self._json(200, {"sections": list_sections()})
            m = re.fullmatch(r"/api/agents/([a-z0-9-]+)", path)
            if m:
                sec = get_section(m.group(1))
                return self._json(200, sec) if sec else self._error(404, "section not found")
            if path == "/api/projects":
                return self._json(200, {"projects": list_projects()})
            m = re.fullmatch(r"/api/projects/([a-z0-9-]+)", path)
            if m:
                project = get_project(m.group(1))
                return self._json(200, project) if project else self._error(404, "project not found")
            m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/prompt/(\d+)", path)
            if m:
                prompt = build_prompt(m.group(1), m.group(2))
                if prompt is None:
                    return self._error(404, "project not found")
                return self._json(200, {"prompt": prompt})
            return self._error(404, "not found")
        except PermissionError as exc:
            return self._error(403, str(exc))
        except KeyError:
            return self._error(404, "not found")
        except ValueError as exc:
            return self._error(400, str(exc))

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        try:
            m = re.fullmatch(r"/api/settings/providers/([a-z0-9_-]+)/test", path)
            if m:
                self._require_local()
                return self._json(200, test_provider(m.group(1)))
            if path == "/api/projects":
                project = create_project(self._body())
                started, reason = start_pipeline(project["id"], 1)
                project = get_project(project["id"])
                return self._json(201, {"project": project, "run": {"started": started, "reason": reason}})
            m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/run", path)
            if m:
                body = self._body()
                started, reason = start_pipeline(m.group(1), body.get("from", 1))
                return self._json(202 if started else 409, {"started": started, "reason": reason})
            return self._error(404, "not found")
        except PermissionError as exc:
            return self._error(403, str(exc))
        except KeyError:
            return self._error(404, "not found")
        except (ValueError, json.JSONDecodeError) as exc:
            return self._error(400, str(exc))

    def do_PUT(self):
        path = unquote(urlparse(self.path).path)
        try:
            m = re.fullmatch(r"/api/agents/([a-z0-9-]+)", path)
            if m:
                body = self._body()
                if not isinstance(body.get("body"), str):
                    return self._error(400, "body must be a string")
                sec = update_section(m.group(1), body["body"])
                return self._json(200, sec) if sec else self._error(404, "section not found")
            m = re.fullmatch(r"/api/settings/providers/([a-z0-9_-]+)", path)
            if m:
                self._require_local()
                return self._json(200, save_provider_settings(m.group(1), self._body()))
            m = re.fullmatch(r"/api/projects/([a-z0-9-]+)", path)
            if m:
                project = update_project(m.group(1), self._body())
                return self._json(200, project) if project else self._error(404, "project not found")
            m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/agents/(\d+)", path)
            if m:
                body = self._body()
                project = save_agent_output(
                    m.group(1), m.group(2), str(body.get("content", "")),
                    str(body.get("status", "done")),
                )
                return self._json(200, project) if project else self._error(404, "project not found")
            return self._error(404, "not found")
        except PermissionError as exc:
            return self._error(403, str(exc))
        except KeyError:
            return self._error(404, "not found")
        except (ValueError, json.JSONDecodeError) as exc:
            return self._error(400, str(exc))

    def do_DELETE(self):
        path = unquote(urlparse(self.path).path)
        m = re.fullmatch(r"/api/projects/([a-z0-9-]+)", path)
        if m:
            try:
                ok = delete_project(m.group(1))
            except ValueError as exc:
                return self._error(400, str(exc))
            return self._json(200, {"deleted": True}) if ok else self._error(404, "project not found")
        return self._error(404, "not found")


def main():
    global LLM_CONFIG
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    loaded = llm.load_dotenv(REPO / ".env")
    if loaded:
        print(f"Variáveis carregadas de .env: {', '.join(loaded)}")
    migrated = migrate_legacy_projects()
    if migrated:
        print(f"{migrated} projeto(s) importado(s) para data/projects.json")
    refresh_llm_config()
    reset_stale_runs()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Arquiteto de Ofertas — gerenciador em http://{args.host}:{args.port}")
    print(f"Skill: {SKILL_FILE}")
    print(f"Dados: {DATA_DIR}")
    if LLM_CONFIG:
        chain = " -> ".join(f"{c['name']} ({c['model']})" for c in LLM_CONFIG)
        print(f"Execução automática: {chain}")
    else:
        print("Execução automática: desativada (veja ARQ_PROVIDER no README)")
        for reason in llm.load_config.last_errors:
            print(f"  - {reason}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
