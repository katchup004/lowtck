"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const LOCAL = ["localhost", "127.0.0.1", "[::1]", ""].includes(location.hostname);

const STEPS = ["Mercado", "Copy", "VSL & vendas", "Página", "Criativos", "Tráfego"];
const AGENT_INFO = {
  1: { name: "Analista de Mercado", role: "Demanda, concorrência e veredito GO/NO-GO" },
  2: { name: "Copywriter de Produto", role: "Mecanismo único, funil e banco de copy" },
  3: { name: "Roteirista & Copy de Vendas", role: "Roteiro de VSL e página de vendas" },
  4: { name: "Construtor de Página", role: "Página HTML responsiva" },
  5: { name: "Diretor de Criativos", role: "Especificações de criativos e ângulos" },
  6: { name: "Estrategista de Tráfego", role: "Campanhas, públicos, budget e escala" },
};
const STATUS_LABEL = { pending: "Pendente", running: "Executando", done: "Concluído", approved: "Aprovado", error: "Erro" };

const state = {
  sections: [],
  section: null,
  original: "",
  project: null,
  dirty: new Set(),
  open: new Set(),
  pollTimer: null,
  providers: [],
  loadedProjectId: null,
  aiConfigured: false,
};

// ---------- API & helpers ----------
async function api(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || `HTTP ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return data;
}

function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.add("hidden"), 3200);
}

function fmtDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });
}

// ---------- router ----------
const VIEWS = {
  projects: "#view-projects",
  "project-form": "#view-project-form",
  "project-detail": "#view-project-detail",
  agents: "#view-agents",
  keys: "#view-keys",
};

function showView(name) {
  $$(".view").forEach((v) => v.classList.toggle("active", v === $(VIEWS[name])));
  const navKey = name.startsWith("project") ? "projects" : name;
  $$(".nav-item").forEach((a) => a.classList.toggle("active", a.dataset.nav === navKey));
}

function route() {
  const hash = location.hash.replace(/^#\/?/, "");
  const parts = hash.split("/").filter(Boolean);
  stopPolling();
  if (parts[0] === "projects" && parts[1] === "new") {
    showView("project-form");
    openProjectForm(null);
  } else if (parts[0] === "projects" && parts[1] && parts[2] === "edit") {
    showView("project-form");
    openEditForm(parts[1]);
  } else if (parts[0] === "projects" && parts[1]) {
    showView("project-detail");
    loadProjectDetail(parts[1]);
  } else if (parts[0] === "agents") {
    showView("agents");
    loadSections();
  } else if (parts[0] === "keys") {
    showView("keys");
    loadProviders();
  } else {
    showView("projects");
    loadProjects();
  }
}

window.addEventListener("hashchange", route);

// ---------- AI status (sidebar) ----------
async function refreshAiStatus() {
  try {
    const cfg = await api("GET", "/api/config");
    state.aiConfigured = !!cfg.configured;
    const el = $("#ai-value");
    if (cfg.configured) {
      el.className = "ai-value on";
      el.textContent = cfg.providers.map((p) => p.name).join(" → ");
    } else {
      el.className = "ai-value off";
      el.textContent = "Inativa — adicione uma chave em Chaves de API";
    }
    return cfg;
  } catch {
    state.aiConfigured = false;
    return { configured: false };
  }
}

// ---------- projects list ----------
async function loadProjects() {
  const { projects } = await api("GET", "/api/projects");
  const grid = $("#projects-grid");
  $("#projects-empty").classList.toggle("hidden", projects.length > 0);
  grid.classList.toggle("hidden", projects.length === 0);
  grid.innerHTML = projects.map((p) => {
    const pct = p.total ? Math.round((p.done / p.total) * 100) : 0;
    return `
      <article class="card project-card" data-id="${esc(p.id)}" tabindex="0">
        <div>
          <h3>${esc(p.name)}</h3>
          <div class="meta">${esc(p.niche || "Sem nicho")} · criado em ${esc(fmtDate(p.created))}</div>
        </div>
        <div>
          <div class="progress"><span style="width:${pct}%"></span></div>
          <div class="meta" style="margin-top:6px">${p.approved}/${p.total} aprovados · ${p.done}/${p.total} concluídos</div>
        </div>
        <div class="dots">${p.statuses.map((s) => `<span class="dot ${esc(s)}" title="${esc(STATUS_LABEL[s])}"></span>`).join("")}</div>
      </article>`;
  }).join("");
  $$(".project-card", grid).forEach((card) => {
    const go = () => (location.hash = `#/projects/${card.dataset.id}`);
    card.addEventListener("click", go);
    card.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  });
}

$("#btn-new-project").addEventListener("click", () => (location.hash = "#/projects/new"));
$("#btn-new-project-2").addEventListener("click", () => (location.hash = "#/projects/new"));

// ---------- project form ----------
function openProjectForm(project) {
  const form = $("#project-form");
  form.reset();
  form.dataset.editing = project ? project.id : "";
  $("#form-title").textContent = project ? "Editar dados do projeto" : "Novo projeto";
  $("#form-submit").textContent = project ? "Salvar alterações" : "Criar projeto";
  if (project) {
    Object.entries(project.inputs).forEach(([k, v]) => { if (form.elements[k]) form.elements[k].value = v; });
  }
}

async function openEditForm(id) {
  try {
    const project = await api("GET", `/api/projects/${encodeURIComponent(id)}`);
    openProjectForm(project);
  } catch (err) {
    toast(err.message, true);
    location.hash = "#/projects";
  }
}

$("#project-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  const btn = $("#form-submit");
  btn.disabled = true;
  try {
    let project;
    if (form.dataset.editing) {
      project = await api("PUT", `/api/projects/${form.dataset.editing}`, data);
      toast("Dados atualizados");
    } else {
      const created = await api("POST", "/api/projects", data);
      project = created.project;
      toast(created.run.started ? "Projeto criado — agentes em execução" : `Projeto criado. ${created.run.reason}`, !created.run.started);
    }
    location.hash = `#/projects/${project.id}`;
  } catch (err) {
    toast(err.message, true);
  } finally {
    btn.disabled = false;
  }
});

// ---------- project detail ----------
async function loadProjectDetail(id) {
  try {
    const project = await api("GET", `/api/projects/${encodeURIComponent(id)}`);
    if (state.loadedProjectId !== id) {
      state.dirty = new Set();
      state.open = new Set();
    }
    state.loadedProjectId = id;
    state.project = project;
    renderProject();
    await refreshAiStatus();
    schedulePoll();
  } catch (err) {
    toast(err.message, true);
    location.hash = "#/projects";
  }
}

function renderProject() {
  const p = state.project;
  if (!p) return;
  const inputs = p.inputs;
  $("#project-title").textContent = inputs.name;
  const chips = [inputs.niche, inputs.product, inputs.price, inputs.language, inputs.platform].filter(Boolean);
  $("#project-chips").innerHTML = chips.map((c) => `<span class="chip">${esc(c)}</span>`).join("");

  const agents = Object.keys(p.agents).sort((a, b) => a - b).map((n) => ({ n, ...p.agents[n] }));
  const count = (st) => agents.filter((a) => a.status === st).length;
  const anyRunning = count("running") > 0;
  const doneCount = agents.filter((a) => a.status === "done" || a.status === "approved").length;

  // stepper
  const stepper = $("#stepper");
  stepper.innerHTML = agents.map((a, i) => `
    <div class="step ${esc(a.status)}">
      <div class="step-dot">${a.status === "approved" ? "✓" : a.status === "running" ? `<span class="spinner"></span>` : a.n}</div>
      <div class="step-label">${esc(STEPS[i] || `Agente ${a.n}`)}</div>
    </div>`).join("");
  const reached = agents.filter((a) => a.status === "done" || a.status === "approved").length;
  stepper.style.setProperty("--progress", Math.max(0, Math.min(1, reached / (agents.length - 1 || 1))));

  $("#project-summary").innerHTML = `
    <span><strong>${count("approved")}</strong> aprovados</span>
    <span><strong>${doneCount}</strong> de ${agents.length} concluídos</span>
    <span><strong>${count("running")}</strong> em execução</span>
    <span><strong>${count("error")}</strong> com erro</span>`;

  // run button
  const runBtn = $("#project-run");
  runBtn.disabled = anyRunning || !LOCAL_AI_OK();
  runBtn.textContent = anyRunning ? "Executando…" : "▶ Executar pipeline";
  runBtn.title = LOCAL_AI_OK() ? "" : "Adicione uma chave em Chaves de API";

  const notice = $("#project-notice");
  if (!LOCAL_AI_OK()) {
    notice.className = "notice warn";
    notice.innerHTML = `Execução automática desativada. Adicione uma chave em <a href="#/keys">Chaves de API</a> para os agentes rodarem sozinhos. Você ainda pode usar "Gerar prompt".`;
  } else {
    notice.className = "notice hidden";
    notice.innerHTML = "";
  }

  // cards (keep cards with unsaved edits untouched while polling)
  const container = $("#agent-cards");
  if (!container.dataset.project || container.dataset.project !== p.id) {
    container.innerHTML = "";
    container.dataset.project = p.id;
  }
  agents.forEach((a) => {
    const existing = container.querySelector(`[data-card="${a.n}"]`);
    if (existing && state.dirty.has(a.n)) {
      // user is editing this output: only refresh the status pill
      const pill = existing.querySelector(".pill");
      if (pill) { pill.className = `pill ${a.status}`; pill.textContent = STATUS_LABEL[a.status]; }
      return;
    }
    const html = agentCardHtml(a);
    if (existing) existing.outerHTML = html;
    else container.insertAdjacentHTML("beforeend", html);
  });
  $$(`[data-card]`, container).forEach((el) => {
    if (!agents.some((a) => String(a.n) === el.dataset.card)) el.remove();
  });
}

function LOCAL_AI_OK() {
  return !!(state.aiConfigured);
}

function agentCardHtml(a) {
  const info = AGENT_INFO[a.n] || {};
  const open = state.open.has(a.n);
  return `
  <article class="card agent-card status-${esc(a.status)} ${open ? "open" : ""}" data-card="${a.n}">
    <button class="agent-head" data-toggle="${a.n}" aria-expanded="${open}">
      <span class="badge">${a.n}</span>
      <span class="agent-title"><strong>${esc(info.name || `Agente ${a.n}`)}</strong><span>${esc(info.role || "")}</span></span>
      <span class="pill ${esc(a.status)}">${esc(STATUS_LABEL[a.status])}</span>
      <span class="chev">›</span>
    </button>
    <div class="agent-body ${open ? "" : "hidden"}">
      ${a.error ? `<div class="error-box">${esc(a.error)}</div>` : ""}
      <div class="row" style="margin-top:0">
        <div class="actions">
          <button class="btn ghost small" data-prompt="${a.n}">Gerar prompt</button>
          <button class="btn ghost small" data-run="${a.n}" ${!state.aiConfigured || hasRunning() ? "disabled" : ""}>Executar daqui</button>
        </div>
        <div class="actions">
          <button class="btn ghost small" data-copy="${a.n}" ${a.output ? "" : "disabled"}>Copiar saída</button>
        </div>
      </div>
      <textarea data-out="${a.n}" spellcheck="false" placeholder="A saída do agente aparece aqui. Você também pode colar uma saída feita manualmente.">${esc(a.output)}</textarea>
      <div class="row">
        <label style="flex-direction:row;align-items:center;gap:8px">Status
          <select data-st="${a.n}">
            <option value="done" ${a.status === "done" ? "selected" : ""}>Concluído</option>
            <option value="approved" ${a.status === "approved" ? "selected" : ""}>Aprovado</option>
            <option value="pending" ${a.status === "pending" ? "selected" : ""}>Pendente</option>
          </select>
        </label>
        <button class="btn primary small" data-save="${a.n}">Salvar saída</button>
      </div>
    </div>
  </article>`;
}

function hasRunning() {
  return !!state.project && Object.values(state.project.agents).some((a) => a.status === "running");
}

function stopPolling() {
  clearInterval(state.pollTimer);
  state.pollTimer = null;
}

function schedulePoll() {
  stopPolling();
  if (!hasRunning()) return;
  state.pollTimer = setInterval(async () => {
    if (!state.project) return stopPolling();
    try {
      state.project = await api("GET", `/api/projects/${state.project.id}`);
      renderProject();
      if (!hasRunning()) {
        stopPolling();
        toast("Execução finalizada");
      }
    } catch {
      stopPolling();
    }
  }, 2500);
}

// delegated actions on the project detail
$("#view-project-detail").addEventListener("click", async (e) => {
  const t = e.target.closest("button, a");
  if (!t) return;
  const p = state.project;
  if (t.dataset.toggle) {
    const n = Number(t.dataset.toggle);
    state.open.has(n) ? state.open.delete(n) : state.open.add(n);
    const card = $(`[data-card="${n}"]`);
    card.classList.toggle("open", state.open.has(n));
    $(".agent-body", card).classList.toggle("hidden", !state.open.has(n));
    t.setAttribute("aria-expanded", state.open.has(n));
  } else if (t.dataset.save) {
    const n = t.dataset.save;
    const content = $(`[data-out="${n}"]`).value;
    const status = $(`[data-st="${n}"]`).value;
    try {
      state.project = await api("PUT", `/api/projects/${p.id}/agents/${n}`, { content, status });
      state.dirty.delete(Number(n));
      toast(`Agente ${n} salvo`);
      renderProject();
    } catch (err) {
      toast(err.message, true);
    }
  } else if (t.dataset.prompt) {
    const n = t.dataset.prompt;
    try {
      const { prompt } = await api("GET", `/api/projects/${p.id}/prompt/${n}`);
      openModal(`Prompt — Agente ${n}`, "Cole no seu agente (ex.: Claude Code) e depois cole a saída em \"Saída\".", prompt);
    } catch (err) {
      toast(err.message, true);
    }
  } else if (t.dataset.run) {
    await runPipeline(Number(t.dataset.run));
  } else if (t.dataset.copy) {
    await copyText(p.agents[t.dataset.copy].output || "");
  }
});

$("#view-project-detail").addEventListener("input", (e) => {
  if (e.target.matches("textarea[data-out]")) state.dirty.add(Number(e.target.dataset.out));
});

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copiado");
  } catch {
    toast("Não foi possível copiar", true);
  }
}

async function runPipeline(from) {
  const p = state.project;
  try {
    const res = await api("POST", `/api/projects/${p.id}/run`, { from });
    toast(res.reason, !res.started);
  } catch (err) {
    toast(err.message, true);
  }
  state.project = await api("GET", `/api/projects/${p.id}`);
  renderProject();
  schedulePoll();
}

$("#project-run").addEventListener("click", () => runPipeline(1));

$("#project-edit").addEventListener("click", () => {
  location.hash = `#/projects/${state.project.id}/edit`;
});

$("#project-delete").addEventListener("click", async () => {
  const p = state.project;
  if (!confirm(`Excluir o projeto "${p.inputs.name}" e todas as saídas? Essa ação não pode ser desfeita.`)) return;
  try {
    await api("DELETE", `/api/projects/${p.id}`);
    state.project = null;
    toast("Projeto excluído");
    location.hash = "#/projects";
  } catch (err) {
    toast(err.message, true);
  }
});

// ---------- prompt modal ----------
function openModal(title, hint, text) {
  $("#modal-title").textContent = title;
  $("#modal-hint").textContent = hint;
  $("#modal-text").value = text;
  $("#modal").classList.remove("hidden");
}
$("#modal-close").addEventListener("click", () => $("#modal").classList.add("hidden"));
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") $("#modal").classList.add("hidden"); });
$("#modal-copy").addEventListener("click", () => copyText($("#modal-text").value));

// ---------- agents (skill sections) ----------
async function loadSections() {
  const { sections } = await api("GET", "/api/agents");
  state.sections = sections;
  const row = (s) => `
    <button class="list-item ${state.section === s.id ? "selected" : ""}" data-id="${esc(s.id)}">
      ${s.number ? `<span class="badge">${s.number}</span>` : `<span class="badge alt">§</span>`}
      <span class="item-name">${esc(s.name)}</span>
      <span class="muted small">${s.chars.toLocaleString("pt-BR")}</span>
    </button>`;
  $("#section-list").innerHTML =
    `<div class="list-title">Agentes</div>${sections.filter((s) => s.kind === "agent").map(row).join("")}` +
    `<div class="list-title">Seções gerais</div>${sections.filter((s) => s.kind !== "agent").map(row).join("")}`;
  $$("#section-list .list-item").forEach((b) => b.addEventListener("click", () => openSection(b.dataset.id)));
  if (state.section) {
    $$("#section-list .list-item").forEach((b) => b.classList.toggle("selected", b.dataset.id === state.section));
  }
}

function dirtySection() {
  return !!state.section && $("#agent-body").value !== state.original;
}

async function openSection(id) {
  if (dirtySection() && !confirm("Há alterações não salvas. Descartar?")) return;
  const sec = await api("GET", `/api/agents/${id}`);
  state.section = id;
  state.original = sec.body;
  $("#agent-empty").classList.add("hidden");
  $("#agent-editor").classList.remove("hidden");
  $("#agent-title").textContent = sec.title;
  $("#agent-meta").textContent = sec.kind === "agent" ? `Agente ${sec.number} · ${sec.name}` : "Seção geral das instruções";
  $("#agent-body").value = sec.body;
  $("#agent-status").textContent = "";
  $$("#section-list .list-item").forEach((b) => b.classList.toggle("selected", b.dataset.id === id));
}

$("#agent-save").addEventListener("click", async () => {
  try {
    const sec = await api("PUT", `/api/agents/${state.section}`, { body: $("#agent-body").value });
    state.original = sec.body;
    $("#agent-status").textContent = `Salvo às ${new Date().toLocaleTimeString("pt-BR")} — backup criado em data/backups.`;
    toast("Instruções salvas");
    loadSections();
  } catch (e) {
    toast(e.message, true);
  }
});
$("#agent-reload").addEventListener("click", () => state.section && openSection(state.section));
window.addEventListener("beforeunload", (e) => {
  if (dirtySection()) { e.preventDefault(); e.returnValue = ""; }
});

// ---------- API keys ----------
async function loadProviders() {
  const [{ providers }] = await Promise.all([api("GET", "/api/settings/providers"), refreshAiStatus()]);
  state.providers = providers;
  $("#keys-remote").classList.toggle("hidden", LOCAL);
  $("#provider-grid").innerHTML = providers.map(providerCardHtml).join("");
  state.aiConfigured = providers.some((p) => p.configured);
}

function providerCardHtml(p) {
  const disabled = LOCAL ? "" : "disabled";
  const origin = p.source ? `origem: ${p.source}` : "sem chave";
  const modelPlaceholder = p.default_model || (p.builtin ? "obrigatório (ex.: nome do modelo)" : "modelo padrão");
  return `
  <article class="card provider" data-slug="${esc(p.slug)}">
    <div class="provider-head">
      <div>
        <h3>${esc(p.name)}</h3>
        <div class="muted">${p.free_models ? `${p.free_models} modelos gratuitos` : p.builtin ? "API paga" : ""}</div>
      </div>
      <span class="status-tag ${p.configured ? "on" : "off"}">${p.configured ? "Configurada" : "Sem chave"}</span>
    </div>
    ${p.configured ? `
    <div class="key-line">
      <div class="key-mask">${esc(p.masked_key)}</div>
      <span class="muted small">${esc(origin)}</span>
    </div>` : ""}
    <div class="key-line">
      <input type="password" data-key placeholder="${p.configured ? "Trocar chave (cole a nova)" : "Cole sua chave aqui"}" autocomplete="off" spellcheck="false" ${disabled}>
      <button class="btn ghost small" data-eye type="button" title="Mostrar/ocultar" ${disabled}>👁</button>
    </div>
    <label>Modelo
      <input data-model value="${esc(p.model)}" placeholder="${esc(modelPlaceholder)}" ${disabled}>
    </label>
    <div class="btn-row">
      <button class="btn primary small" data-save-key ${disabled}>Salvar</button>
      <button class="btn ghost small" data-test ${p.configured ? "" : "disabled"}>Testar conexão</button>
      ${p.source === "interface" ? `<button class="btn danger small" data-clear ${disabled}>Remover chave</button>` : ""}
      ${p.api_key_url ? `<a class="btn ghost small" href="${esc(p.api_key_url)}" target="_blank" rel="noopener">Criar chave ↗</a>` : ""}
    </div>
    <div class="test-result hidden" data-result></div>
  </article>`;
}

$("#provider-grid").addEventListener("click", async (e) => {
  const btn = e.target.closest("button");
  if (!btn) return;
  const card = btn.closest(".provider");
  const slug = card.dataset.slug;
  const result = $("[data-result]", card);
  const showResult = (ok, text) => {
    result.className = `test-result ${ok ? "ok" : "fail"}`;
    result.textContent = text;
  };
  try {
    if (btn.hasAttribute("data-eye")) {
      const input = $("[data-key]", card);
      input.type = input.type === "password" ? "text" : "password";
    } else if (btn.hasAttribute("data-save-key")) {
      const apiKey = $("[data-key]", card).value.trim();
      const model = $("[data-model]", card).value.trim();
      const body = { model };
      if (apiKey) body.api_key = apiKey;
      await api("PUT", `/api/settings/providers/${slug}`, body);
      toast(apiKey ? "Chave salva" : "Modelo salvo");
      await loadProviders();
    } else if (btn.hasAttribute("data-clear")) {
      if (!confirm(`Remover a chave de ${card.querySelector("h3").textContent}?`)) return;
      await api("PUT", `/api/settings/providers/${slug}`, { clear_key: true });
      toast("Chave removida");
      await loadProviders();
    } else if (btn.hasAttribute("data-test")) {
      btn.disabled = true;
      btn.textContent = "Testando…";
      showResult(true, "Enviando uma requisição de teste…");
      result.className = "test-result";
      try {
        const r = await api("POST", `/api/settings/providers/${slug}/test`, {});
        if (r.ok) showResult(true, `Conexão OK · modelo ${r.model}\nResposta: ${r.reply}`);
        else if (r.key_accepted) {
          result.className = "test-result warn";
          result.textContent = `${r.error}\nModelo: ${r.model}`;
        } else showResult(false, r.error);
      } finally {
        btn.disabled = false;
        btn.textContent = "Testar conexão";
      }
    }
  } catch (err) {
    showResult(false, err.message);
    toast(err.message, true);
  }
});

// ---------- boot ----------
refreshAiStatus();
route();
