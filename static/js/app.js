/* OrchestraFlow AI - router & app shell wiring. */

const State = { currentProjectId: null, currentProjectName: "" };

const PROJECT_ROUTES = {
  overview: viewProjectOverview, milestones: viewMilestones, tasks: viewTasks,
  dependencies: viewDependencies, timeline: viewTimeline, risks: viewRisks,
  decisions: viewDecisions, agents: viewAgents, "agent-runs": viewAgentRuns,
  documents: viewDocuments,
};

const TITLES = {
  dashboard: "Dashboard", projects: "Projects", providers: "AI Providers", settings: "Settings",
  overview: "Project Overview", milestones: "Milestones", tasks: "Tasks", dependencies: "Dependencies",
  timeline: "Timeline", risks: "Risk Register", decisions: "Decision Log", agents: "Agent Control Center",
  "agent-runs": "Agent Runs", documents: "Documents & Reports",
};

function parseRoute() {
  const hash = location.hash.replace(/^#\/?/, "");
  const parts = hash.split("/").filter(Boolean);
  if (parts[0] === "project" && parts[1]) {
    return { kind: "project", projectId: parts[1], sub: parts[2] || "overview" };
  }
  return { kind: "top", page: parts[0] || "dashboard" };
}

let _lastRoute = null;

async function renderCurrentRoute() {
  _lastRoute = parseRoute();
  await renderRoute(_lastRoute);
}

async function renderRoute(route) {
  const content = document.getElementById("content");
  updateNav(route);

  try {
    if (route.kind === "project") {
      State.currentProjectId = route.projectId;
      const fn = PROJECT_ROUTES[route.sub] || viewProjectOverview;
      document.getElementById("topbar-title").textContent = TITLES[route.sub] || "Project";
      await fn(content, route.projectId);
      try {
        const p = await API.projects.get(route.projectId);
        State.currentProjectName = p.name;
        document.getElementById("topbar-project").textContent = p.name;
        document.getElementById("topbar-project").style.display = "";
      } catch (e) { /* project may have been deleted mid-navigation */ }
    } else {
      State.currentProjectId = null;
      document.getElementById("topbar-project").style.display = "none";
      document.getElementById("topbar-title").textContent = TITLES[route.page] || "OrchestraFlow AI";
      if (route.page === "dashboard") await viewDashboard(content);
      else if (route.page === "projects") await viewProjects(content);
      else if (route.page === "providers") await viewProviders(content);
      else if (route.page === "settings") await viewSettings(content);
      else await viewDashboard(content);
    }
  } catch (err) {
    content.innerHTML = `<div class="panel" style="background:var(--danger-bg);">
      <strong>Something went wrong loading this page.</strong>
      <p class="muted">${escapeHtml(err.message || String(err))}</p>
    </div>`;
  }
}

function updateNav(route) {
  document.querySelectorAll(".nav-item[data-route]").forEach(el => el.classList.remove("active"));
  const projectGroup = document.getElementById("project-nav-group");

  if (route.kind === "project") {
    projectGroup.hidden = false;
    projectGroup.querySelectorAll(".nav-item").forEach(el => {
      el.href = `#/project/${route.projectId}/${el.dataset.route}`;
      if (el.dataset.route === route.sub) el.classList.add("active");
    });
  } else {
    projectGroup.hidden = true;
    const topEl = document.querySelector(`.nav-item[data-route="${route.page}"]`);
    if (topEl && topEl.closest(".nav-group") !== projectGroup) topEl.classList.add("active");
  }
  // close mobile sidebar after navigation
  document.getElementById("sidebar").classList.remove("open");
}

async function refreshAiPill() {
  const pill = document.getElementById("ai-status-pill");
  try {
    const providers = await API.ai.providers();
    const configured = providers.filter(p => p.configured).map(p => p.provider);
    if (configured.length) {
      pill.textContent = `AI: ${configured.join(", ")}`;
      pill.className = "ai-pill ok";
    } else {
      pill.textContent = "AI: not configured";
      pill.className = "ai-pill off";
    }
  } catch (e) {
    pill.textContent = "AI: unknown";
    pill.className = "ai-pill";
  }
}

function initShell() {
  document.getElementById("menu-toggle").onclick = () => {
    document.getElementById("sidebar").classList.toggle("open");
  };
  window.addEventListener("hashchange", renderCurrentRoute);
  refreshAiPill();
  setInterval(refreshAiPill, 30000);
}

document.addEventListener("DOMContentLoaded", () => {
  initShell();
  if (!location.hash) location.hash = "#/dashboard";
  renderCurrentRoute();
});
