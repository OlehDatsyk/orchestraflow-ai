/* OrchestraFlow AI - page view renderers. Each function takes the #content
   root element and (when relevant) a projectId, fetches data through API,
   and renders + wires up the page. No build step, no framework. */

const AGENT_META = {
  project_manager: { emoji: "🧭", label: "Project Manager" },
  planning: { emoji: "🗺️", label: "Planning" },
  task_breakdown: { emoji: "✅", label: "Task Breakdown" },
  risk: { emoji: "⚠️", label: "Risk Analyst" },
  priority: { emoji: "📌", label: "Resource & Priority" },
  quality: { emoji: "🔍", label: "Quality Reviewer" },
  documentation: { emoji: "📄", label: "Documentation" },
  architect: { emoji: "🏗️", label: "Technical Architect" },
};

function agentLabel(name) { return (AGENT_META[name] && AGENT_META[name].label) || name; }
function agentEmoji(name) { return (AGENT_META[name] && AGENT_META[name].emoji) || "🤖"; }

/* =====================================================================
   DASHBOARD
===================================================================== */
async function viewDashboard(root) {
  root.innerHTML = `<div class="loading-block">Loading dashboard...</div>`;
  const d = await API.dashboard();
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Dashboard</h1>
        <div class="sub">Live overview across all OrchestraFlow AI projects.</div>
      </div>
      <div class="actions-row">
        <a class="btn btn-primary" href="#/projects">+ New Project</a>
      </div>
    </div>

    ${!d.ai_configured ? `<div class="panel" style="border-color:#f0d38a;background:var(--warning-bg);">
      <strong>No AI provider configured.</strong> Project management features (projects, tasks, milestones, risks,
      reports) all work fully without AI. To unlock the multi-agent workflow, add at least one API key
      (OpenAI, Anthropic, or Gemini) to your <code>.env</code> file and restart the app.
    </div>` : ""}

    <div class="grid-cards">
      <div class="stat-card"><div class="stat-label">Active Projects</div><div class="stat-value">${d.active_projects}</div><div class="stat-sub">${d.total_projects} total</div></div>
      <div class="stat-card"><div class="stat-label">Tasks</div><div class="stat-value">${d.tasks}</div><div class="stat-sub">${d.completed_tasks} completed</div></div>
      <div class="stat-card"><div class="stat-label">Milestones</div><div class="stat-value">${d.milestones}</div></div>
      <div class="stat-card"><div class="stat-label">Open Risks</div><div class="stat-value">${d.open_risks}</div></div>
      <div class="stat-card"><div class="stat-label">Agent Runs</div><div class="stat-value">${d.agent_runs}</div></div>
      <div class="stat-card"><div class="stat-label">Provider Fallbacks</div><div class="stat-value">${d.provider_fallbacks}</div></div>
      <div class="stat-card"><div class="stat-label">Generated Reports</div><div class="stat-value">${d.generated_reports}</div></div>
    </div>

    <div class="panel">
      <div class="panel-title">Recent Agent Activity</div>
      ${d.recent_agent_activity.length ? `<div class="card-list">${d.recent_agent_activity.map(runActivityRow).join("")}</div>`
        : emptyState("🤖", "No agents have run yet. Create a project and run the workflow to see activity here.")}
    </div>
  `;
}

function runActivityRow(r) {
  const dotCls = r.status === "completed" ? "ok" : r.status === "failed" ? "fail" : "run";
  return `<div class="activity-item">
    <div class="activity-dot ${dotCls}"></div>
    <div>
      <div><strong>${agentEmoji(r.agent_name)} ${escapeHtml(agentLabel(r.agent_name))}</strong> &middot; ${statusBadge(r.status)}
        ${r.fallback_used ? '<span class="badge badge-ai">fallback used</span>' : ""}</div>
      <div class="muted">${escapeHtml(r.output_summary || r.error_message || "")}</div>
      <div class="muted" style="font-size:11px;margin-top:2px;">${escapeHtml(r.provider || "")} ${r.model ? "· " + escapeHtml(r.model) : ""} · ${timeAgo(r.started_at)}</div>
    </div>
  </div>`;
}

/* =====================================================================
   PROJECTS LIST
===================================================================== */
async function viewProjects(root) {
  root.innerHTML = `<div class="loading-block">Loading projects...</div>`;
  const [projects, templates] = await Promise.all([API.projects.list(), API.templates.list()]);
  root.innerHTML = `
    <div class="page-header">
      <div><h1>Projects</h1><div class="sub">${projects.length} project${projects.length === 1 ? "" : "s"}</div></div>
      <div class="actions-row">
        <button class="btn" id="btn-from-template">Use Template</button>
        <button class="btn btn-primary" id="btn-new-project">+ New Project</button>
      </div>
    </div>
    ${projects.length ? `<div class="project-grid">${projects.map(projectCard).join("")}</div>`
      : emptyState("📁", "No projects yet. Create your first project to get started.")}
  `;
  document.getElementById("btn-new-project").onclick = () => openProjectForm();
  document.getElementById("btn-from-template").onclick = () => openTemplatePicker(templates);
  root.querySelectorAll("[data-project-id]").forEach(el => {
    el.onclick = () => { location.hash = `#/project/${el.dataset.projectId}/overview`; };
  });
}

function projectCard(p) {
  return `<div class="project-card" data-project-id="${p.id}">
    <div class="pc-title">${escapeHtml(p.name)}</div>
    <div class="pc-goal">${escapeHtml(p.goal || p.description || "No goal set yet.")}</div>
    <div class="tag-row">${statusBadge(p.status)} ${priorityBadge(p.priority)} ${badge(p.project_type, "neutral")}</div>
    <div class="divider"></div>
    <div class="pc-meta">
      <span>Deadline: ${p.deadline ? fmtDate(p.deadline) : "-"}</span>
      <span>${p.progress}% done</span>
    </div>
  </div>`;
}

function projectFormFields(p = {}) {
  return `<div class="form-grid">
    ${fieldInput("name", "Project Name*", p.name || "", { full: true, placeholder: "e.g. AI-Powered Student Revision Platform" })}
    ${fieldTextarea("goal", "Project Goal", p.goal || "", { placeholder: "What does success look like?" })}
    ${fieldTextarea("description", "Description", p.description || "")}
    ${fieldSelect("project_type", "Project Type", ["Software", "Business", "Marketing", "Education", "Research", "Operations", "Custom"], p.project_type || "Software")}
    ${fieldSelect("priority", "Priority", ["low", "medium", "high", "critical"], p.priority || "medium")}
    ${fieldInput("start_date", "Start Date", p.start_date || "", { type: "date" })}
    ${fieldInput("deadline", "Deadline", p.deadline || "", { type: "date" })}
    ${fieldInput("budget", "Budget", p.budget || "", { placeholder: "e.g. $5,000 or N/A" })}
    ${fieldInput("team_size", "Team Size", p.team_size || 1, { type: "number" })}
    ${fieldInput("technology", "Technology", p.technology || "", { placeholder: "e.g. React, FastAPI, Postgres" })}
    ${fieldTextarea("constraints", "Constraints", p.constraints || "")}
    ${fieldTextarea("deliverables", "Expected Deliverables", p.deliverables || "")}
    ${fieldTextarea("additional_notes", "Additional Notes", p.additional_notes || "")}
  </div>`;
}

function openProjectForm(existing = null) {
  openModal(existing ? "Edit Project" : "New Project", `
    <form id="project-form">
      ${projectFormFields(existing || {})}
      <div class="form-footer">
        <button type="button" class="btn" id="cancel-btn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Create Project"}</button>
      </div>
    </form>
  `, {
    width: "720px",
    onMount: () => {
      document.getElementById("cancel-btn").onclick = closeModal;
      document.getElementById("project-form").onsubmit = async (e) => {
        e.preventDefault();
        const data = formToObject(e.target);
        data.team_size = parseInt(data.team_size || "1", 10) || 1;
        try {
          if (existing) {
            await API.projects.update(existing.id, data);
            toast("Project updated.", "success");
            closeModal();
            renderCurrentRoute();
          } else {
            const created = await API.projects.create(data);
            toast("Project created.", "success");
            closeModal();
            location.hash = `#/project/${created.id}/overview`;
          }
        } catch (err) { toastError(err); }
      };
    },
  });
}

function openTemplatePicker(templates) {
  openModal("Start From a Template", `
    <p class="section-sub">Templates provide a starting phase/milestone skeleton only - no fabricated content.</p>
    <div class="card-list">
      ${templates.map(t => `<div class="list-card" style="cursor:pointer" data-tpl="${t.key}">
        <div class="list-card-title">${escapeHtml(t.label)}</div>
        <div class="list-card-meta">${t.phases.join(" -> ")}</div>
      </div>`).join("")}
    </div>
  `, {
    onMount: (root) => {
      root.querySelectorAll("[data-tpl]").forEach(el => {
        el.onclick = () => {
          const key = el.dataset.tpl;
          openModal(`New Project from "${el.querySelector(".list-card-title").textContent}"`, `
            <form id="tpl-form">
              ${projectFormFields({})}
              <div class="form-footer">
                <button type="button" class="btn" id="tpl-cancel">Cancel</button>
                <button type="submit" class="btn btn-primary">Create Project</button>
              </div>
            </form>
          `, {
            width: "720px",
            onMount: () => {
              document.getElementById("tpl-cancel").onclick = closeModal;
              document.getElementById("tpl-form").onsubmit = async (e) => {
                e.preventDefault();
                const data = formToObject(e.target);
                data.team_size = parseInt(data.team_size || "1", 10) || 1;
                try {
                  const created = await API.templates.create(key, data);
                  toast("Project created from template.", "success");
                  closeModal();
                  location.hash = `#/project/${created.id}/overview`;
                } catch (err) { toastError(err); }
              };
            },
          });
        };
      });
    },
  });
}

/* =====================================================================
   PROJECT OVERVIEW
===================================================================== */
async function viewProjectOverview(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading project...</div>`;
  const [ov, assumptions, wf] = await Promise.all([
    API.projects.overview(projectId), API.assumptions.list(projectId), API.projects.workflowStatus(projectId),
  ]);
  const p = ov.project;
  const health = ov.health;
  const pendingAssumptions = assumptions.filter(a => a.status === "pending");

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>${escapeHtml(p.name)}</h1>
        <div class="sub">${escapeHtml(p.goal || "No goal set.")}</div>
      </div>
      <div class="actions-row">
        <button class="btn" id="btn-edit-project">Edit Project</button>
        <button class="btn btn-danger" id="btn-delete-project">Delete</button>
        <button class="btn btn-primary" id="btn-run-workflow" ${p.workflow_status === "running" ? "disabled" : ""}>
          ${p.workflow_status === "running" ? "Workflow Running..." : "▶ Run Full Agent Workflow"}
        </button>
      </div>
    </div>

    ${p.workflow_message ? `<div class="panel" style="padding:12px 16px;background:${p.workflow_status === 'failed' || p.workflow_status.includes('stopped') ? 'var(--warning-bg)' : 'var(--info-bg)'};">
      <strong>Workflow status: ${escapeHtml(p.workflow_status)}.</strong> ${escapeHtml(p.workflow_message)}
    </div>` : ""}

    <div class="two-col">
      <div>
        <div class="grid-cards">
          <div class="stat-card"><div class="stat-label">Status</div><div class="stat-value" style="font-size:16px">${statusBadge(p.status)}</div></div>
          <div class="stat-card"><div class="stat-label">Priority</div><div class="stat-value" style="font-size:16px">${priorityBadge(p.priority)}</div></div>
          <div class="stat-card"><div class="stat-label">Progress</div><div class="stat-value">${p.progress}%</div></div>
          <div class="stat-card"><div class="stat-label">Current Phase</div><div class="stat-value" style="font-size:15px">${escapeHtml(p.current_phase || "-")}</div></div>
        </div>

        <div class="panel">
          <div class="panel-title">Project Details</div>
          <div class="form-grid">
            <div class="field"><label>Start</label><div>${fmtDate(p.start_date)}</div></div>
            <div class="field"><label>Deadline</label><div>${fmtDate(p.deadline)}</div></div>
            <div class="field"><label>Budget</label><div>${escapeHtml(p.budget || "-")}</div></div>
            <div class="field"><label>Team Size</label><div>${p.team_size}</div></div>
            <div class="field full"><label>Description</label><div>${escapeHtml(p.description || "-")}</div></div>
            <div class="field full"><label>Constraints</label><div>${escapeHtml(p.constraints || "-")}</div></div>
            <div class="field full"><label>Technology</label><div>${escapeHtml(p.technology || "-")}</div></div>
            <div class="field full"><label>Deliverables</label><div>${escapeHtml(p.deliverables || "-")}</div></div>
          </div>
        </div>

        ${pendingAssumptions.length ? `<div class="panel">
          <div class="panel-title">⚠ Missing Information (${pendingAssumptions.length})</div>
          <div class="section-sub">Flagged by the Project Manager Agent. Use an assumption to proceed, or edit the project to fill it in.</div>
          <div class="card-list">
            ${pendingAssumptions.map(a => `<div class="list-card">
              <div class="list-card-row">
                <div>${escapeHtml(a.text)}</div>
                <div class="actions-row">
                  <button class="btn btn-sm" data-assume-accept="${a.id}">Use Assumption</button>
                  <button class="btn btn-sm btn-ghost" data-assume-reject="${a.id}">Dismiss</button>
                </div>
              </div>
            </div>`).join("")}
          </div>
        </div>` : ""}

        <div class="panel">
          <div class="panel-title">Recent Agent Activity</div>
          ${ov.recent_agent_activity.length ? `<div class="card-list">${ov.recent_agent_activity.map(runActivityRow).join("")}</div>`
            : emptyState("🤖", "No agents have run yet for this project.")}
        </div>
      </div>

      <div>
        <div class="panel">
          <div class="panel-title">Project Health</div>
          <div style="display:flex;align-items:center;gap:14px;">
            <div class="health-ring health-${health.label}">${health.score}</div>
            <div>
              <div style="font-weight:700;text-transform:capitalize;">${health.label.replace("_", " ")}</div>
              <div class="muted" style="font-size:12px;">${health.factors.completion_pct}% complete</div>
            </div>
          </div>
          <div class="divider"></div>
          <div style="font-size:12.5px;display:flex;flex-direction:column;gap:6px;">
            <div>Blocked tasks: <strong>${health.factors.blocked_tasks}</strong></div>
            <div>Overdue tasks: <strong>${health.factors.overdue_tasks}</strong></div>
            <div>Delayed milestones: <strong>${health.factors.delayed_milestones}</strong></div>
            <div>Open high-severity risks: <strong>${health.factors.open_high_risks}</strong></div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-title">Snapshot</div>
          <div style="font-size:12.5px;display:flex;flex-direction:column;gap:8px;">
            <div>Milestones: <strong>${ov.milestone_count}</strong></div>
            <div>Tasks: <strong>${ov.task_count}</strong> (${ov.completed_tasks} completed)</div>
            <div>Open risks: <strong>${ov.open_risks}</strong></div>
            <div>Ready to start: <strong>${ov.ready_tasks.length}</strong> task(s)</div>
            <div>Currently blocked: <strong>${ov.blocked_tasks.length}</strong> task(s)</div>
          </div>
        </div>
      </div>
    </div>
  `;

  document.getElementById("btn-edit-project").onclick = () => openProjectForm(p);
  document.getElementById("btn-delete-project").onclick = async () => {
    if (await confirmAction(`Delete "${p.name}" and all of its milestones, tasks, risks, and history?`)) {
      await API.projects.remove(projectId);
      toast("Project deleted.", "success");
      location.hash = "#/projects";
    }
  };
  document.getElementById("btn-run-workflow").onclick = () => startWorkflowRun(projectId);
  root.querySelectorAll("[data-assume-accept]").forEach(el => el.onclick = async () => {
    await API.assumptions.accept(el.dataset.assumeAccept); toast("Assumption accepted.", "success"); viewProjectOverview(root, projectId);
  });
  root.querySelectorAll("[data-assume-reject]").forEach(el => el.onclick = async () => {
    await API.assumptions.reject(el.dataset.assumeReject); viewProjectOverview(root, projectId);
  });

  if (p.workflow_status === "running") pollWorkflow(projectId);
}

async function startWorkflowRun(projectId) {
  try {
    await API.projects.run(projectId);
    toast("Agent workflow started.", "success");
    renderCurrentRoute();
    pollWorkflow(projectId);
  } catch (err) { toastError(err); }
}

let _workflowPollTimer = null;
function pollWorkflow(projectId) {
  if (_workflowPollTimer) clearInterval(_workflowPollTimer);
  _workflowPollTimer = setInterval(async () => {
    try {
      const status = await API.projects.workflowStatus(projectId);
      if (status.workflow_status !== "running") {
        clearInterval(_workflowPollTimer);
        _workflowPollTimer = null;
        toast(`Workflow ${status.workflow_status.replace(/_/g, " ")}.`, status.workflow_status === "completed" ? "success" : "");
        renderCurrentRoute();
      }
    } catch (e) { /* ignore transient poll errors */ }
  }, 3000);
}

/* =====================================================================
   MILESTONES
===================================================================== */
async function viewMilestones(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading milestones...</div>`;
  const milestones = await API.milestones.list(projectId);
  root.innerHTML = `
    <div class="page-header">
      <div><h1>Milestones</h1><div class="sub">${milestones.length} milestone${milestones.length === 1 ? "" : "s"}</div></div>
      <div class="actions-row"><button class="btn btn-primary" id="btn-new-milestone">+ New Milestone</button></div>
    </div>
    ${milestones.length ? `<div class="card-list">${milestones.map(milestoneCard).join("")}</div>`
      : emptyState("🏁", "No milestones yet. Add one manually or run the Planning Agent.")}
  `;
  document.getElementById("btn-new-milestone").onclick = () => openMilestoneForm(projectId);
  wireMilestoneActions(root, projectId);
}

function milestoneCard(m) {
  return `<div class="list-card" data-milestone-id="${m.id}">
    <div class="list-card-row">
      <div>
        <div class="list-card-title">${escapeHtml(m.title)} ${m.ai_generated && !m.accepted ? aiSuggestedBadge() : ""}</div>
        <div class="list-card-meta">${escapeHtml(m.phase || "No phase")} · Due ${fmtDate(m.deadline)}</div>
        ${m.description ? `<div class="muted" style="margin-top:6px;font-size:12.5px;">${escapeHtml(m.description)}</div>` : ""}
      </div>
      <div class="actions-row">
        ${statusBadge(m.status)}
        ${m.ai_generated && !m.accepted ? `<button class="btn btn-sm" data-accept-milestone="${m.id}">Accept</button>` : ""}
        <button class="btn btn-sm" data-edit-milestone="${m.id}">Edit</button>
        <button class="btn btn-sm btn-danger" data-delete-milestone="${m.id}">Delete</button>
      </div>
    </div>
  </div>`;
}

function wireMilestoneActions(root, projectId) {
  root.querySelectorAll("[data-accept-milestone]").forEach(el => el.onclick = async () => {
    await API.milestones.accept(el.dataset.acceptMilestone); viewMilestones(root, projectId);
  });
  root.querySelectorAll("[data-edit-milestone]").forEach(el => el.onclick = async () => {
    const ms = await API.milestones.list(projectId);
    const m = ms.find(x => x.id === el.dataset.editMilestone);
    openMilestoneForm(projectId, m);
  });
  root.querySelectorAll("[data-delete-milestone]").forEach(el => el.onclick = async () => {
    if (await confirmAction("Delete this milestone? Tasks assigned to it will be unassigned.")) {
      await API.milestones.remove(el.dataset.deleteMilestone);
      viewMilestones(root, projectId);
    }
  });
}

function openMilestoneForm(projectId, existing = null) {
  const m = existing || {};
  openModal(existing ? "Edit Milestone" : "New Milestone", `
    <form id="milestone-form">
      <div class="form-grid">
        ${fieldInput("title", "Title*", m.title || "", { full: true })}
        ${fieldTextarea("description", "Description", m.description || "")}
        ${fieldInput("phase", "Phase", m.phase || "")}
        ${fieldInput("deadline", "Deadline", m.deadline || "", { type: "date" })}
        ${fieldSelect("status", "Status", ["pending", "in_progress", "completed"], m.status || "pending")}
      </div>
      <div class="form-footer">
        <button type="button" class="btn" id="cancel-btn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Create Milestone"}</button>
      </div>
    </form>
  `, {
    onMount: () => {
      document.getElementById("cancel-btn").onclick = closeModal;
      document.getElementById("milestone-form").onsubmit = async (e) => {
        e.preventDefault();
        const data = formToObject(e.target);
        try {
          if (existing) await API.milestones.update(existing.id, data);
          else await API.milestones.create(projectId, data);
          toast("Milestone saved.", "success");
          closeModal();
          renderCurrentRoute();
        } catch (err) { toastError(err); }
      };
    },
  });
}

/* =====================================================================
   TASKS (Kanban)
===================================================================== */
const TASK_STATUSES = ["todo", "in_progress", "blocked", "review", "completed"];
const TASK_STATUS_LABELS = { todo: "To Do", in_progress: "In Progress", blocked: "Blocked", review: "Review", completed: "Completed" };

async function viewTasks(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading tasks...</div>`;
  const [tasks, milestones] = await Promise.all([API.tasks.list(projectId), API.milestones.list(projectId)]);
  const msMap = Object.fromEntries(milestones.map(m => [m.id, m.title]));

  root.innerHTML = `
    <div class="page-header">
      <div><h1>Tasks</h1><div class="sub">${tasks.length} task${tasks.length === 1 ? "" : "s"}</div></div>
      <div class="actions-row"><button class="btn btn-primary" id="btn-new-task">+ New Task</button></div>
    </div>
    ${tasks.length ? `<div class="kanban">
      ${TASK_STATUSES.map(st => `
        <div class="kanban-col" data-status-col="${st}">
          <div class="kanban-col-head"><span>${TASK_STATUS_LABELS[st]}</span><span>${tasks.filter(t => t.status === st).length}</span></div>
          ${tasks.filter(t => t.status === st).map(t => taskCard(t, msMap)).join("")}
        </div>`).join("")}
    </div>` : emptyState("✅", "No tasks yet. Add one manually or run the Task Breakdown Agent.")}
  `;
  document.getElementById("btn-new-task").onclick = () => openTaskForm(projectId, null, tasks, milestones);
  root.querySelectorAll("[data-task-id]").forEach(el => {
    el.onclick = async () => {
      const fresh = await API.tasks.list(projectId);
      const t = fresh.find(x => x.id === el.dataset.taskId);
      openTaskForm(projectId, t, fresh, milestones);
    };
  });
}

function taskCard(t, msMap) {
  return `<div class="kanban-card" data-task-id="${t.id}">
    <div class="kc-title">${escapeHtml(t.task_code)} ${escapeHtml(t.title)}</div>
    <div class="kc-tags">
      ${priorityBadge(t.priority)}
      ${t.ai_generated && !t.accepted ? aiSuggestedBadge() : ""}
      ${t.dependencies.length ? `<span class="badge badge-neutral">${t.dependencies.length} dep</span>` : ""}
    </div>
    <div class="muted" style="margin-top:6px;font-size:11.5px;">
      ${msMap[t.milestone_id] ? escapeHtml(msMap[t.milestone_id]) + " · " : ""}${t.estimated_hours}h${t.deadline ? " · due " + fmtDate(t.deadline) : ""}
    </div>
  </div>`;
}

function openTaskForm(projectId, existing, allTasks, milestones) {
  const t = existing || {};
  const deps = t.dependencies || [];
  const otherTasks = allTasks.filter(x => x.id !== (existing && existing.id));
  openModal(existing ? `Edit ${t.task_code}` : "New Task", `
    <form id="task-form">
      <div class="form-grid">
        ${fieldInput("title", "Title*", t.title || "", { full: true })}
        ${fieldTextarea("description", "Description", t.description || "")}
        ${fieldSelect("milestone_id", "Milestone", [{ value: "", label: "- None -" }, ...milestones.map(m => ({ value: m.id, label: m.title }))], t.milestone_id || "")}
        ${fieldInput("phase", "Phase", t.phase || "")}
        ${fieldSelect("priority", "Priority", ["low", "medium", "high", "critical"], t.priority || "medium")}
        ${fieldSelect("status", "Status", TASK_STATUSES, t.status || "todo")}
        ${fieldInput("estimated_hours", "Estimated Hours", t.estimated_hours ?? 4, { type: "number" })}
        ${fieldInput("deadline", "Deadline", t.deadline || "", { type: "date" })}
        ${fieldInput("required_skills", "Required Skills", t.required_skills || "", { placeholder: "e.g. Backend, React" })}
        ${fieldInput("suggested_owner_type", "Suggested Owner Type", t.suggested_owner_type || "", { placeholder: "e.g. Backend Engineer" })}
        ${fieldTextarea("definition_of_done", "Definition of Done", t.definition_of_done || "")}
        ${fieldTextarea("notes", "Notes", t.notes || "")}
        <div class="field full">
          <label>Depends On</label>
          <select id="f_deps" multiple size="4">
            ${otherTasks.map(o => `<option value="${o.id}" ${deps.includes(o.id) ? "selected" : ""}>${escapeHtml(o.task_code)} ${escapeHtml(o.title)}</option>`).join("")}
          </select>
        </div>
      </div>
      <div class="form-footer">
        <button type="button" class="btn" id="cancel-btn">Cancel</button>
        ${existing ? `<button type="button" class="btn btn-danger" id="delete-task-btn">Delete</button>` : ""}
        ${existing && existing.ai_generated && !existing.accepted ? `<button type="button" class="btn" id="accept-task-btn">Accept AI Suggestion</button>` : ""}
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Create Task"}</button>
      </div>
    </form>
  `, {
    width: "680px",
    onMount: () => {
      document.getElementById("cancel-btn").onclick = closeModal;
      if (existing) {
        document.getElementById("delete-task-btn").onclick = async () => {
          if (await confirmAction(`Delete task ${t.task_code}?`)) {
            await API.tasks.remove(existing.id); closeModal(); renderCurrentRoute();
          }
        };
        const acceptBtn = document.getElementById("accept-task-btn");
        if (acceptBtn) acceptBtn.onclick = async () => { await API.tasks.accept(existing.id); toast("Accepted.", "success"); closeModal(); renderCurrentRoute(); };
      }
      document.getElementById("task-form").onsubmit = async (e) => {
        e.preventDefault();
        const data = formToObject(e.target);
        data.estimated_hours = parseFloat(data.estimated_hours || "0") || 0;
        const selectedDeps = Array.from(document.getElementById("f_deps").selectedOptions).map(o => o.value);
        try {
          if (existing) {
            await API.tasks.update(existing.id, data);
            const currentDeps = new Set(deps);
            const newDeps = new Set(selectedDeps);
            for (const d of newDeps) if (!currentDeps.has(d)) await API.tasks.addDependency(existing.id, d);
            for (const d of currentDeps) if (!newDeps.has(d)) await API.tasks.removeDependency(existing.id, d);
          } else {
            data.dependencies = selectedDeps;
            await API.tasks.create(projectId, data);
          }
          toast("Task saved.", "success");
          closeModal();
          renderCurrentRoute();
        } catch (err) { toastError(err); }
      };
    },
  });
}

/* =====================================================================
   DEPENDENCIES (SVG graph)
===================================================================== */
async function viewDependencies(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading dependency graph...</div>`;
  const g = await API.dependencyGraph(projectId);
  const levels = g.parallel_groups.length ? g.parallel_groups : g.nodes.map(n => [n.id]);
  const pos = {};
  levels.forEach((group, li) => group.forEach((id, i) => { pos[id] = { x: li * 230 + 90, y: i * 74 + 50 }; }));
  const nodeMap = Object.fromEntries(g.nodes.map(n => [n.id, n]));
  const width = Math.max(600, levels.length * 230 + 120);
  const height = Math.max(300, Math.max(...levels.map(l => l.length), 1) * 74 + 60);

  const svgNodes = g.nodes.map(n => {
    const p = pos[n.id] || { x: 20, y: 20 };
    const isCritical = g.critical_path.includes(n.id);
    const fill = n.status === "completed" ? "#e6f7ef" : isCritical ? "#fdf3d8" : "#ffffff";
    const stroke = isCritical ? "#b8860b" : "#c7cbe0";
    return `<g class="graph-node" transform="translate(${p.x - 85},${p.y - 22})">
      <rect width="170" height="44" rx="8" fill="${fill}" stroke="${stroke}" />
      <text x="8" y="18" class="graph-node-label" font-weight="700">${escapeHtml((n.title || "").slice(0, 22))}</text>
      <text x="8" y="34" class="graph-node-label" fill="#656d85">${n.status} · ${n.estimated_hours}h</text>
    </g>`;
  }).join("");

  const svgEdges = g.edges.map(e => {
    const from = pos[e.to], to = pos[e.from]; // arrow points from dependency -> dependent
    if (!from || !to) return "";
    return `<line x1="${from.x + 85}" y1="${from.y}" x2="${to.x - 85}" y2="${to.y}" stroke="#9aa1b8" stroke-width="1.5" marker-end="url(#arrow)" />`;
  }).join("");

  root.innerHTML = `
    <div class="page-header">
      <div><h1>Dependencies</h1><div class="sub">Deterministic dependency-graph analysis - computed in code, not by AI.</div></div>
    </div>

    ${g.has_cycles ? `<div class="panel" style="background:var(--danger-bg);">
      <strong>⚠ Circular dependency detected.</strong> ${g.cycles.length} cycle(s) found. These should be resolved manually.
    </div>` : ""}

    <div class="grid-cards">
      <div class="stat-card"><div class="stat-label">Ready to Start</div><div class="stat-value">${g.ready_tasks.length}</div></div>
      <div class="stat-card"><div class="stat-label">Blocked</div><div class="stat-value">${g.blocked_tasks.length}</div></div>
      <div class="stat-card"><div class="stat-label">Critical Path</div><div class="stat-value">${g.critical_path.length}</div><div class="stat-sub">${g.critical_path_hours}h total</div></div>
      <div class="stat-card"><div class="stat-label">Bottlenecks</div><div class="stat-value">${g.bottlenecks.length}</div></div>
    </div>

    ${g.nodes.length ? `<div class="panel">
      <div class="panel-title">Graph (columns = execution order; gold = critical path)</div>
      <div class="graph-wrap">
        <svg width="${width}" height="${height}">
          <defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#9aa1b8" /></marker></defs>
          ${svgEdges}
          ${svgNodes}
        </svg>
      </div>
    </div>` : emptyState("🕸️", "No tasks with dependencies yet.")}
  `;
}

/* =====================================================================
   TIMELINE
===================================================================== */
async function viewTimeline(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading timeline...</div>`;
  const [project, milestones, tasks] = await Promise.all([
    API.projects.get(projectId), API.milestones.list(projectId), API.tasks.list(projectId),
  ]);
  const dated = [
    ...milestones.filter(m => m.deadline).map(m => ({ ...m, kind: "milestone" })),
    ...tasks.filter(t => t.deadline).map(t => ({ ...t, kind: "task" })),
  ];
  if (!dated.length) {
    root.innerHTML = `<div class="page-header"><h1>Timeline</h1></div>${emptyState("📅", "No dated milestones or tasks yet. Add deadlines to see the timeline.")}`;
    return;
  }
  const dates = dated.map(d => new Date(d.deadline).getTime());
  const startD = project.start_date ? new Date(project.start_date).getTime() : Math.min(...dates);
  const minD = Math.min(startD, ...dates);
  const maxD = Math.max(...dates, project.deadline ? new Date(project.deadline).getTime() : 0);
  const span = Math.max(1, maxD - minD);
  const today = Date.now();

  function barStyle(d) {
    const pct = Math.min(100, Math.max(0, ((new Date(d.deadline).getTime() - minD) / span) * 100));
    return `left:0%;width:${pct}%;`;
  }

  root.innerHTML = `
    <div class="page-header"><div><h1>Timeline</h1><div class="sub">${fmtDate(new Date(minD).toISOString())} -> ${fmtDate(new Date(maxD).toISOString())}</div></div></div>
    <div class="panel">
      <div class="timeline-wrap">
        ${dated.sort((a, b) => new Date(a.deadline) - new Date(b.deadline)).map(d => {
          const overdue = new Date(d.deadline).getTime() < today && d.status !== "completed";
          const cls = d.kind === "milestone" ? "milestone-bar" : (overdue ? "overdue" : "");
          return `<div class="timeline-row">
            <div class="timeline-label" title="${escapeHtml(d.title)}">${d.kind === "milestone" ? "🏁" : "✅"} ${escapeHtml(d.title)}</div>
            <div class="timeline-track"><div class="timeline-bar ${cls}" style="${barStyle(d)}"></div></div>
            <div style="width:110px;flex-shrink:0;font-size:11.5px;color:var(--text-muted);">${fmtDate(d.deadline)} ${overdue ? "⚠ overdue" : ""}</div>
          </div>`;
        }).join("")}
      </div>
    </div>
  `;
}

/* =====================================================================
   RISKS
===================================================================== */
async function viewRisks(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading risks...</div>`;
  const risks = await API.risks.list(projectId);
  root.innerHTML = `
    <div class="page-header">
      <div><h1>Risk Register</h1><div class="sub">${risks.length} risk${risks.length === 1 ? "" : "s"}</div></div>
      <div class="actions-row"><button class="btn btn-primary" id="btn-new-risk">+ New Risk</button></div>
    </div>
    ${risks.length ? `<div class="table-wrap"><table class="data-table">
      <thead><tr><th>Risk</th><th>Category</th><th>Probability</th><th>Impact</th><th>Severity</th><th>Status</th><th>Owner</th><th></th></tr></thead>
      <tbody>${risks.map(riskRow).join("")}</tbody>
    </table></div>` : emptyState("⚠️", "No risks recorded yet. Add one manually or run the Risk Analyst Agent.")}
  `;
  document.getElementById("btn-new-risk").onclick = () => openRiskForm(projectId);
  wireRiskActions(root, projectId);
}

function riskRow(r) {
  return `<tr data-risk-id="${r.id}">
    <td><strong>${escapeHtml(r.title)}</strong>${r.ai_generated && !r.accepted ? " " + aiSuggestedBadge() : ""}
      ${r.mitigation ? `<div class="muted" style="font-size:11.5px;margin-top:3px;">Mitigation: ${escapeHtml(r.mitigation)}</div>` : ""}</td>
    <td>${badge(r.category, "neutral")}</td>
    <td>${badge(r.probability, r.probability)}</td>
    <td>${badge(r.impact, r.impact)}</td>
    <td>${severityBadge(r.severity)}</td>
    <td>${statusBadge(r.status)}</td>
    <td>${escapeHtml(r.owner || "-")}</td>
    <td>
      <div class="actions-row">
        ${r.ai_generated && !r.accepted ? `<button class="btn btn-sm" data-accept-risk="${r.id}">Accept</button>` : ""}
        <button class="btn btn-sm" data-edit-risk="${r.id}">Edit</button>
        <button class="btn btn-sm btn-danger" data-delete-risk="${r.id}">Delete</button>
      </div>
    </td>
  </tr>`;
}

function wireRiskActions(root, projectId) {
  root.querySelectorAll("[data-accept-risk]").forEach(el => el.onclick = async () => { await API.risks.accept(el.dataset.acceptRisk); viewRisks(root, projectId); });
  root.querySelectorAll("[data-edit-risk]").forEach(el => el.onclick = async () => {
    const list = await API.risks.list(projectId);
    openRiskForm(projectId, list.find(x => x.id === el.dataset.editRisk));
  });
  root.querySelectorAll("[data-delete-risk]").forEach(el => el.onclick = async () => {
    if (await confirmAction("Delete this risk?")) { await API.risks.remove(el.dataset.deleteRisk); viewRisks(root, projectId); }
  });
}

function openRiskForm(projectId, existing = null) {
  const r = existing || {};
  openModal(existing ? "Edit Risk" : "New Risk", `
    <form id="risk-form">
      <div class="form-grid">
        ${fieldInput("title", "Risk*", r.title || "", { full: true, placeholder: "Short description of the risk" })}
        ${fieldSelect("category", "Category", ["technical", "timeline", "resource", "budget", "dependency", "security", "scope"], r.category || "technical")}
        ${fieldSelect("probability", "Probability", ["low", "medium", "high"], r.probability || "medium")}
        ${fieldSelect("impact", "Impact", ["low", "medium", "high"], r.impact || "medium")}
        ${fieldSelect("severity", "Severity", ["low", "medium", "high", "critical"], r.severity || "medium")}
        ${fieldSelect("status", "Status", ["open", "mitigated", "closed"], r.status || "open")}
        ${fieldInput("owner", "Owner", r.owner || "unassigned")}
        ${fieldTextarea("trigger", "Trigger", r.trigger || "", { placeholder: "What would cause this risk to occur?" })}
        ${fieldTextarea("mitigation", "Mitigation", r.mitigation || "", { placeholder: "Proactive step to reduce likelihood" })}
        ${fieldTextarea("contingency", "Contingency", r.contingency || "", { placeholder: "What to do if it happens anyway" })}
      </div>
      <div class="form-footer">
        <button type="button" class="btn" id="cancel-btn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Create Risk"}</button>
      </div>
    </form>
  `, {
    width: "680px",
    onMount: () => {
      document.getElementById("cancel-btn").onclick = closeModal;
      document.getElementById("risk-form").onsubmit = async (e) => {
        e.preventDefault();
        const data = formToObject(e.target);
        try {
          if (existing) await API.risks.update(existing.id, data);
          else await API.risks.create(projectId, data);
          toast("Risk saved.", "success");
          closeModal();
          renderCurrentRoute();
        } catch (err) { toastError(err); }
      };
    },
  });
}

/* =====================================================================
   DECISION LOG
===================================================================== */
async function viewDecisions(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading decision log...</div>`;
  const decisions = await API.decisions.list(projectId);
  root.innerHTML = `
    <div class="page-header">
      <div><h1>Decision Log</h1><div class="sub">${decisions.length} decision${decisions.length === 1 ? "" : "s"} recorded</div></div>
      <div class="actions-row"><button class="btn btn-primary" id="btn-new-decision">+ Log Decision</button></div>
    </div>
    ${decisions.length ? `<div class="card-list">${decisions.map(d => `
      <div class="list-card">
        <div class="list-card-row">
          <div>
            <div class="list-card-title">${escapeHtml(d.decision)}</div>
            <div class="list-card-meta">${escapeHtml(d.reason || "No reason given")}</div>
            ${d.alternatives ? `<div class="muted" style="font-size:11.5px;margin-top:4px;">Alternatives: ${escapeHtml(d.alternatives)}</div>` : ""}
            ${d.impact ? `<div class="muted" style="font-size:11.5px;">Impact: ${escapeHtml(d.impact)}</div>` : ""}
          </div>
          <div style="text-align:right;">
            <div class="badge badge-neutral">${escapeHtml(d.actor)}</div>
            <div class="muted" style="font-size:11px;margin-top:4px;">${fmtDateTime(d.created_at)}</div>
          </div>
        </div>
      </div>`).join("")}</div>` : emptyState("🧾", "No decisions logged yet.")}
  `;
  document.getElementById("btn-new-decision").onclick = () => {
    openModal("Log a Decision", `
      <form id="decision-form">
        <div class="form-grid">
          ${fieldTextarea("decision", "Decision*", "", { full: true })}
          ${fieldTextarea("reason", "Reason", "")}
          ${fieldInput("alternatives", "Alternatives Considered", "")}
          ${fieldInput("impact", "Impact", "")}
        </div>
        <div class="form-footer">
          <button type="button" class="btn" id="cancel-btn">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Decision</button>
        </div>
      </form>
    `, { onMount: () => {
      document.getElementById("cancel-btn").onclick = closeModal;
      document.getElementById("decision-form").onsubmit = async (e) => {
        e.preventDefault();
        const data = formToObject(e.target); data.actor = "user";
        await API.decisions.create(projectId, data);
        toast("Decision logged.", "success");
        closeModal(); renderCurrentRoute();
      };
    }});
  };
}

/* =====================================================================
   AGENT CONTROL CENTER
===================================================================== */
async function viewAgents(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading agents...</div>`;
  const [agents, project] = await Promise.all([API.agents.list(), API.projects.get(projectId)]);
  root.innerHTML = `
    <div class="page-header">
      <div><h1>Agent Control Center</h1><div class="sub">Each agent is a genuinely separate, independently executed AI role.</div></div>
      <div class="actions-row">
        <button class="btn btn-primary" id="btn-run-all" ${project.workflow_status === "running" ? "disabled" : ""}>
          ${project.workflow_status === "running" ? "Workflow Running..." : "▶ Run Full Workflow"}
        </button>
      </div>
    </div>
    <div class="agent-grid">${agents.map(a => agentCard(a)).join("")}</div>
  `;
  document.getElementById("btn-run-all").onclick = () => startWorkflowRun(projectId);
  root.querySelectorAll("[data-run-agent]").forEach(el => el.onclick = async () => {
    el.disabled = true; el.textContent = "Running...";
    try {
      const result = await API.agents.run(projectId, el.dataset.runAgent);
      toast(result.summary, "success");
    } catch (err) { toastError(err); }
    viewAgents(root, projectId);
  });
  root.querySelectorAll("[data-view-output]").forEach(el => el.onclick = async () => {
    const detail = await API.agents.runDetail(el.dataset.viewOutput);
    openModal(`${agentLabel(detail.agent_name)} - Output`, `
      <div style="font-size:12px;color:var(--text-muted);margin-bottom:10px;">
        Provider: <strong>${escapeHtml(detail.provider || "-")}</strong> · Model: ${escapeHtml(detail.model || "-")}
        ${detail.fallback_used ? ' · <span class="badge badge-ai">fallback used</span>' : ""}
      </div>
      <div class="markdown-preview">${escapeHtml(JSON.stringify(detail.output, null, 2))}</div>
    `, { width: "680px" });
  });
  root.querySelectorAll("[data-configure-provider]").forEach(el => el.onchange = async () => {
    await API.settings.updateRouting(el.dataset.configureProvider, el.value);
    toast("Provider routing updated.", "success");
  });

  if (project.workflow_status === "running") pollWorkflow(projectId);
}

function agentCard(a) {
  const lr = a.last_run;
  return `<div class="agent-card">
    <div class="ac-head">
      <div><span style="font-size:20px;">${agentEmoji(a.name)}</span> <span class="ac-name">${escapeHtml(a.display_name)}</span></div>
      ${lr ? statusBadge(lr.status) : `<span class="badge badge-neutral">never run</span>`}
    </div>
    <div class="ac-desc">${escapeHtml(a.responsibility)}</div>
    <div class="ac-meta">
      ${lr ? `Last run: ${timeAgo(lr.started_at)} via ${escapeHtml(lr.provider || "-")} (${lr.duration_ms}ms)${lr.fallback_used ? " · fallback used" : ""}` : "No runs yet."}
    </div>
    <div class="field" style="margin-bottom:10px;">
      <label>Provider Routing</label>
      <select class="pill-select" data-configure-provider="${a.name}">
        ${["auto", "openai", "anthropic", "gemini"].map(p => `<option value="${p}" ${a.configured_provider === p ? "selected" : ""}>${p}</option>`).join("")}
      </select>
    </div>
    <div class="ac-actions">
      <button class="btn btn-sm btn-primary" data-run-agent="${a.name}">Run</button>
      ${lr ? `<button class="btn btn-sm" data-view-output="${lr.id}">View Output</button>` : ""}
    </div>
  </div>`;
}

/* =====================================================================
   AGENT RUNS LOG
===================================================================== */
async function viewAgentRuns(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading agent run history...</div>`;
  const runs = await API.agents.projectRuns(projectId);
  root.innerHTML = `
    <div class="page-header"><div><h1>Agent Runs</h1><div class="sub">${runs.length} execution${runs.length === 1 ? "" : "s"} recorded</div></div></div>
    ${runs.length ? `<div class="table-wrap"><table class="data-table">
      <thead><tr><th>Agent</th><th>Status</th><th>Provider</th><th>Model</th><th>Fallback</th><th>Duration</th><th>Started</th><th></th></tr></thead>
      <tbody>${runs.map(r => `<tr>
        <td>${agentEmoji(r.agent_name)} ${escapeHtml(agentLabel(r.agent_name))}</td>
        <td>${statusBadge(r.status)}</td>
        <td>${escapeHtml(r.provider || "-")}</td>
        <td>${escapeHtml(r.model || "-")}</td>
        <td>${r.fallback_used ? "Yes" : "No"}</td>
        <td>${r.duration_ms}ms</td>
        <td>${fmtDateTime(r.started_at)}</td>
        <td><button class="btn btn-sm" data-view-run="${r.id}">View</button></td>
      </tr>`).join("")}</tbody>
    </table></div>` : emptyState("🗂️", "No agent runs yet.")}
  `;
  root.querySelectorAll("[data-view-run]").forEach(el => el.onclick = async () => {
    const detail = await API.agents.runDetail(el.dataset.viewRun);
    openModal(`${agentLabel(detail.agent_name)} Run`, `
      <div style="font-size:12px;color:var(--text-muted);margin-bottom:10px;">
        ${statusBadge(detail.status)} · ${escapeHtml(detail.provider || "-")} / ${escapeHtml(detail.model || "-")}
        ${detail.fallback_used ? ' · <span class="badge badge-ai">fallback used</span>' : ""}
      </div>
      ${detail.error_message ? `<p style="color:var(--danger);font-size:12.5px;">${escapeHtml(detail.error_message)}</p>` : ""}
      <div class="markdown-preview">${escapeHtml(JSON.stringify(detail.output, null, 2))}</div>
    `, { width: "680px" });
  });
}

/* =====================================================================
   DOCUMENTS / REPORTS
===================================================================== */
const REPORT_TYPES = [
  { value: "project_plan", label: "Project Plan" },
  { value: "task_list", label: "Task List" },
  { value: "risk_register", label: "Risk Register" },
  { value: "status_report", label: "Status Report" },
  { value: "executive_summary", label: "Executive Summary" },
  { value: "project_charter", label: "Project Charter" },
  { value: "quality_review", label: "Quality/Agent Review" },
  { value: "documentation", label: "Full AI Documentation" },
];

async function viewDocuments(root, projectId) {
  root.innerHTML = `<div class="loading-block">Loading documents...</div>`;
  const reports = await API.reports.list(projectId);
  root.innerHTML = `
    <div class="page-header">
      <div><h1>Documents & Reports</h1><div class="sub">Exportable reports - work with or without AI configured.</div></div>
      <div class="actions-row"><button class="btn btn-primary" id="btn-generate-report">+ Generate Report</button></div>
    </div>
    ${reports.length ? `<div class="card-list">${reports.map(r => `
      <div class="list-card">
        <div class="list-card-row">
          <div>
            <div class="list-card-title">${escapeHtml(r.title)}</div>
            <div class="list-card-meta">${escapeHtml(r.report_type)} · ${r.format} · ${fmtDateTime(r.created_at)}</div>
          </div>
          <div class="actions-row">
            <button class="btn btn-sm" data-preview="${r.id}">Preview</button>
            <a class="btn btn-sm" href="${API.reports.downloadUrl(r.id)}" target="_blank">Download</a>
          </div>
        </div>
      </div>`).join("")}</div>` : emptyState("📄", "No reports generated yet.")}
  `;
  document.getElementById("btn-generate-report").onclick = () => {
    openModal("Generate Report", `
      <form id="report-form">
        <div class="form-grid">
          ${fieldSelect("report_type", "Report Type", REPORT_TYPES, "project_plan", { full: true })}
          ${fieldSelect("format", "Format", ["markdown", "html", "txt", "json"], "markdown")}
        </div>
        <div class="form-footer">
          <button type="button" class="btn" id="cancel-btn">Cancel</button>
          <button type="submit" class="btn btn-primary">Generate</button>
        </div>
      </form>
    `, { onMount: () => {
      document.getElementById("cancel-btn").onclick = closeModal;
      document.getElementById("report-form").onsubmit = async (e) => {
        e.preventDefault();
        const data = formToObject(e.target);
        try {
          await API.reports.generate(projectId, data);
          toast("Report generated.", "success");
          closeModal(); renderCurrentRoute();
        } catch (err) { toastError(err); }
      };
    }});
  };
  const reportsForPreview = reports;
  root.querySelectorAll("[data-preview]").forEach(el => el.onclick = () => {
    const r = reportsForPreview.find(x => x.id === el.dataset.preview);
    openModal(r.title, `<div class="markdown-preview">${escapeHtml(r.content)}</div>`, { width: "760px" });
  });
}

/* =====================================================================
   AI PROVIDERS
===================================================================== */
async function viewProviders(root) {
  root.innerHTML = `<div class="loading-block">Checking AI providers...</div>`;
  const providers = await API.ai.providers();
  root.innerHTML = `
    <div class="page-header">
      <div><h1>AI Providers</h1><div class="sub">API keys are never displayed. Test connectivity below.</div></div>
      <div class="actions-row"><button class="btn btn-primary" id="btn-test-all">Test All</button></div>
    </div>
    <div class="agent-grid" id="provider-cards">${providers.map(providerCard).join("")}</div>
  `;
  document.getElementById("btn-test-all").onclick = async () => {
    document.getElementById("btn-test-all").disabled = true;
    const results = await API.ai.testAll();
    renderProviderResults(results);
    document.getElementById("btn-test-all").disabled = false;
  };
  root.querySelectorAll("[data-test-provider]").forEach(el => el.onclick = async () => {
    el.disabled = true; el.textContent = "Testing...";
    try {
      const result = await API.ai.test(el.dataset.testProvider);
      renderProviderResults([result]);
    } catch (err) { toastError(err); }
  });
}

function providerCard(p) {
  const name = { openai: "OpenAI", anthropic: "Anthropic Claude", gemini: "Google Gemini" }[p.provider];
  return `<div class="agent-card" id="provider-card-${p.provider}">
    <div class="ac-head">
      <div class="ac-name">${name}</div>
      ${p.configured ? `<span class="badge badge-completed">Configured</span>` : `<span class="badge badge-neutral">Not Configured</span>`}
    </div>
    <div class="ac-meta">Model: <span class="mono">${escapeHtml(p.model)}</span></div>
    <div class="ac-meta" id="provider-status-${p.provider}">Availability: unknown - click Test</div>
    <div class="ac-actions">
      <button class="btn btn-sm" data-test-provider="${p.provider}" ${p.configured ? "" : "disabled"}>Test ${name}</button>
    </div>
  </div>`;
}

function renderProviderResults(results) {
  results.forEach(r => {
    const el = document.getElementById(`provider-status-${r.provider}`);
    if (!el) return;
    if (r.available) {
      el.innerHTML = `<span style="color:var(--success);font-weight:700;">Available</span> · ${r.latency_ms}ms`;
    } else {
      el.innerHTML = `<span style="color:var(--danger);font-weight:700;">Error</span>: ${escapeHtml(r.error || "unavailable")}`;
    }
    const btn = document.querySelector(`[data-test-provider="${r.provider}"]`);
    if (btn) { btn.disabled = !r.configured; btn.textContent = `Test ${r.provider}`; }
  });
}

/* =====================================================================
   SETTINGS
===================================================================== */
async function viewSettings(root) {
  root.innerHTML = `<div class="loading-block">Loading settings...</div>`;
  const s = await API.settings.get();
  root.innerHTML = `
    <div class="page-header"><div><h1>Settings</h1><div class="sub">Provider routing & safety limits.</div></div></div>

    <div class="panel">
      <div class="panel-title">Default Fallback Chain</div>
      <div class="section-sub">Configured via environment variables. Per-agent overrides below take priority.</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <span class="badge badge-neutral">1. ${s.default_chain.primary}</span>
        <span class="badge badge-neutral">2. ${s.default_chain.fallback}</span>
        <span class="badge badge-neutral">3. ${s.default_chain.secondary_fallback}</span>
      </div>
    </div>

    <div class="panel">
      <div class="panel-title">Per-Agent Provider Routing</div>
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>Agent</th><th>Provider</th></tr></thead>
        <tbody>${Object.entries(s.provider_routing).map(([agent, provider]) => `<tr>
          <td>${agentEmoji(agent)} ${escapeHtml(agentLabel(agent))}</td>
          <td><select class="pill-select" data-route-agent="${agent}">
            ${["auto", "openai", "anthropic", "gemini"].map(p => `<option value="${p}" ${provider === p ? "selected" : ""}>${p}</option>`).join("")}
          </select></td>
        </tr>`).join("")}</tbody>
      </table></div>
    </div>

    <div class="panel">
      <div class="panel-title">Safety Limits</div>
      <div class="grid-cards">
        <div class="stat-card"><div class="stat-label">Max Agent Iterations</div><div class="stat-value">${s.limits.max_agent_iterations}</div></div>
        <div class="stat-card"><div class="stat-label">Max Agent Retries</div><div class="stat-value">${s.limits.max_agent_retries}</div></div>
        <div class="stat-card"><div class="stat-label">Max Revisions</div><div class="stat-value">${s.limits.max_revisions}</div></div>
        <div class="stat-card"><div class="stat-label">Max Tasks / Project</div><div class="stat-value">${s.limits.max_project_tasks}</div></div>
      </div>
      <div class="section-sub">Set via environment variables (MAX_AGENT_ITERATIONS, MAX_AGENT_RETRIES, MAX_REVISIONS, MAX_PROJECT_TASKS). Restart the app to apply changes.</div>
    </div>
  `;
  root.querySelectorAll("[data-route-agent]").forEach(el => el.onchange = async () => {
    await API.settings.updateRouting(el.dataset.routeAgent, el.value);
    toast("Provider routing updated.", "success");
  });
}
