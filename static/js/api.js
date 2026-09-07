/* OrchestraFlow AI - thin fetch wrapper around the REST API.
   Every call uses a RELATIVE path so the same frontend works unmodified
   on localhost and on Render. */

const API = (() => {
  async function request(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(path, opts);
    } catch (err) {
      throw new Error("Network error - could not reach the OrchestraFlow AI server.");
    }
    let data = null;
    const text = await res.text();
    if (text) {
      try { data = JSON.parse(text); } catch (e) { data = text; }
    }
    if (!res.ok) {
      const detail = (data && data.detail) ? data.detail : `Request failed (${res.status})`;
      const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  const get = (path) => request("GET", path);
  const post = (path, body) => request("POST", path, body === undefined ? {} : body);
  const put = (path, body) => request("PUT", path, body === undefined ? {} : body);
  const patch = (path, body) => request("PATCH", path, body === undefined ? {} : body);
  const del = (path) => request("DELETE", path);

  return {
    health: () => get("/api/health"),
    dashboard: () => get("/api/dashboard"),

    projects: {
      list: () => get("/api/projects"),
      get: (id) => get(`/api/projects/${id}`),
      create: (data) => post("/api/projects", data),
      update: (id, data) => put(`/api/projects/${id}`, data),
      remove: (id) => del(`/api/projects/${id}`),
      overview: (id) => get(`/api/projects/${id}/overview`),
      healthScore: (id) => get(`/api/projects/${id}/health-score`),
      run: (id) => post(`/api/projects/${id}/run`),
      workflowStatus: (id) => get(`/api/projects/${id}/workflow-status`),
    },

    templates: {
      list: () => get("/api/templates"),
      create: (key, data) => post(`/api/projects/from-template/${key}`, data),
    },

    agents: {
      list: () => get("/api/agents"),
      run: (projectId, agentName) => post(`/api/projects/${projectId}/agents/${agentName}/run`),
      projectRuns: (projectId) => get(`/api/projects/${projectId}/agent-runs`),
      runDetail: (runId) => get(`/api/agent-runs/${runId}`),
    },

    milestones: {
      list: (projectId) => get(`/api/projects/${projectId}/milestones`),
      create: (projectId, data) => post(`/api/projects/${projectId}/milestones`, data),
      update: (id, data) => put(`/api/milestones/${id}`, data),
      remove: (id) => del(`/api/milestones/${id}`),
      accept: (id) => patch(`/api/milestones/${id}/accept`),
    },

    tasks: {
      list: (projectId) => get(`/api/projects/${projectId}/tasks`),
      create: (projectId, data) => post(`/api/projects/${projectId}/tasks`, data),
      update: (id, data) => put(`/api/tasks/${id}`, data),
      remove: (id) => del(`/api/tasks/${id}`),
      accept: (id) => patch(`/api/tasks/${id}/accept`),
      addDependency: (id, dependsOnId) => post(`/api/tasks/${id}/dependencies`, { depends_on_task_id: dependsOnId }),
      removeDependency: (id, depId) => del(`/api/tasks/${id}/dependencies/${depId}`),
    },

    dependencyGraph: (projectId) => get(`/api/projects/${projectId}/dependency-graph`),

    risks: {
      list: (projectId) => get(`/api/projects/${projectId}/risks`),
      create: (projectId, data) => post(`/api/projects/${projectId}/risks`, data),
      update: (id, data) => put(`/api/risks/${id}`, data),
      remove: (id) => del(`/api/risks/${id}`),
      accept: (id) => patch(`/api/risks/${id}/accept`),
    },

    decisions: {
      list: (projectId) => get(`/api/projects/${projectId}/decisions`),
      create: (projectId, data) => post(`/api/projects/${projectId}/decisions`, data),
    },

    assumptions: {
      list: (projectId) => get(`/api/projects/${projectId}/assumptions`),
      accept: (id) => post(`/api/assumptions/${id}/accept`),
      reject: (id) => post(`/api/assumptions/${id}/reject`),
    },

    reports: {
      list: (projectId) => get(`/api/projects/${projectId}/reports`),
      generate: (projectId, data) => post(`/api/projects/${projectId}/reports/generate`, data),
      downloadUrl: (reportId) => `/api/reports/${reportId}/download`,
    },

    ai: {
      providers: () => get("/api/ai/providers"),
      test: (provider) => post(`/api/ai/test/${provider}`),
      testAll: () => post("/api/ai/test-all"),
    },

    settings: {
      get: () => get("/api/settings"),
      updateRouting: (agentName, provider) => put("/api/settings/provider-routing", { agent_name: agentName, provider }),
    },
  };
})();
