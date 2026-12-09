"use strict";

const $ = (sel) => document.querySelector(sel);
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const state = { sections: [], currentSection: null, projects: [], currentProject: null };

async function api(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.add("hidden"), 3000);
}

// ---------- tabs ----------
document.querySelectorAll(".tab").forEach((btn) =>
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `tab-${btn.dataset.tab}`));
    if (btn.dataset.tab === "projects") loadProjects();
  })
);

// ---------- agents ----------
async function loadSections() {
  const { sections } = await api("GET", "/api/agents");
  state.sections = sections;
  const agents = sections.filter((s) => s.kind === "agent");
  const others = sections.filter((s) => s.kind !== "agent");
  const item = (s) => `
    <button class="list-item ${state.currentSection === s.id ? "selected" : ""}" data-id="${esc(s.id)}">
      ${s.number ? `<span class="badge">${s.number}</span>` : `<span class="badge alt">§</span>`}
      <span class="item-name">${esc(s.name)}</span>
      <span class="muted small">${s.chars.toLocaleString("pt-BR")} car.</span>
    </button>`;
  $("#section-list").innerHTML =
    `<h3>Agentes</h3>${agents.map(item).join("")}<h3>Seções do sistema</h3>${others.map(item).join("")}`;
  $("#section-list").querySelectorAll(".list-item").forEach((b) =>
    b.addEventListener("click", () => openSection(b.dataset.id))
  );
}

async function openSection(id) {
  if (state.currentSection && dirtySection()) {
    if (!confirm("Há alterações não salvas. Descartar?")) return;
  }
  const sec = await api("GET", `/api/agents/${id}`);
  state.currentSection = id;
  state.original = sec.body;
  $("#agent-empty").classList.add("hidden");
  $("#agent-editor").classList.remove("hidden");
  $("#agent-title").textContent = sec.title;
  $("#agent-meta").textContent =
    sec.kind === "agent" ? `Agente ${sec.number} · ${sec.name}` : "Seção do sistema (instruções gerais)";
  $("#agent-body").value = sec.body;
  $("#agent-status").textContent = "";
  document.querySelectorAll("#section-list .list-item").forEach((b) =>
    b.classList.toggle("selected", b.dataset.id === id)
  );
}

function dirtySection() {
  return state.currentSection && $("#agent-body").value !== state.original;
}

$("#agent-save").addEventListener("click", async () => {
  try {
    const sec = await api("PUT", `/api/agents/${state.currentSection}`, { body: $("#agent-body").value });
    state.original = sec.body;
    $("#agent-status").textContent = `Salvo às ${new Date().toLocaleTimeString("pt-BR")} (backup criado em data/backups).`;
    toast("Alterações salvas");
    loadSections();
  } catch (e) {
    toast(e.message, true);
  }
});
$("#agent-reload").addEventListener("click", () => state.currentSection && openSection(state.currentSection));
window.addEventListener("beforeunload", (e) => {
  if (dirtySection()) { e.preventDefault(); e.returnValue = ""; }
});

// ---------- projects ----------
const PIPELINE_NAMES = {
  1: "Analista de Mercado",
  2: "Copywriter de Produto",
  3: "Roteirista de VSL & Copy",
  4: "Construtor de Página",
  5: "Diretor de Criativos",
  6: "Estrategista de Tráfego",
};
const STATUS_LABEL = { pending: "Pendente", running: "Executando…", done: "Concluído", approved: "Aprovado", error: "Erro" };
let pollTimer = null;
let aiConfig = { configured: false };

async function loadConfig() {
  aiConfig = await api("GET", "/api/config");
  $("#ai-badge").textContent = aiConfig.configured
    ? `IA automática: ${aiConfig.providers.map((p) => `${p.name} · ${p.model}`).join(" → ")}`
    : "IA automática desativada — veja ARQ_PROVIDER no README";
  $("#ai-badge").title = (aiConfig.skipped || []).join("\n");
  $("#ai-badge").className = "badge-ai " + (aiConfig.configured ? "on" : "off");
}

function schedulePoll() {
  const busy = state.currentProject && Object.values(state.currentProject.agents).some((a) => a.status === "running");
  if (busy && !pollTimer) {
    pollTimer = setInterval(async () => {
      if (!state.currentProject) return;
      state.currentProject = await api("GET", `/api/projects/${state.currentProject.id}`);
      renderProject();
      if (!Object.values(state.currentProject.agents).some((a) => a.status === "running")) {
        clearInterval(pollTimer); pollTimer = null; loadProjects();
      }
    }, 3000);
  }
}

async function runPipeline(from) {
  const p = state.currentProject;
  try {
    const res = await api("POST", `/api/projects/${p.id}/run`, { from });
    toast(res.reason);
  } catch (e) {
    toast(e.message, true);
  }
  state.currentProject = await api("GET", `/api/projects/${p.id}`);
  renderProject();
  loadProjects();
}

async function loadProjects() {
  const { projects } = await api("GET", "/api/projects");
  state.projects = projects;
  $("#project-list").innerHTML = projects.length
    ? projects.map((p) => `
        <button class="list-item ${state.currentProject?.id === p.id ? "selected" : ""}" data-id="${esc(p.id)}">
          <span class="item-name">${esc(p.name)}</span>
          <span class="muted small">${p.approved}/${p.total} aprovados</span>
        </button>`).join("")
    : `<p class="muted small">Nenhum projeto ainda.</p>`;
  $("#project-list").querySelectorAll(".list-item").forEach((b) =>
    b.addEventListener("click", () => openProject(b.dataset.id))
  );
}

async function openProject(id) {
  const project = await api("GET", `/api/projects/${id}`);
  state.currentProject = project;
  showOnly("#project-detail");
  renderProject();
  loadProjects();
}

function showOnly(sel) {
  ["#project-empty", "#project-form", "#project-detail"].forEach((s) =>
    $(s).classList.toggle("hidden", s !== sel)
  );
}

function renderProject() {
  const p = state.currentProject;
  const inputs = p.inputs;
  $("#project-title").textContent = inputs.name;
  const bits = [inputs.niche, inputs.product, inputs.price, inputs.language].filter(Boolean);
  $("#project-meta").textContent = bits.join(" · ") || "Sem detalhes";

  const anyRunning = Object.values(p.agents).some((a) => a.status === "running");
  $("#pipeline").innerHTML = `
    <div class="run-bar">
      <span class="muted small">${aiConfig.configured ? "Os agentes rodam em sequência, 1 → 6, usando os inputs e as saídas anteriores." : "Configure ARQ_API_KEY e ARQ_MODEL para execução automática. Você ainda pode usar \"Gerar prompt\"."}</span>
      <div class="actions">
        <button class="btn primary small-btn" data-run="1" ${!aiConfig.configured || anyRunning ? "disabled" : ""}>Executar pipeline</button>
      </div>
    </div>` + Object.keys(p.agents)
    .sort((a, b) => a - b)
    .map((n) => {
      const a = p.agents[n];
      return `
      <article class="agent-card status-${a.status}">
        <header>
          <span class="badge">${n}</span>
          <strong>${esc(PIPELINE_NAMES[n] || `Agente ${n}`)}</strong>
          <span class="pill ${a.status}">${STATUS_LABEL[a.status]}</span>
          <div class="actions">
            ${a.status === "running" ? `<span class="spinner"></span>` : ""}
            <button class="btn ghost small-btn" data-act="prompt" data-n="${n}">Gerar prompt</button>
            <button class="btn ghost small-btn" data-run="${n}" ${!aiConfig.configured || anyRunning ? "disabled" : ""}>Executar daqui</button>
            <button class="btn ghost small-btn" data-act="toggle" data-n="${n}">Saída</button>
          </div>
        </header>
        ${a.status === "error" ? `<p class="error-text">${esc(a.error)}</p>` : ""}
        <div class="output hidden" id="out-${n}">
          <textarea class="editor small-editor" id="ta-${n}" spellcheck="false" placeholder="Cole aqui a saída do agente ${n}">${esc(a.output)}</textarea>
          <div class="actions">
            <select id="st-${n}">
              <option value="done" ${a.status === "done" ? "selected" : ""}>Concluído</option>
              <option value="approved" ${a.status === "approved" ? "selected" : ""}>Aprovado</option>
              <option value="pending" ${a.status === "pending" ? "selected" : ""}>Pendente</option>
            </select>
            <button class="btn primary small-btn" data-act="save" data-n="${n}">Salvar saída</button>
          </div>
        </div>
      </article>`;
    })
    .join("");

  $("#pipeline").querySelectorAll("button[data-act]").forEach((b) =>
    b.addEventListener("click", () => pipelineAction(b.dataset.act, b.dataset.n))
  );
  $("#pipeline").querySelectorAll("button[data-run]").forEach((b) =>
    b.addEventListener("click", () => runPipeline(Number(b.dataset.run)))
  );
  schedulePoll();
}

async function pipelineAction(act, n) {
  const p = state.currentProject;
  if (act === "toggle") {
    $(`#out-${n}`).classList.toggle("hidden");
  } else if (act === "prompt") {
    const { prompt } = await api("GET", `/api/projects/${p.id}/prompt/${n}`);
    $("#modal-title").textContent = `Prompt — Agente ${n}: ${PIPELINE_NAMES[n] || ""}`;
    $("#modal-hint").textContent =
      "Cole este prompt no Claude Code (ou no seu agente), depois cole a saída de volta em \"Saída\".";
    $("#modal-text").value = prompt;
    $("#modal").classList.remove("hidden");
  } else if (act === "save") {
    try {
      const content = $(`#ta-${n}`).value;
      const status = $(`#st-${n}`).value;
      state.currentProject = await api("PUT", `/api/projects/${p.id}/agents/${n}`, { content, status });
      toast(`Agente ${n} salvo`);
      renderProject();
      loadProjects();
    } catch (e) {
      toast(e.message, true);
    }
  }
}

$("#modal-copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("#modal-text").value);
  toast("Prompt copiado");
});
$("#modal-close").addEventListener("click", () => $("#modal").classList.add("hidden"));

$("#new-project").addEventListener("click", () => {
  const form = $("#project-form");
  form.reset();
  form.dataset.editing = "";
  $("#form-title").textContent = "Novo projeto";
  form.querySelector("button[type=submit]").textContent = "Criar projeto";
  state.currentProject = null;
  showOnly("#project-form");
  loadProjects();
});

$("#project-edit").addEventListener("click", () => {
  const form = $("#project-form");
  const inputs = state.currentProject.inputs;
  Object.entries(inputs).forEach(([k, v]) => { if (form.elements[k]) form.elements[k].value = v; });
  form.dataset.editing = state.currentProject.id;
  $("#form-title").textContent = "Editar inputs do projeto";
  form.querySelector("button[type=submit]").textContent = "Salvar";
  showOnly("#project-form");
});

$("#form-cancel").addEventListener("click", () => {
  if (state.currentProject) { showOnly("#project-detail"); renderProject(); }
  else showOnly("#project-empty");
});

$("#project-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.currentTarget;
  const data = Object.fromEntries(new FormData(form).entries());
  try {
    let project;
    if (form.dataset.editing) {
      project = await api("PUT", `/api/projects/${form.dataset.editing}`, data);
      toast("Projeto atualizado");
    } else {
      const created = await api("POST", "/api/projects", data);
      project = created.project;
      toast(created.run.started ? "Projeto criado — agentes em execução" : `Projeto criado — ${created.run.reason}`);
    }
    state.currentProject = project;
    showOnly("#project-detail");
    renderProject();
    loadProjects();
  } catch (err) {
    toast(err.message, true);
  }
});

$("#project-delete").addEventListener("click", async () => {
  const p = state.currentProject;
  if (!confirm(`Excluir o projeto "${p.inputs.name}" e todas as saídas?`)) return;
  await api("DELETE", `/api/projects/${p.id}`);
  state.currentProject = null;
  showOnly("#project-empty");
  loadProjects();
  toast("Projeto excluído");
});

// ---------- boot ----------
loadSections().catch((e) => toast(e.message, true));
loadProjects().catch(() => {});
loadConfig().catch(() => {});
