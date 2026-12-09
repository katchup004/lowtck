"""Tests for the agent web manager. Run: python3 -m unittest discover -s tests -v"""
import importlib
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC_SKILL = REPO / "arquiteto-de-ofertas.md"
TMP = Path(tempfile.mkdtemp(prefix="arq-test-"))
os.environ["SKILL_FILE"] = str(TMP / "skill.md")
os.environ["DATA_DIR"] = str(TMP / "data")
shutil.copy(SRC_SKILL, TMP / "skill.md")
sys.path.insert(0, str(REPO / "web"))
server = importlib.import_module("server")


class ParserTests(unittest.TestCase):
    def test_round_trip_is_byte_exact(self):
        text = SRC_SKILL.read_text(encoding="utf-8")
        pre, secs = server.parse_skill(text)
        self.assertEqual(server.render_skill(pre, secs), text)

    def test_lists_six_agents_and_system_sections(self):
        ids = [s["id"] for s in server.list_sections()]
        for n in range(1, 7):
            self.assertIn(f"agent-{n}", ids)
        self.assertIn("core-principles", ids)
        self.assertIn("execution-flow", ids)
        agents = [s for s in server.list_sections() if s["kind"] == "agent"]
        self.assertEqual([a["number"] for a in agents], [1, 2, 3, 4, 5, 6])

    def test_headings_inside_code_fences_are_not_sections(self):
        text = "# A\nintro\n```\n# not a section\n```\n# B\nbody\n"
        _, secs = server.parse_skill(text)
        self.assertEqual([s["header"] for s in secs], ["# A", "# B"])


class SectionEditTests(unittest.TestCase):
    def test_update_only_touches_target_section(self):
        before = SRC_SKILL.read_text(encoding="utf-8")
        sec = server.get_section("agent-6")
        server.update_section("agent-6", sec["body"] + "\nNOTA DE TESTE")
        after = (TMP / "skill.md").read_text(encoding="utf-8")
        self.assertIn("NOTA DE TESTE", after)
        self.assertEqual(after.replace("\nNOTA DE TESTE", ""), before)
        self.assertTrue(list((TMP / "data" / "backups").glob("*.md")))
        # restore
        server.update_section("agent-6", sec["body"])
        self.assertEqual((TMP / "skill.md").read_text(encoding="utf-8"), before)

    def test_unknown_section_returns_none(self):
        self.assertIsNone(server.get_section("nope"))
        self.assertIsNone(server.update_section("nope", "x"))


class ProjectTests(unittest.TestCase):
    def test_pipeline_flow(self):
        p = server.create_project({"name": "Zumbido Sem Fim", "niche": "Saúde", "price": "R$47"})
        pid = p["id"]
        self.assertEqual(len(p["agents"]), 6)
        self.assertTrue(pid.startswith("zumbido-sem-fim-"))

        server.save_agent_output(pid, 1, "RELATORIO GO", "approved")
        prompt = server.build_prompt(pid, 2)
        self.assertIn("RELATORIO GO", prompt)
        self.assertIn("Saúde", prompt)
        self.assertIn("Instruções do Agente 2", prompt)
        self.assertNotIn("Instruções do Agente 3", prompt)

        # pending agent output must not leak into later prompts
        server.save_agent_output(pid, 2, "COPY DRAFT", "pending")
        self.assertNotIn("COPY DRAFT", server.build_prompt(pid, 3))

        listed = server.list_projects()
        self.assertEqual(listed[0]["approved"], 1)

        self.assertTrue(server.delete_project(pid))
        self.assertIsNone(server.get_project(pid))

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            server.create_project({"name": "  "})
        with self.assertRaises(ValueError):
            server.get_project("../etc")
        p = server.create_project({"name": "X"})
        with self.assertRaises(ValueError):
            server.save_agent_output(p["id"], 1, "x", "hacked")
        with self.assertRaises(ValueError):
            server.save_agent_output(p["id"], 9, "x", "done")


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def req(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method=method,
                                   headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_index_and_api(self):
        status, body = self.req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Gerenciador", body)
        self.assertEqual(self.req("GET", "/api/agents")[0], 200)
        self.assertEqual(self.req("GET", "/api/agents/agent-1")[0], 200)
        self.assertEqual(self.req("GET", "/api/agents/missing")[0], 404)
        self.assertEqual(self.req("GET", "/static/../server.py")[0], 404)

    def test_create_and_delete_project_over_http(self):
        status, body = self.req("POST", "/api/projects", {"name": "HTTP Teste"})
        self.assertEqual(status, 201)
        pid = json.loads(body)["id"]
        self.assertEqual(self.req("GET", f"/api/projects/{pid}/prompt/1")[0], 200)
        self.assertEqual(self.req("DELETE", f"/api/projects/{pid}")[0], 200)
        self.assertEqual(self.req("POST", "/api/projects", {"name": ""})[0], 400)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
