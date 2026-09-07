/* OrchestraFlow AI - small reusable UI helpers (no framework). */

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function toast(message, type = "") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity 0.3s"; }, 3200);
  setTimeout(() => el.remove(), 3600);
}

function toastError(err) {
  toast(err && err.message ? err.message : "Something went wrong.", "error");
}

function badge(text, cls) {
  return `<span class="badge badge-${cls}">${escapeHtml(text).replace(/_/g, " ")}</span>`;
}

function priorityBadge(p) { return badge(p, p); }
function statusBadge(s) { return badge(s, s); }
function severityBadge(s) { return badge(s, s); }
function approvalBadge(s) { return badge(s, s); }

function aiSuggestedBadge() { return `<span class="badge badge-ai">✨ AI Suggested</span>`; }

function fmtDate(str) {
  if (!str) return "-";
  try {
    const d = new Date(str);
    if (isNaN(d.getTime())) return str;
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  } catch (e) { return str; }
}

function fmtDateTime(str) {
  if (!str) return "-";
  try {
    const d = new Date(str + (str.endsWith("Z") ? "" : "Z"));
    return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  } catch (e) { return str; }
}

function timeAgo(str) {
  if (!str) return "-";
  const then = new Date(str + (str.endsWith("Z") ? "" : "Z")).getTime();
  const diff = Math.max(0, Date.now() - then);
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

/* ---------------- Modal ---------------- */
function openModal(title, bodyHtml, { onMount, width } = {}) {
  const backdrop = document.getElementById("modal-backdrop");
  const root = document.getElementById("modal-root");
  if (width) root.style.maxWidth = width; else root.style.maxWidth = "";
  root.innerHTML = `
    <div class="modal-head">
      <h3>${escapeHtml(title)}</h3>
      <button class="icon-btn" id="modal-close-btn" style="display:inline-flex">✕</button>
    </div>
    <div id="modal-body">${bodyHtml}</div>
  `;
  backdrop.hidden = false;
  document.getElementById("modal-close-btn").onclick = closeModal;
  backdrop.onclick = (e) => { if (e.target === backdrop) closeModal(); };
  if (onMount) onMount(root);
}

function closeModal() {
  document.getElementById("modal-backdrop").hidden = true;
  document.getElementById("modal-root").innerHTML = "";
}

function confirmAction(message) {
  return new Promise((resolve) => {
    openModal("Please confirm", `
      <p style="margin:0 0 18px;color:var(--text-muted);font-size:13.5px;">${escapeHtml(message)}</p>
      <div class="form-footer">
        <button class="btn" id="confirm-cancel">Cancel</button>
        <button class="btn btn-danger" id="confirm-ok">Confirm</button>
      </div>
    `, {
      onMount: () => {
        document.getElementById("confirm-cancel").onclick = () => { closeModal(); resolve(false); };
        document.getElementById("confirm-ok").onclick = () => { closeModal(); resolve(true); };
      },
    });
  });
}

/* ---------------- Form field builder ---------------- */
function fieldInput(name, label, value = "", { type = "text", full = false, placeholder = "" } = {}) {
  return `<div class="field ${full ? "full" : ""}">
    <label for="f_${name}">${escapeHtml(label)}</label>
    <input id="f_${name}" name="${name}" type="${type}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}" />
  </div>`;
}

function fieldTextarea(name, label, value = "", { full = true, placeholder = "" } = {}) {
  return `<div class="field ${full ? "full" : ""}">
    <label for="f_${name}">${escapeHtml(label)}</label>
    <textarea id="f_${name}" name="${name}" placeholder="${escapeHtml(placeholder)}">${escapeHtml(value)}</textarea>
  </div>`;
}

function fieldSelect(name, label, options, value = "", { full = false } = {}) {
  const opts = options.map(o => {
    const v = typeof o === "string" ? o : o.value;
    const l = typeof o === "string" ? o : o.label;
    return `<option value="${escapeHtml(v)}" ${v === value ? "selected" : ""}>${escapeHtml(l)}</option>`;
  }).join("");
  return `<div class="field ${full ? "full" : ""}">
    <label for="f_${name}">${escapeHtml(label)}</label>
    <select id="f_${name}" name="${name}">${opts}</select>
  </div>`;
}

function formToObject(form) {
  const data = {};
  new FormData(form).forEach((v, k) => { data[k] = v; });
  return data;
}

/* ---------------- Empty state ---------------- */
function emptyState(emoji, text, actionHtml = "") {
  return `<div class="empty-state"><div class="emoji">${emoji}</div><div>${escapeHtml(text)}</div>${actionHtml}</div>`;
}
