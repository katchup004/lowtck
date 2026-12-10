"""Tests for the agent web manager. Run: python3 -m unittest discover -s tests -v"""
import importlib
import urllib.error
import tempfile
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
    def setUp(self):
        self._orig = server.LLM_CONFIG
        server.LLM_CONFIG = None

    def tearDown(self):
        server.LLM_CONFIG = self._orig

    def test_pipeline_flow(self):
        p = server.create_project({"name": "Zumbido Sem Fim", "niche": "Saúde"})
        pid = p["id"]
        self.assertEqual(p["enabled_agents"], [1, 2, 5, 6])
        self.assertIn("manual", p["tracks"])
        self.assertEqual(len(p["tracks"]["manual"]["agents"]), 6)
        self.assertTrue(pid.startswith("zumbido-sem-fim-"))

        server.save_track_output(pid, "manual", 1, "RELATORIO GO", "approved")
        prompt = server.build_prompt(pid, 2, track="manual")
        self.assertIn("RELATORIO GO", prompt)
        self.assertIn("Saúde", prompt)
        self.assertIn("Instruções do Agente 2", prompt)
        self.assertNotIn("Instruções do Agente 3", prompt)

        server.save_track_output(pid, "manual", 2, "COPY DRAFT", "pending")
        self.assertNotIn("COPY DRAFT", server.build_prompt(pid, 3, track="manual"))

        mine = [x for x in server.list_projects() if x["id"] == pid][0]
        self.assertEqual(mine["approved"], 1)
        self.assertEqual(server.project_summary(server.get_project(pid))["statuses"][0], "approved")

        self.assertTrue(server.delete_project(pid))
        self.assertIsNone(server.get_project(pid))

    def test_enabled_agents_can_be_changed(self):
        p = server.create_project({"name": "Ligar Agentes"})
        updated = server.update_project(p["id"], {"enabled_agents": [1, 3, 4]})
        self.assertEqual(updated["enabled_agents"], [1, 3, 4])
        self.assertEqual(server.get_project(p["id"])["agg"]["2"], "off")
        with self.assertRaises(ValueError):
            server.update_project(p["id"], {"enabled_agents": [7]})
        with self.assertRaises(ValueError):
            server.update_project(p["id"], {"enabled_agents": []})

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            server.create_project({"name": "  "})
        with self.assertRaises(ValueError):
            server.get_project("../etc")
        p = server.create_project({"name": "X"})
        with self.assertRaises(ValueError):
            server.save_track_output(p["id"], "manual", 1, "x", "hacked")
        with self.assertRaises(ValueError):
            server.save_track_output(p["id"], "manual", 9, "x", "done")
        with self.assertRaises(KeyError):
            server.save_track_output(p["id"], "nao-existe", 1, "x", "done")


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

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

    def test_track_output_and_prompt_routes(self):
        status, body = self.req("POST", "/api/projects", {"name": "Trilha HTTP", "niche": "Saúde"})
        self.assertEqual(status, 201)
        pid = json.loads(body)["project"]["id"]
        status, body = self.req("PUT", f"/api/projects/{pid}/tracks/manual/agents/1",
                                {"content": "SAIDA HTTP", "status": "approved"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["tracks"]["manual"]["agents"]["1"]["output"], "SAIDA HTTP")
        status, body = self.req("GET", f"/api/projects/{pid}/prompt/2?track=manual")
        self.assertEqual(status, 200)
        self.assertIn("SAIDA HTTP", json.loads(body)["prompt"])
        self.assertEqual(self.req("GET", f"/api/projects/{pid}/prompt/2?track=../x")[0], 400)
        self.assertEqual(self.req("PUT", f"/api/projects/{pid}/tracks/nao-existe/agents/1",
                                  {"content": "x", "status": "done"})[0], 404)
        self.req("DELETE", f"/api/projects/{pid}")

    def test_create_and_delete_project_over_http(self):
        status, body = self.req("POST", "/api/projects", {"name": "HTTP Teste"})
        self.assertEqual(status, 201)
        created = json.loads(body)
        pid = created["project"]["id"]
        self.assertIn("run", created)
        self.assertEqual(self.req("GET", f"/api/projects/{pid}/prompt/1")[0], 200)
        self.assertEqual(self.req("GET", "/api/config")[0], 200)
        self.assertEqual(self.req("DELETE", f"/api/projects/{pid}")[0], 200)
        self.assertEqual(self.req("POST", "/api/projects", {"name": ""})[0], 400)


class FakeLLM:
    """Stands in for the real provider. Records (provider, agent) and can fail specific pairs."""
    def __init__(self, fail=()):
        import threading
        self.calls = []
        self.fail = set(fail)
        self.lock = threading.Lock()

    def __call__(self, configs, system, user, timeout=600):
        cfg = configs[0]
        n = [i for i in range(1, 7) if f"## Instruções do Agente {i}" in system][0]
        with self.lock:
            self.calls.append((cfg["name"], n, system, user))
        if (cfg["name"], n) in self.fail:
            raise server.llm.LLMError("HTTP 401 do provedor")
        return f"SAIDA-{cfg['name']}-{n}"


def wait_idle(pid, timeout=10):
    import time
    end = time.time() + timeout
    while time.time() < end:
        with server._active_lock:
            if pid not in server._active_runs:
                return
        time.sleep(0.02)
    raise AssertionError("pipeline did not finish")


TWO_PROVIDERS = [{"name": "alpha", "model": "m1", "kind": "openai"},
                 {"name": "beta", "model": "m2", "kind": "openai"}]


class AutoRunTests(unittest.TestCase):
    def setUp(self):
        self._orig = (server.LLM_CONFIG, server.llm.complete)
        server.LLM_CONFIG = [dict(c) for c in TWO_PROVIDERS]

    def tearDown(self):
        server.LLM_CONFIG, server.llm.complete = self._orig

    def test_each_provider_runs_enabled_agents_on_its_own_track(self):
        fake = FakeLLM()
        server.llm.complete = fake
        p = server.create_project({"name": "Auto", "niche": "Saúde"})
        self.assertEqual(sorted(p["tracks"]), ["alpha", "beta"])
        started, reason = server.start_pipeline(p["id"], 1)
        self.assertTrue(started)
        self.assertIn("alpha", reason)
        wait_idle(p["id"])
        project = server.get_project(p["id"])
        for slug in ("alpha", "beta"):
            agents = project["tracks"][slug]["agents"]
            for n in (1, 2, 5, 6):
                self.assertEqual(agents[str(n)]["status"], "done")
                self.assertEqual(agents[str(n)]["output"], f"SAIDA-{slug}-{n}")
            for n in (3, 4):  # off by default: never executed
                self.assertEqual(agents[str(n)]["status"], "pending")
        executed = {(name, n) for name, n, _, _ in fake.calls}
        self.assertEqual(executed, {(s, n) for s in ("alpha", "beta") for n in (1, 2, 5, 6)})

    def test_context_is_isolated_per_provider(self):
        fake = FakeLLM()
        server.llm.complete = fake
        p = server.create_project({"name": "Isolado"})
        server.start_pipeline(p["id"], 1)
        wait_idle(p["id"])
        alpha_5 = [c for c in fake.calls if c[0] == "alpha" and c[1] == 5][0][3]
        self.assertIn("SAIDA-alpha-1", alpha_5)
        self.assertNotIn("SAIDA-beta-1", alpha_5)
        self.assertIn("NÃO fazem parte do fluxo", alpha_5)
        self.assertIn("3 (Roteirista", alpha_5)

    def test_one_provider_failing_does_not_stop_the_other(self):
        server.llm.complete = FakeLLM(fail={("beta", 2)})
        p = server.create_project({"name": "Falha"})
        server.start_pipeline(p["id"], 1)
        wait_idle(p["id"])
        project = server.get_project(p["id"])
        beta = project["tracks"]["beta"]["agents"]
        self.assertEqual(beta["1"]["status"], "done")
        self.assertEqual(beta["2"]["status"], "error")
        self.assertIn("401", beta["2"]["error"])
        self.assertEqual(beta["5"]["status"], "pending")
        self.assertEqual(project["agg"]["2"], "error")
        alpha = project["tracks"]["alpha"]["agents"]
        self.assertTrue(all(alpha[str(n)]["status"] == "done" for n in (1, 2, 5, 6)))

    def test_rerun_from_agent_keeps_saved_outputs_of_that_track(self):
        fake = FakeLLM()
        server.llm.complete = fake
        p = server.create_project({"name": "Rerun"})
        server.save_track_output(p["id"], "alpha", 1, "BASE-APROVADA", "approved")
        server.start_pipeline(p["id"], 2)
        wait_idle(p["id"])
        project = server.get_project(p["id"])
        self.assertEqual(project["tracks"]["alpha"]["agents"]["1"]["output"], "BASE-APROVADA")
        self.assertEqual(project["tracks"]["alpha"]["agents"]["6"]["status"], "done")
        self.assertNotIn(1, [n for _, n, _, _ in fake.calls])

    def test_without_provider_nothing_runs(self):
        server.LLM_CONFIG = None
        p = server.create_project({"name": "Manual"})
        started, reason = server.start_pipeline(p["id"], 1)
        self.assertFalse(started)
        self.assertIn("Chaves de API", reason)
        self.assertEqual(server.get_project(p["id"])["tracks"]["manual"]["agents"]["1"]["status"], "pending")

    def test_reset_stale_running_on_startup(self):
        p = server.create_project({"name": "Stale"})
        server._set_track_state(p["id"], "alpha", "1", status="running")
        server.reset_stale_runs()
        self.assertEqual(server.get_project(p["id"])["tracks"]["alpha"]["agents"]["1"]["status"], "pending")


class ParallelAndReportTests(unittest.TestCase):
    def setUp(self):
        self._orig = (server.LLM_CONFIG, server.llm.complete)
        server.LLM_CONFIG = [dict(c) for c in TWO_PROVIDERS]

    def tearDown(self):
        server.LLM_CONFIG, server.llm.complete = self._orig

    def test_both_providers_are_in_flight_at_the_same_time(self):
        # Each provider's first agent must wait for the other one. If the
        # providers ran one after the other, the barrier would time out.
        barrier = threading.Barrier(2, timeout=5)
        seen = []

        def fake(configs, system, user, timeout=600):
            n = [i for i in range(1, 7) if f"## Instruções do Agente {i}" in system][0]
            if n == 1:
                barrier.wait()
            seen.append((configs[0]["name"], n))
            return f"OK-{configs[0]['name']}-{n}"

        server.llm.complete = fake
        p = server.create_project({"name": "Paralelo"})
        started, reason = server.start_pipeline(p["id"], 1)
        self.assertTrue(started)
        wait_idle(p["id"])
        project = server.get_project(p["id"])
        for slug in ("alpha", "beta"):
            self.assertEqual(project["tracks"][slug]["agents"]["1"]["status"], "done", slug)
            self.assertEqual(project["tracks"][slug]["agents"]["6"]["output"], f"OK-{slug}-6")
        self.assertFalse(project["running"])

    def test_both_tracks_exist_right_after_start_and_empty_manual_track_is_removed(self):
        server.llm.complete = FakeLLM()
        p = server.create_project({"name": "Sem manual"})
        # a project created before any provider existed has an empty legacy track
        server.PROJECTS_DB.update(lambda db: db["projects"][p["id"]]["tracks"].__setitem__(
            "manual", server._new_track("manual")))
        server.start_pipeline(p["id"], 1)
        project = server.get_project(p["id"])  # read straight after the start call
        self.assertEqual(sorted(project["tracks"]), ["alpha", "beta"])
        self.assertTrue(project["running"])
        wait_idle(p["id"])

    def test_pdf_contains_each_provider_output_separately(self):
        server.llm.complete = FakeLLM(fail={("beta", 2)})
        p = server.create_project({"name": "Relatório", "niche": "Saúde"})
        server.start_pipeline(p["id"], 1)
        wait_idle(p["id"])
        data, filename = server.project_report(p["id"])
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
        text = data.decode("cp1252", errors="replace")
        self.assertIn("Provedor: alpha", text)
        self.assertIn("Provedor: beta", text)
        self.assertIn("SAIDA-alpha-1", text)
        self.assertIn("SAIDA-beta-1", text)
        self.assertIn("Erro: ", text)
        self.assertIn("Relatório", text)
        self.assertIn("Saúde", text)
        self.assertTrue(filename.endswith(".pdf"))
        # the xref table must point at real objects
        start = int(data.rsplit(b"startxref", 1)[1].split()[0])
        self.assertEqual(data[start:start + 4], b"xref")

    def test_pdf_route_serves_attachment(self):
        p = server.create_project({"name": "Rota PDF"})
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{httpd.server_address[1]}/api/projects/{p['id']}/pdf"
            with urllib.request.urlopen(url) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers["Content-Type"], "application/pdf")
                self.assertIn("attachment", resp.headers["Content-Disposition"])
                self.assertTrue(resp.read().startswith(b"%PDF"))
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_address[1]}/api/projects/nao-existe/pdf")
            self.assertEqual(ctx.exception.code, 404)
        finally:
            httpd.shutdown()
            httpd.server_close()


class StorageTests(unittest.TestCase):
    def test_projects_are_stored_in_json(self):
        p = server.create_project({"name": "Json Store"})
        slug = next(iter(p["tracks"]))
        data = json.loads((TMP / "data" / "projects.json").read_text(encoding="utf-8"))
        self.assertIn(p["id"], data["projects"])
        server.save_track_output(p["id"], slug, 1, "CONTEUDO", "done")
        data = json.loads((TMP / "data" / "projects.json").read_text(encoding="utf-8"))
        self.assertEqual(data["projects"][p["id"]]["tracks"][slug]["agents"]["1"]["output"], "CONTEUDO")
        self.assertTrue(server.delete_project(p["id"]))
        data = json.loads((TMP / "data" / "projects.json").read_text(encoding="utf-8"))
        self.assertNotIn(p["id"], data["projects"])

    def test_corrupt_json_is_reported_not_overwritten(self):
        from store import JsonFile
        path = TMP / "broken.json"
        path.write_text("{não é json", encoding="utf-8")
        with self.assertRaises(ValueError):
            JsonFile(path, {}).read()
        self.assertEqual(path.read_text(encoding="utf-8"), "{não é json")

    def test_migrates_legacy_project_folders_and_v1_schema(self):
        legacy = TMP / "legacy_data" / "projects" / "velho-abc123"
        legacy.mkdir(parents=True)
        (legacy / "project.json").write_text(json.dumps({
            "id": "velho-abc123", "created": "2026-01-01T00:00:00",
            "inputs": {"name": "Velho", "niche": "x"},
            "agents": {"1": {"status": "approved"}, "2": {"status": "pending"}},
        }), encoding="utf-8")
        (legacy / "agent-1.md").write_text("SAIDA ANTIGA", encoding="utf-8")
        from store import JsonFile
        orig = server.PROJECTS_DB
        server.PROJECTS_DB = JsonFile(TMP / "legacy_data" / "projects.json", {"version": 2, "projects": {}})
        orig_dir = server.DATA_DIR
        server.DATA_DIR = TMP / "legacy_data"
        try:
            self.assertEqual(server.migrate_legacy_projects(), 1)
            project = server.get_project("velho-abc123")
            self.assertIn("manual", project["tracks"])
            self.assertEqual(project["tracks"]["manual"]["agents"]["1"]["output"], "SAIDA ANTIGA")
            self.assertEqual(project["tracks"]["manual"]["agents"]["2"]["output"], "")
            self.assertEqual(project["enabled_agents"], [1, 2, 5, 6])
            self.assertFalse((TMP / "legacy_data" / "projects").exists())
        finally:
            server.PROJECTS_DB = orig
            server.DATA_DIR = orig_dir


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self._orig_cfg = server.LLM_CONFIG
        self._settings_path = server.SETTINGS.path
        if self._settings_path.exists():
            self._settings_path.unlink()
        for var in ("GROQ_API_KEY", "OPENROUTER_API_KEY"):
            os.environ.pop(var, None)

    def tearDown(self):
        server.LLM_CONFIG = self._orig_cfg
        if self._settings_path.exists():
            self._settings_path.unlink()

    def test_key_saved_masked_and_used_for_provider_chain(self):
        item = server.save_provider_settings("groq", {"api_key": "gsk_TESTE_1234567890"})
        self.assertTrue(item["configured"])
        self.assertEqual(item["source"], "interface")
        self.assertEqual(item["masked_key"], "••••7890")
        self.assertNotIn("TESTE_12", json.dumps(server.provider_status()))
        stored = json.loads(self._settings_path.read_text(encoding="utf-8"))
        self.assertEqual(stored["keys"]["GROQ_API_KEY"], "gsk_TESTE_1234567890")
        self.assertEqual([c["name"] for c in server.LLM_CONFIG], ["groq"])

    def test_clear_key_and_model_override(self):
        server.save_provider_settings("groq", {"api_key": "gsk_TESTE_1234567890", "model": "meu-modelo"})
        self.assertEqual(server.LLM_CONFIG[0]["model"], "meu-modelo")
        item = server.save_provider_settings("groq", {"clear_key": True, "model": ""})
        self.assertFalse(item["configured"])
        self.assertIsNone(server.LLM_CONFIG)

    def test_rejects_invalid_key_and_unknown_provider(self):
        with self.assertRaises(ValueError):
            server.save_provider_settings("groq", {"api_key": "curta"})
        with self.assertRaises(ValueError):
            server.save_provider_settings("groq", {"api_key": "com espaco dentro"})
        with self.assertRaises(KeyError):
            server.save_provider_settings("nao-existe", {"api_key": "x" * 20})

    def test_settings_endpoint_refused_from_non_local_host(self):
        import urllib.request
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        try:
            body = json.dumps({"api_key": "gsk_TESTE_1234567890"}).encode()
            req = urllib.request.Request(f"{base}/api/settings/providers/groq", data=body, method="PUT",
                                         headers={"Content-Type": "application/json",
                                                  "Host": "5000-abc.e2b.app"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req)
            self.assertEqual(ctx.exception.code, 403)
            self.assertFalse(self._settings_path.exists())

            req = urllib.request.Request(f"{base}/api/settings/providers/groq", data=body, method="PUT",
                                         headers={"Content-Type": "application/json", "Host": "localhost:8000"})
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 200)
            self.assertTrue(self._settings_path.exists())
            # reading the status (masked) is allowed everywhere
            req = urllib.request.Request(f"{base}/api/settings/providers", headers={"Host": "5000-abc.e2b.app"})
            with urllib.request.urlopen(req) as resp:
                self.assertNotIn(b"TESTE_12", resp.read())
        finally:
            httpd.shutdown()
            httpd.server_close()


class LLMConfigTests(unittest.TestCase):
    def test_anthropic_needs_key_and_model(self):
        from llm import load_config
        self.assertIsNone(load_config({}))
        self.assertIsNone(load_config({"ARQ_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "sk"}))
        cfg = load_config({"ANTHROPIC_API_KEY": "sk", "ARQ_MODEL": "m1"})
        self.assertEqual(cfg[0]["kind"], "anthropic")

    def test_free_provider_uses_catalog_defaults(self):
        from llm import load_config, public_config
        cfg = load_config({"ARQ_PROVIDER": "groq", "GROQ_API_KEY": "gsk_secret"})
        self.assertEqual(cfg[0]["base_url"], "https://api.groq.com/openai/v1")
        self.assertTrue(cfg[0]["model"])
        self.assertNotIn("gsk_secret", json.dumps(public_config(cfg)))

    def test_chain_skips_missing_keys_and_keeps_order(self):
        from llm import load_config
        cfg = load_config({"ARQ_PROVIDER": "openrouter,groq,mistral-ai",
                           "GROQ_API_KEY": "g", "MISTRAL_API_KEY": "m"})
        self.assertEqual([c["name"] for c in cfg], ["groq", "mistral-ai"])
        self.assertTrue(any("openrouter" in e for e in load_config.last_errors))

    def test_auto_detects_providers_with_keys(self):
        from llm import load_config
        cfg = load_config({"GROQ_API_KEY": "g", "GEMINI_API_KEY": "x"})
        self.assertEqual([c["name"] for c in cfg], ["google-gemini", "groq"])  # catalog order
        # anthropic is only auto-used when ARQ_MODEL is also set
        self.assertIsNone(load_config({"ANTHROPIC_API_KEY": "sk"}))
        cfg = load_config({"ANTHROPIC_API_KEY": "sk", "ARQ_MODEL": "m"})
        self.assertEqual([c["name"] for c in cfg], ["anthropic"])

    def test_dotenv_loads_without_overriding(self):
        import os
        import llm
        d = Path(tempfile.mkdtemp())
        env_file = d / ".env"
        env_file.write_text('# comentário\nGROQ_API_KEY="from-file"\nexport MISTRAL_API_KEY=abc\nEMPTY=\nKEEP_ME=file\n')
        os.environ["KEEP_ME"] = "real"
        os.environ.pop("GROQ_API_KEY", None)
        os.environ.pop("MISTRAL_API_KEY", None)
        try:
            loaded = llm.load_dotenv(env_file)
            self.assertIn("GROQ_API_KEY", loaded)
            self.assertEqual(os.environ["GROQ_API_KEY"], "from-file")
            self.assertEqual(os.environ["MISTRAL_API_KEY"], "abc")
            self.assertEqual(os.environ["KEEP_ME"], "real")
            self.assertNotIn("EMPTY", os.environ)
            self.assertEqual(llm.load_dotenv(d / "missing.env"), [])
        finally:
            for k in ("GROQ_API_KEY", "MISTRAL_API_KEY", "KEEP_ME"):
                os.environ.pop(k, None)
            shutil.rmtree(d, ignore_errors=True)

    def test_unknown_provider_is_reported(self):
        from llm import load_config
        self.assertIsNone(load_config({"ARQ_PROVIDER": "nope", "ARQ_API_KEY": "x"}))
        self.assertIn("desconhecido", load_config.last_errors[0])

    def test_url_building_for_openai_style_bases(self):
        import llm
        seen = []

        class Resp:
            def __init__(self, body): self.body = body
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return self.body

        def fake_urlopen(req, timeout=None):
            seen.append(req.full_url)
            return Resp(json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode())

        orig = llm.urllib.request.urlopen
        llm.urllib.request.urlopen = fake_urlopen
        try:
            base = {"name": "t", "kind": "openai", "key": "k", "model": "m", "max_tokens": 10}
            llm._call({**base, "base_url": "https://api.groq.com/openai/v1"}, "s", "u", 5)
            llm._call({**base, "base_url": "https://api.openai.com/v1"}, "s", "u", 5)
            llm._call({**base, "base_url": "https://host.example"}, "s", "u", 5)
            llm._call({**base, "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"}, "s", "u", 5)
        finally:
            llm.urllib.request.urlopen = orig
        self.assertEqual(seen, [
            "https://api.groq.com/openai/v1/chat/completions",
            "https://api.openai.com/v1/chat/completions",
            "https://host.example/v1/chat/completions",
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        ])

    def test_requests_do_not_use_default_python_user_agent(self):
        # Cloudflare (in front of Groq) returns 403 / error 1010 for "Python-urllib".
        import llm
        seen = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()

        def fake_urlopen(req, timeout=None):
            seen["ua"] = req.get_header("User-agent")
            return Resp()

        orig = llm.urllib.request.urlopen
        llm.urllib.request.urlopen = fake_urlopen
        try:
            llm._call({"name": "g", "kind": "openai", "key": "k", "model": "m", "max_tokens": 5,
                       "base_url": "https://api.groq.com/openai/v1"}, "s", "u", 5)
        finally:
            llm.urllib.request.urlopen = orig
        self.assertNotIn("Python-urllib", seen["ua"])
        self.assertIn("Mozilla", seen["ua"])

    def test_complete_falls_back_to_next_provider(self):
        import llm
        calls = []

        def fake_call(cfg, system, user, timeout):
            calls.append(cfg["name"])
            if cfg["name"] == "first":
                raise llm.LLMError("HTTP 429: rate limit")
            return "resposta-do-segundo"

        orig = llm._call
        llm._call = fake_call
        try:
            out = llm.complete([{"name": "first"}, {"name": "second"}], "s", "u")
        finally:
            llm._call = orig
        self.assertEqual(out, "resposta-do-segundo")
        self.assertEqual(calls, ["first", "second"])

    def test_retry_after_parsing(self):
        import llm
        self.assertAlmostEqual(llm.retry_after_seconds("Please try again in 11.055s."), 11.055)
        self.assertAlmostEqual(llm.retry_after_seconds("try again in 2m30s"), 150)
        self.assertAlmostEqual(llm.retry_after_seconds("try again in 250ms"), 0.25)
        self.assertIsNone(llm.retry_after_seconds("rate limited, no hint"))

    def test_429_with_short_hint_waits_and_retries_same_provider(self):
        import llm
        calls, sleeps = [], []

        def fake_call(cfg, system, user, timeout):
            calls.append(cfg["name"])
            if len(calls) == 1:
                raise llm.LLMError("HTTP 429: Please try again in 11.055s.")
            return "ok-depois-da-espera"

        orig_call, orig_sleep = llm._call, llm._sleep
        llm._call, llm._sleep = fake_call, sleeps.append
        try:
            out = llm.complete([{"name": "groq"}, {"name": "openrouter"}], "s", "u")
        finally:
            llm._call, llm._sleep = orig_call, orig_sleep
        self.assertEqual(out, "ok-depois-da-espera")
        self.assertEqual(calls, ["groq", "groq"])
        self.assertAlmostEqual(sleeps[0], 12.055)

    def test_429_with_long_hint_fails_over_without_waiting(self):
        import llm
        calls, sleeps = [], []

        def fake_call(cfg, system, user, timeout):
            calls.append(cfg["name"])
            if cfg["name"] == "groq":
                raise llm.LLMError("HTTP 429: Limit 200000 per day. Please try again in 6h12m3s.")
            return "da-openrouter"

        orig_call, orig_sleep = llm._call, llm._sleep
        llm._call, llm._sleep = fake_call, sleeps.append
        try:
            out = llm.complete([{"name": "groq"}, {"name": "openrouter"}], "s", "u")
        finally:
            llm._call, llm._sleep = orig_call, orig_sleep
        self.assertEqual(out, "da-openrouter")
        self.assertEqual(calls, ["groq", "openrouter"])
        self.assertEqual(sleeps, [])

    def test_transient_503_retries_then_succeeds(self):
        import llm
        calls, sleeps = [], []

        def fake_call(cfg, system, user, timeout):
            calls.append(cfg["name"])
            if len(calls) < 3:
                raise llm.LLMError('HTTP 503: {"type":"Overloaded"}')
            return "ok-depois-do-503"

        orig_call, orig_sleep = llm._call, llm._sleep
        llm._call, llm._sleep = fake_call, sleeps.append
        try:
            out = llm.complete([{"name": "nvidia"}, {"name": "groq"}], "s", "u")
        finally:
            llm._call, llm._sleep = orig_call, orig_sleep
        self.assertEqual(out, "ok-depois-do-503")
        self.assertEqual(calls, ["nvidia", "nvidia", "nvidia"])
        self.assertEqual(sleeps, [5, 15])

    def test_persistent_503_fails_over(self):
        import llm
        calls = []

        def fake_call(cfg, system, user, timeout):
            calls.append(cfg["name"])
            if cfg["name"] == "nvidia":
                raise llm.LLMError("HTTP 503: Overloaded")
            return "do-groq"

        orig_call, orig_sleep = llm._call, llm._sleep
        llm._call, llm._sleep = fake_call, (lambda s: None)
        try:
            out = llm.complete([{"name": "nvidia"}, {"name": "groq"}], "s", "u")
        finally:
            llm._call, llm._sleep = orig_call, orig_sleep
        self.assertEqual(out, "do-groq")
        self.assertEqual(calls, ["nvidia", "nvidia", "nvidia", "groq"])

    def test_complete_reports_all_failures(self):
        import llm
        orig = llm._call
        llm._call = lambda *a: (_ for _ in ()).throw(llm.LLMError("HTTP 401"))
        try:
            with self.assertRaises(llm.LLMError) as ctx:
                llm.complete([{"name": "a"}, {"name": "b"}], "s", "u")
        finally:
            llm._call = orig
        self.assertIn("a: HTTP 401", str(ctx.exception))
        self.assertIn("b: HTTP 401", str(ctx.exception))


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
