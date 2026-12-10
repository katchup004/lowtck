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
          <div class="meta" style="margin-top:6px">${p.tracks.length} provedor(es) · ${p.approved}/${p.total} aprovados</div>
        </div>
        <div class="dots">${p.statuses.map((s, i) => `<span class="dot ${esc(s)}" title="Agente ${i + 1}: ${esc(s === "off" ? "desativado" : STATUS_LABEL[s])}"></span>`).join("")}</div>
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
  const enabled = project ? project.enabled_agents.map(Number) : [1, 2, 5, 6];
  $$("input[name=enabled]", form).forEach((cb) => { cb.checked = enabled.includes(Number(cb.value)); });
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
  data.enabled_agents = $$("input[name=enabled]:checked", form).map((i) => Number(i.value));
  if (!data.enabled_agents.length) {
    toast("Marque pelo menos um agente", true);
    return;
  }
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
    renderProject();
    schedulePoll();
  } catch (err) {
    toast(err.message, true);
    location.hash = "#/projects";
  }
}

const trackList = (p) => Object.keys(p.tracks).map((slug) => ({ slug, ...p.tracks[slug] }));
const enabledList = (p) => p.enabled_agents.map(Number).sort((a, b) => a - b);

function renderProject() {
  const p = state.project;
  if (!p) return;
  const inputs = p.inputs;
  $("#project-title").textContent = inputs.name;
  const chips = [inputs.niche, inputs.product, inputs.price, inputs.language, inputs.platform].filter(Boolean);
  $("#project-chips").innerHTML = chips.map((c) => `<span class="chip">${esc(c)}</span>`).join("");

  const tracks = trackList(p);
  const enabled = enabledList(p);
  const cells = tracks.flatMap((t) => enabled.map((n) => t.agents[String(n)]));
  const count = (st) => cells.filter((c) => c.status === st).length;
  const anyRunning = count("running") > 0;
  const concluded = count("done") + count("approved");

  // stepper: one status per agent, aggregated across providers
  $("#stepper").innerHTML = [1, 2, 3, 4, 5, 6].map((n) => {
    const st = p.agg[String(n)];
    const inner = st === "approved" ? "✓" : st === "running" ? `<span class="spinner"></span>` : n;
    return `<div class="step ${esc(st)}"><div class="step-dot">${inner}</div>
      <div class="step-label">${esc(STEPS[n - 1])}</div></div>`;
  }).join("");
  const reached = [1, 2, 3, 4, 5, 6].filter((n) => ["done", "approved"].includes(p.agg[String(n)])).length;
  $("#stepper").style.setProperty("--progress", Math.max(0, Math.min(1, (reached - 1) / 5)));

  const trackChips = tracks.map((t) => `<span class="chip">${esc(t.slug)} · ${esc(t.model || "manual")}</span>`).join("");
  $("#project-summary").innerHTML = `
    <div class="track-chips">${trackChips}</div>
    <span><strong>${count("approved")}</strong> aprovadas</span>
    <span><strong>${concluded}</strong> de ${cells.length} saídas concluídas</span>
    <span><strong>${count("running")}</strong> em execução</span>
    <span><strong>${count("error")}</strong> com erro</span>`;

  renderPdfLink();
  const runBtn = $("#project-run");
  runBtn.disabled = anyRunning || !state.aiConfigured;
  runBtn.textContent = anyRunning ? "Executando…" : `▶ Executar em ${tracks.length} provedor${tracks.length === 1 ? "" : "es"}`;
  runBtn.title = state.aiConfigured ? "Cada provedor roda os agentes ativos em paralelo" : "Adicione uma chave em Chaves de API";

  const notice = $("#project-notice");
  if (!state.aiConfigured) {
    notice.className = "notice warn";
    notice.innerHTML = `Execução automática desativada. Adicione uma chave em <a href="#/keys">Chaves de API</a>. Enquanto isso, use "Prompt" e cole as saídas manualmente.`;
  } else if (tracks.length > 1) {
    notice.className = "notice ok";
    notice.innerHTML = `Cada provedor percorre o mesmo fluxo com o próprio modelo. Compare as colunas e marque como <strong>Aprovado</strong> a saída que preferir.`;
  } else {
    notice.className = "notice hidden";
    notice.innerHTML = "";
  }

  // cards (keep cards with unsaved edits untouched while polling)
  const container = $("#agent-cards");
  if (container.dataset.project !== p.id) {
    container.innerHTML = "";
    container.dataset.project = p.id;
  }
  [1, 2, 3, 4, 5, 6].forEach((n) => {
    const existing = container.querySelector(`[data-card="${n}"]`);
    const hasEdits = [...state.dirty].some((k) => k.startsWith(`${n}|`));
    if (existing && hasEdits) {
      updatePills(existing, n, tracks);
      return;
    }
    const html = agentCardHtml(p, n, tracks, enabled);
    if (existing) existing.outerHTML = html;
    else container.insertAdjacentHTML("beforeend", html);
  });
}

function updatePills(card, n, tracks) {
  tracks.forEach((t) => {
    const a = t.agents[String(n)];
    const pill = card.querySelector(`[data-pill="${n}|${t.slug}"]`);
    if (pill) { pill.className = `pill ${a.status}`; pill.textContent = STATUS_LABEL[a.status]; }
  });
}

function trackColumnHtml(n, t) {
  const a = t.agents[String(n)];
  const key = `${n}|${t.slug}`;
  return `
    <div class="track-col">
      <div class="track-head">
        <div><strong>${esc(t.slug)}</strong><span class="muted small">${esc(t.model || "manual")}</span></div>
        <span class="pill ${esc(a.status)}" data-pill="${esc(key)}">${esc(STATUS_LABEL[a.status])}</span>
      </div>
      ${a.error ? `<div class="error-box">${esc(a.error)}</div>` : ""}
      <textarea data-out="${esc(key)}" spellcheck="false" placeholder="A saída deste provedor aparece aqui. Também é possível colar uma saída feita manualmente.">${esc(a.output)}</textarea>
      <div class="row">
        <div class="actions">
          <button class="btn ghost small" data-prompt="${esc(key)}">Prompt</button>
          <button class="btn ghost small" data-copy="${esc(key)}" ${a.output ? "" : "disabled"}>Copiar</button>
        </div>
        <div class="actions">
          <select data-st="${esc(key)}">
            <option value="done" ${a.status === "done" ? "selected" : ""}>Concluído</option>
            <option value="approved" ${a.status === "approved" ? "selected" : ""}>Aprovado</option>
            <option value="pending" ${a.status === "pending" ? "selected" : ""}>Pendente</option>
          </select>
          <button class="btn primary small" data-save="${esc(key)}">Salvar</button>
        </div>
      </div>
    </div>`;
}

function agentCardHtml(p, n, tracks, enabled) {
  const info = AGENT_INFO[n] || {};
  const off = !enabled.includes(n);
  const open = state.open.has(n);
  const agg = p.agg[String(n)];
  const runDisabled = !state.aiConfigured || hasRunning() ? "disabled" : "";
  return `
  <article class="card agent-card status-${esc(agg)} ${open ? "open" : ""}" data-card="${n}">
    <button class="agent-head" data-toggle="${n}" aria-expanded="${open}">
      <span class="badge ${off ? "alt" : ""}">${n}</span>
      <span class="agent-title"><strong>${esc(info.name || `Agente ${n}`)}</strong><span>${esc(info.role || "")}</span></span>
      <span class="pill ${esc(agg)}" data-agg="${n}">${off ? "Desativado" : esc(STATUS_LABEL[agg])}</span>
      <span class="chev">›</span>
    </button>
    <div class="agent-body ${open ? "" : "hidden"}">
      <div class="row" style="margin-top:0">
        <div class="actions">
          <button class="btn ghost small" data-enable="${n}">${off ? "Ativar este agente" : "Desativar nesta execução"}</button>
          ${off ? "" : `<button class="btn ghost small" data-run="${n}" ${runDisabled}>Executar daqui (todos os provedores)</button>`}
        </div>
      </div>
      ${off ? `<p class="muted small" style="margin-top:10px">Desativado: não é executado. Ative para incluí-lo nas próximas execuções.</p>` : ""}
      <div class="tracks-grid">${tracks.map((t) => trackColumnHtml(n, t)).join("")}</div>
    </div>
  </article>`;
}

function hasRunning() {
  return !!state.project && (!!state.project.running ||
    trackList(state.project).some((t) => Object.values(t.agents).some((a) => a.status === "running")));
}

// keep the project PDF link pointing at the current project; disabled while a run is active
function renderPdfLink() {
  const link = $("#project-pdf");
  if (!state.project) return;
  link.href = `/api/projects/${encodeURIComponent(state.project.id)}/pdf`;
  const busy = hasRunning();
  link.classList.toggle("disabled", busy);
  link.setAttribute("aria-disabled", busy ? "true" : "false");
  link.title = busy ? "Aguarde o fim da execução para gerar o PDF" : "Baixa um PDF com os dados e as saídas de cada provedor";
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
  } else if (t.dataset.enable) {
    const n = Number(t.dataset.enable);
    const current = enabledList(p);
    const next = current.includes(n) ? current.filter((x) => x !== n) : [...current, n];
    if (!next.length) return toast("Mantenha pelo menos um agente ativo", true);
    try {
      state.project = await api("PUT", `/api/projects/${p.id}`, { enabled_agents: next });
      renderProject();
    } catch (err) {
      toast(err.message, true);
    }
  } else if (t.dataset.save) {
    const [n, slug] = t.dataset.save.split("|");
    const content = $(`[data-out="${n}|${slug}"]`).value;
    const status = $(`[data-st="${n}|${slug}"]`).value;
    try {
      state.project = await api("PUT", `/api/projects/${p.id}/tracks/${encodeURIComponent(slug)}/agents/${n}`, { content, status });
      state.dirty.delete(`${n}|${slug}`);
      toast(`Agente ${n} · ${slug} salvo`);
      renderProject();
    } catch (err) {
      toast(err.message, true);
    }
  } else if (t.dataset.prompt) {
    const [n, slug] = t.dataset.prompt.split("|");
    try {
      const { prompt } = await api("GET", `/api/projects/${p.id}/prompt/${n}?track=${encodeURIComponent(slug)}`);
      openModal(`Prompt — Agente ${n} · ${slug}`, "Cole no seu agente (ex.: Claude Code) e depois cole a saída na coluna deste provedor.", prompt);
    } catch (err) {
      toast(err.message, true);
    }
  } else if (t.dataset.run) {
    await runPipeline(Number(t.dataset.run));
  } else if (t.dataset.copy) {
    const [n, slug] = t.dataset.copy.split("|");
    await copyText(p.tracks[slug].agents[n].output || "");
  }
});

$("#view-project-detail").addEventListener("input", (e) => {
  if (e.target.matches("textarea[data-out]")) state.dirty.add(e.target.dataset.out);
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

$("#project-pdf").addEventListener("click", (e) => {
  if (hasRunning()) {
    e.preventDefault();
    toast("Aguarde o fim da execução para gerar o PDF", true);
  }
});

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
