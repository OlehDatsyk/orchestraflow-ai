"""
OrchestraFlow AI - Automated Test Suite
==========================================
Covers: health, project/milestone/task/risk CRUD, circular dependency
detection, report generation without AI keys, provider fallback, and a
full mocked multi-agent orchestration run including the revision loop and
its safety limit.
"""
import json
import pytest
from fastapi.testclient import TestClient

import app as app_module
from core.database import SessionLocal
from core import models

client = TestClient(app_module.app)


# =====================================================================
# Core API / health
# =====================================================================

def test_health_endpoint():
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "healthy"
    assert data["application"] == "OrchestraFlow AI"


def test_index_serves_frontend():
    r = client.get("/")
    assert r.status_code == 200
    assert "OrchestraFlow AI" in r.text


def test_app_starts_without_ai_keys():
    """Section 52: core app must function with zero AI keys configured."""
    from core.config import settings
    assert settings.configured_providers == []
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    assert r.json()["ai_configured"] is False


# =====================================================================
# Project / Milestone / Task / Risk / Decision CRUD
# =====================================================================

@pytest.fixture()
def project():
    r = client.post("/api/projects", json={
        "name": "Expense Tracker MVP", "goal": "Ship an AI expense tracker MVP in 6 weeks.",
        "project_type": "Software", "team_size": 3, "deadline": "2099-01-01",
    })
    assert r.status_code == 200
    return r.json()


def test_project_crud(project):
    pid = project["id"]
    r = client.get(f"/api/projects/{pid}")
    assert r.status_code == 200 and r.json()["name"] == "Expense Tracker MVP"

    r = client.put(f"/api/projects/{pid}", json={"description": "updated desc"})
    assert r.status_code == 200 and r.json()["description"] == "updated desc"

    r = client.get("/api/projects")
    assert any(p["id"] == pid for p in r.json())

    r = client.delete(f"/api/projects/{pid}")
    assert r.status_code == 200
    assert client.get(f"/api/projects/{pid}").status_code == 404


def test_milestone_crud(project):
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/milestones", json={"title": "Discovery Done", "phase": "Discovery"})
    assert r.status_code == 200
    mid = r.json()["id"]

    r = client.put(f"/api/milestones/{mid}", json={"status": "in_progress"})
    assert r.status_code == 200 and r.json()["status"] == "in_progress"

    r = client.get(f"/api/projects/{pid}/milestones")
    assert len(r.json()) == 1

    r = client.delete(f"/api/milestones/{mid}")
    assert r.status_code == 200


def test_task_crud_and_dependencies(project):
    pid = project["id"]
    t1 = client.post(f"/api/projects/{pid}/tasks", json={"title": "Task A", "estimated_hours": 5}).json()
    t2 = client.post(f"/api/projects/{pid}/tasks", json={
        "title": "Task B", "estimated_hours": 3, "dependencies": [t1["id"]],
    }).json()
    assert t2["dependencies"] == [t1["id"]]

    r = client.put(f"/api/tasks/{t1['id']}", json={"status": "completed"})
    assert r.status_code == 200 and r.json()["status"] == "completed"

    r = client.get(f"/api/projects/{pid}/tasks")
    assert len(r.json()) == 2

    r = client.delete(f"/api/tasks/{t2['id']}")
    assert r.status_code == 200


def test_circular_dependency_detection(project):
    """Section 28/64: dependency cycles must be rejected deterministically."""
    pid = project["id"]
    t1 = client.post(f"/api/projects/{pid}/tasks", json={"title": "Task X"}).json()
    t2 = client.post(f"/api/projects/{pid}/tasks", json={"title": "Task Y", "dependencies": [t1["id"]]}).json()

    # Y depends on X already. Now try to make X depend on Y -> cycle.
    r = client.post(f"/api/tasks/{t1['id']}/dependencies", json={"depends_on_task_id": t2["id"]})
    assert r.status_code == 400
    assert "circular" in r.json()["detail"].lower()

    # self-dependency should also be rejected
    r = client.post(f"/api/tasks/{t1['id']}/dependencies", json={"depends_on_task_id": t1["id"]})
    assert r.status_code == 400


def test_dependency_graph_endpoint(project):
    pid = project["id"]
    t1 = client.post(f"/api/projects/{pid}/tasks", json={"title": "Setup repo", "estimated_hours": 2}).json()
    t2 = client.post(f"/api/projects/{pid}/tasks", json={
        "title": "Build API", "estimated_hours": 8, "dependencies": [t1["id"]],
    }).json()
    r = client.get(f"/api/projects/{pid}/dependency-graph")
    data = r.json()
    assert data["has_cycles"] is False
    assert t1["id"] in data["ready_tasks"]
    assert t2["id"] in data["blocked_tasks"]
    assert data["critical_path_hours"] == 10.0


def test_risk_crud(project):
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/risks", json={"title": "Scope creep", "category": "scope"})
    assert r.status_code == 200
    rid = r.json()["id"]
    r = client.put(f"/api/risks/{rid}", json={"status": "mitigated"})
    assert r.status_code == 200 and r.json()["status"] == "mitigated"
    assert len(client.get(f"/api/projects/{pid}/risks").json()) == 1


def test_decision_log(project):
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/decisions", json={"decision": "Use SQLite for MVP", "reason": "Simplicity"})
    assert r.status_code == 200
    assert len(client.get(f"/api/projects/{pid}/decisions").json()) == 1


def test_health_score_and_dashboard(project):
    pid = project["id"]
    r = client.get(f"/api/projects/{pid}/health-score")
    assert r.status_code == 200
    assert 0 <= r.json()["score"] <= 100

    r = client.get("/api/dashboard")
    assert r.status_code == 200


# =====================================================================
# Reports (deterministic - no AI required)
# =====================================================================

def test_report_generation_without_ai(project):
    pid = project["id"]
    client.post(f"/api/projects/{pid}/tasks", json={"title": "Task A"})
    r = client.post(f"/api/projects/{pid}/reports/generate", json={"report_type": "task_list", "format": "markdown"})
    assert r.status_code == 200
    assert "Task A" in r.json()["content"]

    r = client.post(f"/api/projects/{pid}/reports/generate", json={"report_type": "risk_register", "format": "html"})
    assert r.status_code == 200 and "<html" in r.json()["content"]

    rid = r.json()["id"]
    dl = client.get(f"/api/reports/{rid}/download")
    assert dl.status_code == 200


def test_run_endpoints_require_ai_keys(project):
    """Section 47/52: clear, non-crashing error when no provider is configured."""
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/run")
    assert r.status_code == 400
    assert "AI provider" in r.json()["detail"]

    r = client.post(f"/api/projects/{pid}/agents/planning/run")
    assert r.status_code == 400


# =====================================================================
# Provider fallback (Section 18/66)
# =====================================================================

def test_provider_fallback_chain(monkeypatch):
    from providers import router as router_mod
    from providers.base import AIProvider, ProviderError, ErrorCategory
    from core.schemas import ProjectManagerOutput

    class FailingProvider(AIProvider):
        name = "openai"
        def _call(self, system_prompt, user_prompt, max_tokens):
            raise ProviderError("Invalid API key", ErrorCategory.INVALID_KEY)

    class WorkingProvider(AIProvider):
        name = "anthropic"
        def _call(self, system_prompt, user_prompt, max_tokens):
            return json.dumps({
                "project_summary": "A concise summary.", "objectives": ["Ship MVP"],
                "missing_information": [], "required_agents": [], "initial_priorities": [],
            })

    def fake_get_provider_instance(name):
        return {"openai": FailingProvider(api_key="bad", model="gpt-4o-mini"),
                "anthropic": WorkingProvider(api_key="good", model="claude-3-5-sonnet-20241022")}.get(name)

    monkeypatch.setattr(router_mod, "get_provider_instance", fake_get_provider_instance)
    monkeypatch.setattr(router_mod, "default_chain", lambda: ["openai", "anthropic", "gemini"])

    db = SessionLocal()
    try:
        result = router_mod.run_with_fallback(db, "project_manager", "system", "user", ProjectManagerOutput)
    finally:
        db.close()

    assert result.success is True
    assert result.provider_used == "anthropic"
    assert result.fallback_used is True
    assert any(a["error_category"] == ErrorCategory.INVALID_KEY for a in result.attempts if not a.get("success"))


def test_structured_output_retry_then_fail(monkeypatch):
    """A provider returning unparsable JSON must raise StructuredOutputError,
    which the router treats as retryable then falls through cleanly (no crash)."""
    from providers import router as router_mod
    from providers.base import AIProvider
    from core.schemas import ProjectManagerOutput

    class BrokenProvider(AIProvider):
        name = "openai"
        def _call(self, system_prompt, user_prompt, max_tokens):
            return "this is not json at all"

    monkeypatch.setattr(router_mod, "get_provider_instance", lambda name: BrokenProvider(api_key="x", model="m") if name == "openai" else None)
    monkeypatch.setattr(router_mod, "default_chain", lambda: ["openai"])

    db = SessionLocal()
    try:
        result = router_mod.run_with_fallback(db, "project_manager", "system", "user", ProjectManagerOutput)
    finally:
        db.close()
    assert result.success is False
    assert result.error_category == "malformed_output"


# =====================================================================
# Full multi-agent orchestration (mocked agent calls)
# =====================================================================

def _make_fake_agent_runner(quality_sequence):
    """Builds a fake replacement for agents.base.run_with_fallback that
    returns deterministic, schema-valid output per agent so we can test
    the ORCHESTRATION LOGIC (ordering, persistence, revision loop) without
    making real network calls."""
    from providers.router import AgentCallResult
    state = {"quality_calls": 0}

    def fake(db, agent_name, system_prompt, user_prompt, schema, max_tokens=2000):
        result = AgentCallResult()
        result.success = True
        result.provider_used = "openai"
        result.model_used = "gpt-4o-mini"
        result.fallback_used = False

        if agent_name == "project_manager":
            result.output = schema(project_summary="Summary", objectives=["Ship MVP"],
                                     missing_information=["No target audience specified."],
                                     required_agents=["planning", "task_breakdown"], initial_priorities=["Speed"])
        elif agent_name == "planning":
            result.output = schema(phases=[{"name": "Discovery", "description": "", "order": 0}],
                                     milestones=[{"title": "M1", "description": "", "phase": "Discovery", "deadline": "", "order": 0}],
                                     timeline_notes="notes")
        elif agent_name == "task_breakdown":
            result.output = schema(tasks=[
                {"id": "TASK-001", "title": "Task A", "description": "", "phase": "Discovery", "milestone_title": "M1",
                 "priority": "high", "dependencies": [], "estimated_hours": 5, "required_skills": ["backend"],
                 "suggested_owner_type": "Engineer", "definition_of_done": "done"},
                {"id": "TASK-002", "title": "Task B", "description": "", "phase": "Discovery", "milestone_title": "M1",
                 "priority": "medium", "dependencies": ["TASK-001"], "estimated_hours": 3, "required_skills": [],
                 "suggested_owner_type": "", "definition_of_done": ""},
            ])
        elif agent_name == "risk":
            result.output = schema(risks=[{"risk": "Scope creep", "category": "scope", "probability": "medium",
                                             "impact": "medium", "severity": "medium", "trigger": "", "mitigation": "", "contingency": ""}])
        elif agent_name == "priority":
            result.output = schema(summary="ok", resource_notes=[], recommended_focus=["Focus on Task A"])
        elif agent_name == "quality":
            state["quality_calls"] += 1
            idx = min(state["quality_calls"] - 1, len(quality_sequence) - 1)
            status = quality_sequence[idx]
            problems = [] if status == "approved" else [{"issue": "Missing testing tasks", "severity": "high", "area": "testing"}]
            result.output = schema(strengths=["Clear objectives"], problems=problems,
                                     recommendations=["Add testing tasks"], approval_status=status, summary="review")
        elif agent_name == "documentation":
            result.output = schema(project_summary="s", project_charter="c", milestone_summary="m", task_summary="t",
                                     risk_register_summary="r", status_report="sr", executive_summary="e", handover_notes="h")
        elif agent_name == "architect":
            result.output = schema(technology_stack=["FastAPI"], architecture_overview="overview", services=["api"],
                                     database="sqlite", apis=["/api"], deployment="render", security=["auth"],
                                     testing_strategy="pytest", dependencies=["fastapi"])
        else:
            result.success = False
            result.error_category = "unknown"
        return result

    return fake


def test_full_orchestration_happy_path(project, monkeypatch):
    import agents.base as agents_base
    import orchestrator as orch

    monkeypatch.setattr(agents_base, "run_with_fallback", _make_fake_agent_runner(["approved"]))

    pid = project["id"]
    orch.run_full_workflow(pid)

    db = SessionLocal()
    try:
        p = db.query(models.Project).filter_by(id=pid).first()
        assert p.workflow_status == "completed"
        milestones = db.query(models.Milestone).filter_by(project_id=pid).all()
        tasks = db.query(models.Task).filter_by(project_id=pid).all()
        risks = db.query(models.Risk).filter_by(project_id=pid).all()
        runs = db.query(models.AgentRun).filter_by(project_id=pid).all()
        reports = db.query(models.Report).filter_by(project_id=pid).all()
        assert len(milestones) == 1
        assert len(tasks) == 2
        assert len(risks) == 1
        # every agent ran as its own independent, tracked execution
        agent_names_run = {r.agent_name for r in runs}
        assert {"project_manager", "planning", "task_breakdown", "risk", "priority", "quality", "documentation"} <= agent_names_run
        assert len(reports) >= 1
        # dependency between the two generated tasks was preserved
        dep = db.query(models.TaskDependency).filter_by(project_id=pid).first()
        assert dep is not None
    finally:
        db.close()


def test_revision_loop_and_limit(project, monkeypatch):
    """Quality Reviewer always requests revision -> workflow must stop
    cleanly once MAX_REVISIONS is reached, never loop forever."""
    import agents.base as agents_base
    import orchestrator as orch
    from core.config import settings

    monkeypatch.setattr(agents_base, "run_with_fallback",
                          _make_fake_agent_runner(["needs_revision"] * 10))

    pid = project["id"]
    orch.run_full_workflow(pid)

    db = SessionLocal()
    try:
        p = db.query(models.Project).filter_by(id=pid).first()
        assert p.workflow_status == "stopped_max_revisions"
        assert "maximum revision limit" in p.workflow_message
        assert p.revisions_used == settings.MAX_REVISIONS
        quality_runs = db.query(models.AgentRun).filter_by(project_id=pid, agent_name="quality").count()
        assert quality_runs == settings.MAX_REVISIONS + 1
    finally:
        db.close()


def test_revision_loop_recovers(project, monkeypatch):
    """First pass needs revision, second pass approved -> should complete,
    not exhaust the revision limit."""
    import agents.base as agents_base
    import orchestrator as orch

    monkeypatch.setattr(agents_base, "run_with_fallback",
                          _make_fake_agent_runner(["needs_revision", "approved"]))

    pid = project["id"]
    orch.run_full_workflow(pid)

    db = SessionLocal()
    try:
        p = db.query(models.Project).filter_by(id=pid).first()
        assert p.workflow_status == "completed"
        assert p.revisions_used == 1
        decisions = db.query(models.Decision).filter_by(project_id=pid).all()
        assert any("revise the plan" in d.decision for d in decisions)
    finally:
        db.close()


def test_agent_failure_does_not_crash_workflow(project, monkeypatch):
    """If every provider fails for an agent, the workflow must continue
    (never crash the whole orchestration)."""
    import agents.base as agents_base
    import orchestrator as orch
    from providers.router import AgentCallResult

    def always_fail(db, agent_name, system_prompt, user_prompt, schema, max_tokens=2000):
        r = AgentCallResult()
        r.success = False
        r.error_category = "missing_key"
        r.error_message = "No provider configured."
        return r

    monkeypatch.setattr(agents_base, "run_with_fallback", always_fail)
    pid = project["id"]
    orch.run_full_workflow(pid)  # should not raise

    db = SessionLocal()
    try:
        p = db.query(models.Project).filter_by(id=pid).first()
        assert p.workflow_status in ("completed", "stopped_max_revisions", "failed")
        runs = db.query(models.AgentRun).filter_by(project_id=pid).all()
        assert all(r.status == "failed" for r in runs)
    finally:
        db.close()


# =====================================================================
# Agents / settings endpoints
# =====================================================================

def test_agents_list_endpoint():
    r = client.get("/api/agents")
    assert r.status_code == 200
    names = {a["name"] for a in r.json()}
    assert {"project_manager", "planning", "task_breakdown", "risk", "priority", "quality", "documentation", "architect"} == names


def test_settings_provider_routing():
    r = client.put("/api/settings/provider-routing", json={"agent_name": "planning", "provider": "anthropic"})
    assert r.status_code == 200
    r = client.get("/api/settings")
    assert r.json()["provider_routing"]["planning"] == "anthropic"


def test_task_codes_stay_unique_after_a_delete(project):
    pid = project["id"]
    created = [client.post(f"/api/projects/{pid}/tasks", json={"title": f"T{i}"}).json() for i in range(3)]
    assert [t["task_code"] for t in created] == ["TASK-001", "TASK-002", "TASK-003"]

    assert client.delete(f"/api/tasks/{created[1]['id']}").status_code == 200
    new = client.post(f"/api/projects/{pid}/tasks", json={"title": "After delete"}).json()
    assert new["task_code"] == "TASK-004"

    # AI-generated tasks are numbered the same way.
    from orchestrator import _persist_tasks

    db = SessionLocal()
    try:
        _persist_tasks(db, db.get(models.Project, pid), [{"id": "t1", "title": "AI task"}], {})
        db.commit()
    finally:
        db.close()
    codes = [t["task_code"] for t in client.get(f"/api/projects/{pid}/tasks").json()]
    assert sorted(codes) == ["TASK-001", "TASK-003", "TASK-004", "TASK-005"]
