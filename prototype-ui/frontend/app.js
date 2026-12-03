const API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";
const LOCAL_AUDIT_KEY = "cpf_tsr_audit_log_v1";
const LOCAL_CHECKS_KEY = "cpf_step_checks_v1";

const state = {
  backendOnline: false,
  presets: [],
  activePresetKey: null,
  currentBriefing: null,
  selectedCategory: "ALL",
  hideOutdated: false,
  knowledgeData: null,
  kbFilterRepo: "all",
  kbSearchQuery: "",
  completedSteps: JSON.parse(localStorage.getItem(LOCAL_CHECKS_KEY) || "{}"),
  localAuditLog: JSON.parse(localStorage.getItem(LOCAL_AUDIT_KEY) || "[]"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showToast(message) {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

async function copyText(text, label = "Copied to clipboard") {
  try {
    await navigator.clipboard.writeText(text);
    showToast(label);
  } catch {
    showToast("Copy unavailable in this browser context");
  }
}

function updateConnectionPill(totalRecords) {
  const pill = document.getElementById("repoHealthPill");
  const modeLabel = state.backendOnline ? "Live API" : "Standalone Engine";
  pill.innerHTML = `
    <span class="dot"></span>
    <span>${totalRecords} Records · ${modeLabel}</span>
  `;
}

async function fetchJsonWithFallback(path, options = {}, localFn) {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3500);
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    state.backendOnline = true;
    return await res.json();
  } catch {
    state.backendOnline = false;
    return localFn();
  }
}

// --- Navigation Tabs ---

function switchView(viewName) {
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    const active = btn.dataset.view === viewName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });
}

// --- Presets & Intake ---

function loadPreset(presetKey, autoRun = true) {
  const preset = state.presets.find((p) => p.key === presetKey);
  if (!preset) return;
  state.activePresetKey = preset.key;

  document.getElementById("ticketIdInput").value = preset.ticket_id;
  document.getElementById("severitySelect").value = preset.severity;
  document.getElementById("problemInput").value = preset.problem_statement;

  document.getElementById("overrideComponent").value = "";
  document.getElementById("overrideVersion").value = "";
  document.getElementById("overrideResource").value = "";
  document.getElementById("overrideEnv").value = "";

  renderPresetButtons();
  if (autoRun) {
    runTriage();
  }
}

function renderPresetButtons() {
  const container = document.getElementById("presetList");
  container.innerHTML = state.presets
    .map(
      (p) => `
      <button class="preset-btn ${state.activePresetKey === p.key ? "active" : ""}" data-preset="${escapeHtml(p.key)}">
        <span class="preset-btn-badge">${escapeHtml(p.badge)}</span>
        <span class="preset-btn-title">${escapeHtml(p.name)}</span>
      </button>
    `
    )
    .join("");

  container.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => loadPreset(btn.dataset.preset, true));
  });
}

// --- Triage Execution (API with Seamless Local Engine Fallback) ---

async function runTriage() {
  const btn = document.getElementById("runTriageBtn");
  const problemStatement = document.getElementById("problemInput").value.trim();
  if (problemStatement.length < 5) {
    showToast("Please enter a customer problem statement (at least 5 characters).");
    return;
  }

  btn.disabled = true;
  btn.innerHTML = `<span>Analyzing across 4 repositories...</span>`;

  const payload = {
    ticket_id: document.getElementById("ticketIdInput").value.trim() || "CASE-NEW",
    severity: document.getElementById("severitySelect").value,
    problem_statement: problemStatement,
    override_component: document.getElementById("overrideComponent").value.trim() || null,
    override_version: document.getElementById("overrideVersion").value.trim() || null,
    override_resource_state: document.getElementById("overrideResource").value.trim() || null,
    override_environment: document.getElementById("overrideEnv").value.trim() || null,
  };

  try {
    const briefing = await fetchJsonWithFallback(
      "/api/triage",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
      () => window.LocalTriageEngine.runTriage(payload)
    );
    state.currentBriefing = briefing;
    updateConnectionPill(briefing.metrics.records_scanned);
    renderBriefing(briefing);
  } catch (err) {
    showToast(`Unexpected error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>
      <span>Analyze &amp; Find Precedents</span>
    `;
  }
}

// --- Rendering Results ---

function renderBriefing(b) {
  document.getElementById("telTicket").textContent = `${b.ticket_id} · ${b.severity}`;
  document.getElementById("telSources").textContent = `${b.metrics.sources_queried} / 4 Sources`;
  document.getElementById("telScanned").textContent = `${b.metrics.records_scanned} Records`;
  document.getElementById("telLatency").textContent = `${b.metrics.latency_ms} ms`;
  document.getElementById("telEngine").textContent = b.metrics.engine_mode;

  document.getElementById("execSummaryBox").textContent = b.executive_triage_summary;

  const banners = [];
  if (b.is_novel_or_low_confidence) {
    banners.push(`
      <div class="alert-banner novel">
        <span>🛡️</span>
        <div>
          <strong>Novel Issue Guardrail Active:</strong> No verified bug, active peer case, or confirmed fix matches this exact version and signature. Follow <strong>PB-001</strong> diagnostic capture below before escalating.
        </div>
      </div>
    `);
  }
  if (b.has_active_peer_incident) {
    banners.push(`
      <div class="alert-banner danger">
        <span>🔴</span>
        <div>
          <strong>Live Peer Incident Detected:</strong> Another customer is actively experiencing this same pattern. Link duplicate cases instead of troubleshooting from scratch.
        </div>
      </div>
    `);
  }
  if (b.has_version_drift_warning) {
    banners.push(`
      <div class="alert-banner warning">
        <span>⚠️</span>
        <div>
          <strong>Version-Drift Guardrail Triggered:</strong> One or more matched records target an older or incompatible product version. Review Watch-Out notes before applying any steps.
        </div>
      </div>
    `);
  }
  document.getElementById("alertBanners").innerHTML = banners.join("");

  const s = b.signals;
  document.getElementById("signalsGrid").innerHTML = `
    <div class="signal-box">
      <div class="signal-box-label">Component</div>
      <div class="signal-box-value">${escapeHtml(s.component)}</div>
    </div>
    <div class="signal-box">
      <div class="signal-box-label">Target Version</div>
      <div class="signal-box-value">${escapeHtml(s.version)}</div>
    </div>
    <div class="signal-box">
      <div class="signal-box-label">Resource State</div>
      <div class="signal-box-value">${escapeHtml(s.resource_state)}</div>
    </div>
    <div class="signal-box">
      <div class="signal-box-label">Symptoms</div>
      <div class="chip-list">${s.symptoms.map((sym) => `<span class="chip">${escapeHtml(sym)}</span>`).join("")}</div>
    </div>
    <div class="signal-box">
      <div class="signal-box-label">Error Signatures</div>
      <div class="chip-list">${
        s.error_signatures.length
          ? s.error_signatures.map((err) => `<span class="chip chip-err">${escapeHtml(err)}</span>`).join("")
          : '<span class="muted-empty">None detected</span>'
      }</div>
    </div>
    <div class="signal-box">
      <div class="signal-box-label">Recent Change &amp; Env</div>
      <div class="signal-box-value">${escapeHtml(s.recent_changes)}<br><small style="color:var(--text-subtle);font-weight:500;">${escapeHtml(s.environment_context)}</small></div>
    </div>
  `;

  document.getElementById("signalSpansBox").innerHTML = s.signal_spans
    .map(
      (sp) => `
      <div class="span-item">
        <strong>${escapeHtml(sp.label)}:</strong> ${escapeHtml(sp.value)} (${sp.confidence}%)
        <span class="span-quote">"${escapeHtml(sp.source_quote)}"</span>
      </div>
    `
    )
    .join("");

  const matches = b.matches || [];
  document.getElementById("countAll").textContent = matches.length;
  document.getElementById("countActive").textContent = matches.filter((m) => m.category === "Active Current Case").length;
  document.getElementById("countBugs").textContent = matches.filter((m) => m.category === "Known Bug").length;
  document.getElementById("countPlaybooks").textContent = matches.filter((m) => m.category === "Recommended Playbook").length;
  document.getElementById("countPast").textContent = matches.filter((m) => m.category === "Past Resolved Case").length;

  renderMatchCards();
  renderActionChecklist(b);
  document.getElementById("draftReplyBox").value = b.draft_customer_response;
}

function renderActionChecklist(b) {
  const listEl = document.getElementById("actionPlanList");
  const steps = b.recommended_action_plan || [];
  const ticketChecks = state.completedSteps[b.ticket_id] || {};

  listEl.innerHTML = steps
    .map((step, idx) => {
      const done = Boolean(ticketChecks[idx]);
      return `
        <li class="action-step-item ${done ? "done" : ""}" data-step-idx="${idx}">
          <input type="checkbox" class="action-step-check" ${done ? "checked" : ""} aria-label="Mark step ${idx + 1} complete" />
          <span class="action-step-num">${idx + 1}</span>
          <span class="action-step-text">${escapeHtml(step)}</span>
        </li>
      `;
    })
    .join("");

  const updateProgress = () => {
    const cur = state.completedSteps[b.ticket_id] || {};
    const doneCount = steps.filter((_, idx) => Boolean(cur[idx])).length;
    document.getElementById("checklistProgress").textContent = `${doneCount} / ${steps.length} done`;
  };
  updateProgress();

  listEl.querySelectorAll(".action-step-item").forEach((li) => {
    const idx = Number(li.dataset.stepIdx);
    const checkbox = li.querySelector(".action-step-check");
    const toggleStep = (checked) => {
      if (!state.completedSteps[b.ticket_id]) state.completedSteps[b.ticket_id] = {};
      state.completedSteps[b.ticket_id][idx] = checked;
      localStorage.setItem(LOCAL_CHECKS_KEY, JSON.stringify(state.completedSteps));
      li.classList.toggle("done", checked);
      updateProgress();
    };
    checkbox.addEventListener("change", (e) => toggleStep(e.target.checked));
    li.addEventListener("click", (e) => {
      if (e.target === checkbox) return;
      checkbox.checked = !checkbox.checked;
      toggleStep(checkbox.checked);
    });
  });
}

function categoryBadgeClass(category) {
  if (category === "Active Current Case") return "badge-active";
  if (category === "Known Bug") return "badge-bug";
  if (category === "Recommended Playbook") return "badge-playbook";
  return "badge-past";
}

function renderMatchCards() {
  const b = state.currentBriefing;
  if (!b) return;

  let items = [...b.matches];
  if (state.selectedCategory !== "ALL") {
    items = items.filter((m) => m.category === state.selectedCategory);
  }
  if (state.hideOutdated) {
    items = items.filter(
      (m) =>
        m.version_compatibility !== "Version Mismatch / Outdated" &&
        !m.verification_badge.includes("Unverified")
    );
  }

  const container = document.getElementById("matchCardsContainer");
  if (!items.length) {
    container.innerHTML = `
      <div class="card">
        <p class="muted-empty">No matched records under the current filter.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = items
    .map((m) => {
      const scoreClass = m.confidence_score >= 75 ? "high" : m.confidence_score >= 55 ? "med" : "low";
      const isOutdated = m.version_compatibility === "Version Mismatch / Outdated";
      const isActivePeer = m.category === "Active Current Case";
      const cardClasses = [
        "match-card",
        isOutdated ? "outdated-card" : "",
        isActivePeer ? "active-peer-card" : "",
      ].join(" ");

      const verBadgeClass = isOutdated ? "badge-warn" : m.version_compatibility === "Exact Match" ? "badge-exact" : "badge-neutral";

      return `
        <article class="${cardClasses}" data-record-id="${escapeHtml(m.record_id)}">
          <div class="match-card-top">
            <div>
              <div class="match-badges">
                <span class="badge ${categoryBadgeClass(m.category)}">${escapeHtml(m.category)}</span>
                <span class="badge badge-neutral">${escapeHtml(m.record_id)}</span>
                <span class="badge ${verBadgeClass}">${escapeHtml(m.version_compatibility)}</span>
                <span class="badge badge-neutral">${escapeHtml(m.verification_badge)}</span>
              </div>
              <h4 class="match-title">${escapeHtml(m.title)}</h4>
            </div>
            <div class="confidence-box">
              <div class="confidence-num ${scoreClass}">${m.confidence_score}%</div>
              <div class="confidence-label">Confidence</div>
              <div class="confidence-bar-track">
                <div class="confidence-bar-fill" style="width:${m.confidence_score}%"></div>
              </div>
            </div>
          </div>

          <div class="why-box">
            <strong>Why this matched:</strong> ${escapeHtml(m.why_it_matched)}
          </div>

          ${
            m.watch_outs
              ? `<div class="watchout-box">⚠️ <strong>Watch Out:</strong> ${escapeHtml(m.watch_outs)}</div>`
              : ""
          }

          ${
            m.extracted_steps && m.extracted_steps.length
              ? `
                <div class="steps-list">
                  <div class="field-label">Actionable Steps &amp; Commands</div>
                  ${m.extracted_steps
                    .map(
                      (step) => `
                        <div class="step-cmd-row">
                          <span>${escapeHtml(step)}</span>
                          <button class="copy-mini" data-copy="${escapeHtml(step)}">Copy</button>
                        </div>
                      `
                    )
                    .join("")}
                </div>
              `
              : ""
          }

          <details class="score-details-toggle">
            <summary>Score breakdown</summary>
            <div class="breakdown-grid">
              <div class="breakdown-item"><span>Semantic</span><strong>${m.confidence_breakdown.semantic_relevance}%</strong></div>
              <div class="breakdown-item"><span>Entity / Error</span><strong>${m.confidence_breakdown.entity_error_overlap}%</strong></div>
              <div class="breakdown-item"><span>Version</span><strong>${m.confidence_breakdown.version_alignment}%</strong></div>
              <div class="breakdown-item"><span>Validity</span><strong>${m.confidence_breakdown.resolution_validity}%</strong></div>
            </div>
          </details>

          <div class="match-footer">
            <button class="btn-ghost btn-xs view-citation-btn" data-id="${escapeHtml(m.record_id)}">
              View Source (${escapeHtml(m.record_id)})
            </button>
            <div class="feedback-actions">
              <button class="btn-ghost btn-xs fb-btn" data-id="${escapeHtml(m.record_id)}" data-action="helpful">👍 Helpful</button>
              <button class="btn-ghost btn-xs fb-btn" data-id="${escapeHtml(m.record_id)}" data-action="link_duplicate">🔗 Link Duplicate</button>
              <button class="btn-ghost btn-xs fb-btn" data-id="${escapeHtml(m.record_id)}" data-action="flag_gap">🚩 Flag Gap</button>
            </div>
          </div>
        </article>
      `;
    })
    .join("");

  container.querySelectorAll(".copy-mini").forEach((btn) => {
    btn.addEventListener("click", () => copyText(btn.dataset.copy, "Step copied to clipboard"));
  });
  container.querySelectorAll(".view-citation-btn").forEach((btn) => {
    btn.addEventListener("click", () => openCitationModal(btn.dataset.id));
  });
  container.querySelectorAll(".fb-btn").forEach((btn) => {
    btn.addEventListener("click", () => submitFeedback(btn.dataset.id, btn.dataset.action));
  });
}

// --- Modal Citation ---

function openCitationModal(recordId) {
  const match = state.currentBriefing?.matches.find((m) => m.record_id === recordId);
  if (!match) return;
  document.getElementById("modalCategory").textContent = `${match.category} · ${match.source_url}`;
  document.getElementById("modalTitle").textContent = `[${match.record_id}] ${match.title}`;
  document.getElementById("modalBody").innerHTML = `<pre>${escapeHtml(JSON.stringify(match.raw_record, null, 2))}</pre>`;
  document.getElementById("sourceModal").classList.remove("hidden");
}

function closeCitationModal() {
  document.getElementById("sourceModal").classList.add("hidden");
}

// --- Feedback & Escalation Loop ---

async function submitFeedback(recordId, action, notes = null) {
  const ticketId = state.currentBriefing?.ticket_id || document.getElementById("ticketIdInput").value || "CASE-NEW";
  const payload = { ticket_id: ticketId, record_id: recordId, action, notes, tsr_name: "Alex Rivera (TSR)" };

  await fetchJsonWithFallback(
    "/api/feedback",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    () => {
      const rec = {
        ...payload,
        id: `FB-${state.localAuditLog.length + 1}`,
        timestamp_utc: new Date().toISOString().replace("T", " ").slice(0, 19) + " UTC",
      };
      state.localAuditLog.unshift(rec);
      localStorage.setItem(LOCAL_AUDIT_KEY, JSON.stringify(state.localAuditLog));
      return rec;
    }
  );

  await refreshAuditLog();
  const labelMap = {
    helpful: `Confirmed ${recordId} as Helpful for ${ticketId}`,
    link_duplicate: `Linked ${ticketId} as duplicate of ${recordId}`,
    flag_gap: `Flagged knowledge gap on ${recordId}`,
    escalate_engineering: `Escalated ${ticketId} to Engineering with diagnostic bundle`,
    approved_reply: `Approved customer reply draft for ${ticketId}`,
    added_knowledge: `Indexed new record ${recordId} into knowledge base`,
  };
  showToast(labelMap[action] || "Action logged");
}

async function refreshAuditLog() {
  const logs = await fetchJsonWithFallback("/api/feedback", {}, () => state.localAuditLog);
  document.getElementById("auditCountBadge").textContent = logs.length;
  const container = document.getElementById("auditLogList");
  if (!logs.length) {
    container.innerHTML = `<p class="muted-empty">No actions logged yet. Confirm matches, link duplicates, or escalate novel issues.</p>`;
    return;
  }
  container.innerHTML = logs
    .map(
      (item) => `
      <div class="audit-item">
        <div><strong>[${escapeHtml(item.ticket_id)}]</strong> ${escapeHtml(item.action.replaceAll("_", " "))} → <code>${escapeHtml(item.record_id)}</code></div>
        ${item.notes ? `<div>${escapeHtml(item.notes)}</div>` : ""}
        <div class="audit-meta">${escapeHtml(item.tsr_name)} · ${escapeHtml(item.timestamp_utc)}</div>
      </div>
    `
    )
    .join("");
}

// --- Coverage Matrix ---

async function loadCoverageMatrix() {
  const rows = await fetchJsonWithFallback("/api/coverage-matrix", {}, () => window.LocalTriageEngine.getCoverageMatrix());
  document.getElementById("kpiTotal").textContent = rows.length;
  const tbody = document.getElementById("coverageMatrixBody");
  tbody.innerHTML = rows
    .map(
      (row) => `
      <tr>
        <td><strong>${escapeHtml(row.scenario_id)}</strong></td>
        <td><strong>${escapeHtml(row.category)}</strong></td>
        <td>${escapeHtml(row.input_summary)}</td>
        <td>${escapeHtml(row.expected_behavior)}</td>
        <td>${escapeHtml(row.guardrail_verified)}</td>
        <td><span class="badge badge-exact">${escapeHtml(row.status)}</span></td>
        <td>
          <button class="btn-ghost btn-xs run-matrix-btn" data-preset="${escapeHtml(row.preset_key)}">Run Live →</button>
        </td>
      </tr>
    `
    )
    .join("");

  tbody.querySelectorAll(".run-matrix-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchView("triage");
      loadPreset(btn.dataset.preset, true);
    });
  });
}

// --- Knowledge Base Explorer + Live Add Record ---

async function loadKnowledge() {
  state.knowledgeData = await fetchJsonWithFallback("/api/knowledge", {}, () => window.LocalTriageEngine.getKnowledge());
  renderKnowledge();
}

function renderKnowledge() {
  if (!state.knowledgeData) return;
  const q = state.kbSearchQuery.toLowerCase().trim();
  const repoMeta = {
    active_cases: { label: "Active Current Case", cls: "badge-active" },
    known_bugs: { label: "Known Bug", cls: "badge-bug" },
    playbooks: { label: "Official Playbook", cls: "badge-playbook" },
    past_cases: { label: "Past Resolved Case", cls: "badge-past" },
  };

  const cards = [];
  for (const [repoKey, items] of Object.entries(state.knowledgeData)) {
    if (state.kbFilterRepo !== "all" && state.kbFilterRepo !== repoKey) continue;
    for (const item of items) {
      const text = JSON.stringify(item).toLowerCase();
      if (q && !text.includes(q)) continue;

      const meta = repoMeta[repoKey] || { label: repoKey, cls: "badge-neutral" };
      const versions = item.applicable_versions || item.affected_versions || (item.version ? [item.version] : []);
      const statusText = item.status || item.approval_status || item.resolution_status || "";
      const summaryText = item.summary || item.root_cause || item.description || item.resolution || "";
      const steps = item.steps || [];

      cards.push(`
        <article class="card kb-card">
          <div class="match-badges">
            <span class="badge ${meta.cls}">${escapeHtml(meta.label)}</span>
            <span class="badge badge-neutral">${escapeHtml(item.id)}</span>
            <span class="badge badge-neutral">${escapeHtml(item.component || "All")}</span>
            ${versions.length ? `<span class="badge badge-neutral">${escapeHtml(versions.join(", "))}</span>` : ""}
          </div>
          <h4>${escapeHtml(item.title)}</h4>
          ${statusText ? `<div><span class="soft-chip">${escapeHtml(statusText)}</span></div>` : ""}
          ${summaryText ? `<p class="kb-summary">${escapeHtml(summaryText)}</p>` : ""}
          ${
            steps.length
              ? `<ol class="kb-steps-mini">${steps.slice(0, 3).map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ol>`
              : ""
          }
          <details class="kb-raw-json">
            <summary>View raw record JSON</summary>
            <pre>${escapeHtml(JSON.stringify(item, null, 2))}</pre>
          </details>
        </article>
      `);
    }
  }

  document.getElementById("knowledgeGrid").innerHTML = cards.length
    ? cards.join("")
    : `<div class="card"><p class="muted-empty">No knowledge records match your search.</p></div>`;
}

function openAddKbModal() {
  document.getElementById("addKbModal").classList.remove("hidden");
}

function closeAddKbModal() {
  document.getElementById("addKbModal").classList.add("hidden");
}

async function handleAddKbSubmit(e) {
  e.preventDefault();
  const stepsRaw = document.getElementById("kbStepsInput").value.trim();
  const payload = {
    repo: document.getElementById("kbRepoSelect").value,
    id: document.getElementById("kbIdInput").value.trim(),
    component: document.getElementById("kbComponentInput").value.trim(),
    version: document.getElementById("kbVersionInput").value.trim(),
    title: document.getElementById("kbTitleInput").value.trim(),
    summary: document.getElementById("kbSummaryInput").value.trim(),
    steps: stepsRaw ? stepsRaw.split("\n").map((s) => s.trim()).filter(Boolean) : [],
  };

  try {
    await fetchJsonWithFallback(
      "/api/knowledge",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
      () => window.LocalTriageEngine.addKnowledgeRecord(payload)
    );
    // Keep local engine in sync too
    if (state.backendOnline) {
      try {
        window.LocalTriageEngine.addKnowledgeRecord(payload);
      } catch {
        // ignore duplicate
      }
    }
    closeAddKbModal();
    document.getElementById("addKbForm").reset();
    await loadKnowledge();
    await submitFeedback(payload.id, "added_knowledge", `Added ${payload.title} (${payload.version})`);
    if (state.currentBriefing) {
      await runTriage();
    }
  } catch (err) {
    showToast(`Could not add record: ${err.message}`);
  }
}

// --- Bootstrap ---

async function init() {
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.querySelectorAll("#categoryFilterBar .cat-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedCategory = btn.dataset.cat;
      document.querySelectorAll("#categoryFilterBar .cat-pill").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      renderMatchCards();
    });
  });

  document.getElementById("hideOutdatedToggle").addEventListener("change", (e) => {
    state.hideOutdated = e.target.checked;
    renderMatchCards();
  });

  document.getElementById("toggleSpansBtn").addEventListener("click", () => {
    const box = document.getElementById("signalSpansBox");
    const hidden = box.classList.toggle("hidden");
    document.getElementById("toggleSpansBtn").textContent = hidden ? "Inspect source quotes" : "Hide source quotes";
  });

  document.getElementById("runTriageBtn").addEventListener("click", runTriage);
  document.getElementById("clearInputBtn").addEventListener("click", () => {
    state.activePresetKey = null;
    renderPresetButtons();
    document.getElementById("ticketIdInput").value = "CASE-NEW";
    document.getElementById("problemInput").value = "";
    document.getElementById("overrideComponent").value = "";
    document.getElementById("overrideVersion").value = "";
    document.getElementById("overrideResource").value = "";
    document.getElementById("overrideEnv").value = "";
  });

  document.getElementById("copyDraftBtn").addEventListener("click", () => {
    copyText(document.getElementById("draftReplyBox").value, "Draft customer reply copied");
  });

  document.getElementById("approveDraftBtn").addEventListener("click", () => {
    const text = document.getElementById("draftReplyBox").value.trim();
    submitFeedback("CUSTOMER-REPLY", "approved_reply", `Approved draft (${text.length} chars)`);
  });

  document.getElementById("escalateBtn").addEventListener("click", () => {
    const sig = state.currentBriefing?.signals?.error_signatures?.join(", ") || "Novel / unresolved pattern";
    submitFeedback("ENG-ESCALATION", "escalate_engineering", `Escalated with PB-001 checklist (${sig})`);
  });

  document.getElementById("closeModalBtn").addEventListener("click", closeCitationModal);
  document.getElementById("sourceModal").addEventListener("click", (e) => {
    if (e.target.id === "sourceModal") closeCitationModal();
  });

  document.getElementById("openAddKbModalBtn").addEventListener("click", openAddKbModal);
  document.getElementById("closeAddKbModalBtn").addEventListener("click", closeAddKbModal);
  document.getElementById("addKbModal").addEventListener("click", (e) => {
    if (e.target.id === "addKbModal") closeAddKbModal();
  });
  document.getElementById("addKbForm").addEventListener("submit", handleAddKbSubmit);

  document.getElementById("knowledgeSearchInput").addEventListener("input", (e) => {
    state.kbSearchQuery = e.target.value;
    renderKnowledge();
  });
  document.querySelectorAll("#kbRepoTabs .cat-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.kbFilterRepo = btn.dataset.repo;
      document.querySelectorAll("#kbRepoTabs .cat-pill").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      renderKnowledge();
    });
  });

  const [health, presets] = await Promise.all([
    fetchJsonWithFallback("/api/health", {}, () => window.LocalTriageEngine.getHealth()),
    fetchJsonWithFallback("/api/presets", {}, () => window.LocalTriageEngine.getPresets()),
  ]);

  updateConnectionPill(health.total_records);
  state.presets = presets;
  renderPresetButtons();
  await loadPreset("scenario_1", true);

  await Promise.all([loadCoverageMatrix(), loadKnowledge(), refreshAuditLog()]);
}

init();
