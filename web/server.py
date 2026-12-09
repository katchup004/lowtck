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

REPO = Path(__file__).resolve().parent.parent
SKILL_FILE = Path(os.environ.get("SKILL_FILE", REPO / "arquiteto-de-ofertas.md"))
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO / "data"))
STATIC_DIR = Path(__file__).resolve().parent / "static"

PROJECT_FIELDS = [
    "name", "niche", "problem", "audience", "product",
    "price", "language", "platform", "assets", "competitors",
]
STATUSES = ("pending", "done", "approved")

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
# Projects
# ---------------------------------------------------------------------------

def projects_dir():
    return DATA_DIR / "projects"


def _project_path(project_id):
    if not _ID_RE.match(project_id or ""):
        raise ValueError("invalid project id")
    return projects_dir() / project_id


def _load_project(project_id):
    path = _project_path(project_id) / "project.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _save_project(project):
    folder = _project_path(project["id"])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "project.json").write_text(
        json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _agent_numbers():
    return [s["number"] for s in list_sections() if s["kind"] == "agent"]


def create_project(data):
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("name is required")
    inputs = {f: str(data.get(f, "")).strip() for f in PROJECT_FIELDS}
    inputs["name"] = name
    project_id = f"{slugify(name)[:40]}-{secrets.token_hex(3)}"
    project = {
        "id": project_id,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "inputs": inputs,
        "agents": {str(n): {"status": "pending"} for n in _agent_numbers()},
    }
    with _lock:
        _save_project(project)
    return project


def list_projects():
    root = projects_dir()
    if not root.exists():
        return []
    out = []
    for folder in sorted(root.iterdir()):
        project = _load_project(folder.name) if _ID_RE.match(folder.name) else None
        if project:
            out.append(project_summary(project))
    return out


def project_summary(project):
    agents = project["agents"]
    return {
        "id": project["id"],
        "name": project["inputs"]["name"],
        "created": project["created"],
        "approved": sum(1 for a in agents.values() if a["status"] == "approved"),
        "total": len(agents),
    }


def get_project(project_id):
    project = _load_project(project_id)
    if project is None:
        return None
    for n, state in project["agents"].items():
        out = _project_path(project_id) / f"agent-{n}.md"
        state["output"] = out.read_text(encoding="utf-8") if out.exists() else ""
    return project


def update_project(project_id, data):
    with _lock:
        project = _load_project(project_id)
        if project is None:
            return None
        for field in PROJECT_FIELDS:
            if field in data:
                project["inputs"][field] = str(data[field]).strip()
        if not project["inputs"].get("name"):
            raise ValueError("name is required")
        _save_project(project)
    return get_project(project_id)


def delete_project(project_id):
    with _lock:
        folder = _project_path(project_id)
        if not folder.exists():
            return False
        shutil.rmtree(folder)
    return True


def save_agent_output(project_id, number, content, status):
    if status not in STATUSES:
        raise ValueError("invalid status")
    with _lock:
        project = _load_project(project_id)
        if project is None:
            return None
        key = str(int(number))
        if key not in project["agents"]:
            raise ValueError("unknown agent")
        folder = _project_path(project_id)
        (folder / f"agent-{key}.md").write_text(content, encoding="utf-8")
        project["agents"][key]["status"] = status
        project["agents"][key]["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _save_project(project)
    return get_project(project_id)


def build_prompt(project_id, number):
    """Compose the prompt to run agent ``number`` for a project."""
    project = get_project(project_id)
    if project is None:
        return None
    key = str(int(number))
    if key not in project["agents"]:
        raise ValueError("unknown agent")
    _, sections = parse_skill(read_skill())
    by_id = {describe_section(s)["id"]: s for s in sections}
    agent = by_id.get(f"agent-{key}")
    if agent is None:
        raise ValueError("agent section not found")
    core = by_id.get("core-principles")

    parts = [
        "Você é o Arquiteto de Ofertas. Siga as instruções abaixo.",
        "",
    ]
    if core:
        parts += ["## Princípios centrais", "\n".join(core["lines"]).strip(), ""]
    inputs = project["inputs"]
    parts.append("## Inputs do projeto")
    labels = {
        "name": "Nome do projeto", "niche": "Nicho/Mercado", "problem": "Problema específico",
        "audience": "Público-alvo", "product": "Tipo de produto", "price": "Preço",
        "language": "Idioma", "platform": "Plataforma de venda",
        "assets": "Assets existentes", "competitors": "Concorrentes",
    }
    for field in PROJECT_FIELDS:
        if inputs.get(field):
            parts.append(f"- **{labels[field]}:** {inputs[field]}")
    parts.append("")
    for n in sorted(project["agents"], key=int):
        if int(n) >= int(key):
            break
        prev = project["agents"][n]
        if prev["status"] in ("done", "approved") and prev.get("output"):
            parts += [f"## Saída aprovada do Agente {n}", prev["output"].strip(), ""]
    parts += [
        f"## Instruções do Agente {key}",
        "\n".join(agent["lines"]).strip(),
    ]
    return "\n".join(parts)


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
        except (ValueError, KeyError) as exc:
            return self._error(400, str(exc))

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        try:
            if path == "/api/projects":
                return self._json(201, create_project(self._body()))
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
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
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
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Arquiteto de Ofertas — gerenciador em http://{args.host}:{args.port}")
    print(f"Skill: {SKILL_FILE}")
    print(f"Dados: {DATA_DIR}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
