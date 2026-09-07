"""
OrchestraFlow AI
===================
Multi-Agent AI Project Planning, Coordination & Delivery Platform.
Built by Oleh Datsyk.

This file is the single FastAPI entrypoint. It must remain importable as
`app.py` with a top-level `app = FastAPI(...)` object so that both:
    uvicorn app:app --host 127.0.0.1 --port 8000 --reload   (local)
    uvicorn app:app --host 0.0.0.0 --port $PORT              (Render)
work unmodified.
"""
from __future__ import annotations
import datetime as dt
import json
import re
from collections import defaultdict
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from core.config import settings
from core.database import init_db, get_db
from core import models, schemas
from core.dependency_engine import DependencyGraph
from core.health_score import compute_health_score
from core.templates import TEMPLATES
from agents.registry import list_agents, get_agent, AGENT_ORDER
from providers.router import provider_status, get_provider_instance, PROVIDER_REGISTRY, \
    get_agent_provider_setting, set_agent_provider_setting
import orchestrator


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="OrchestraFlow AI", version=settings.APP_VERSION, lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/api/health")
def health():
    """No AI call - pure liveness/readiness probe."""
    return {"status": "healthy", "application": settings.APP_NAME, "version": settings.APP_VERSION}


# =====================================================================
# Serialization helpers
# =====================================================================

def s_project(p: models.Project) -> dict:
    return {
        "id": p.id, "name": p.name, "description": p.description, "goal": p.goal,
        "project_type": p.project_type, "start_date": p.start_date, "deadline": p.deadline,
        "priority": p.priority, "budget": p.budget, "team_size": p.team_size,
        "constraints": p.constraints, "technology": p.technology,
        "deliverables": p.deliverables, "additional_notes": p.additional_notes,
        "status": p.status, "current_phase": p.current_phase, "progress": p.progress,
        "workflow_status": p.workflow_status, "workflow_message": p.workflow_message,
        "revisions_used": p.revisions_used, "last_run_group_id": p.last_run_group_id,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def s_milestone(m: models.Milestone) -> dict:
    return {
        "id": m.id, "project_id": m.project_id, "title": m.title, "description": m.description,
        "phase": m.phase, "deadline": m.deadline, "status": m.status, "order_index": m.order_index,
        "ai_generated": m.ai_generated, "accepted": m.accepted,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


def s_task(t: models.Task, deps: Optional[List[str]] = None) -> dict:
    return {
        "id": t.id, "project_id": t.project_id, "milestone_id": t.milestone_id,
        "task_code": t.task_code, "title": t.title, "description": t.description,
        "phase": t.phase, "priority": t.priority, "status": t.status,
        "estimated_hours": t.estimated_hours, "required_skills": t.required_skills,
        "suggested_owner_type": t.suggested_owner_type, "definition_of_done": t.definition_of_done,
        "deadline": t.deadline, "notes": t.notes, "ai_generated": t.ai_generated,
        "accepted": t.accepted, "dependencies": deps or [],
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


def s_risk(r: models.Risk) -> dict:
    return {
        "id": r.id, "project_id": r.project_id, "title": r.title, "category": r.category,
        "probability": r.probability, "impact": r.impact, "severity": r.severity,
        "trigger": r.trigger, "mitigation": r.mitigation, "contingency": r.contingency,
        "owner": r.owner, "status": r.status, "ai_generated": r.ai_generated,
        "accepted": r.accepted, "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def s_decision(d: models.Decision) -> dict:
    return {
        "id": d.id, "project_id": d.project_id, "decision": d.decision, "reason": d.reason,
        "actor": d.actor, "alternatives": d.alternatives, "impact": d.impact,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


def s_assumption(a: models.Assumption) -> dict:
    return {"id": a.id, "project_id": a.project_id, "field": a.field, "text": a.text,
            "status": a.status, "created_at": a.created_at.isoformat() if a.created_at else None}


def s_agent_run(r: models.AgentRun) -> dict:
    return {
        "id": r.id, "project_id": r.project_id, "run_group_id": r.run_group_id,
        "agent_name": r.agent_name, "provider": r.provider, "model": r.model,
        "status": r.status, "started_at": r.started_at.isoformat() if r.started_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        "duration_ms": r.duration_ms, "input_summary": r.input_summary,
        "output_summary": r.output_summary, "fallback_used": r.fallback_used,
        "error_category": r.error_category, "error_message": r.error_message,
    }


def s_report(r: models.Report) -> dict:
    return {"id": r.id, "project_id": r.project_id, "report_type": r.report_type,
            "format": r.format, "title": r.title, "content": r.content,
            "created_at": r.created_at.isoformat() if r.created_at else None}


def _task_deps_map(db: Session, project_id: str) -> dict:
    rows = db.query(models.TaskDependency).filter_by(project_id=project_id).all()
    out = defaultdict(list)
    for row in rows:
        out[row.task_id].append(row.depends_on_task_id)
    return out


def _get_or_404(db: Session, model_cls, obj_id: str, label: str):
    obj = db.query(model_cls).filter_by(id=obj_id).first()
    if not obj:
        raise HTTPException(status_code=404, detail=f"{label} not found.")
    return obj


# =====================================================================
# PROJECTS
# =====================================================================

@app.get("/api/projects")
def list_projects(db: Session = Depends(get_db)):
    projects = db.query(models.Project).order_by(models.Project.created_at.desc()).all()
    return [s_project(p) for p in projects]


@app.post("/api/projects")
def create_project(payload: schemas.ProjectCreate, db: Session = Depends(get_db)):
    project = models.Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return s_project(project)


@app.get("/api/projects/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    return s_project(project)


@app.put("/api/projects/{project_id}")
def update_project(project_id: str, payload: schemas.ProjectUpdate, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(project, k, v)
    db.commit()
    db.refresh(project)
    return s_project(project)


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    db.delete(project)
    db.commit()
    return {"deleted": True}


@app.get("/api/projects/{project_id}/overview")
def project_overview(project_id: str, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    milestones = db.query(models.Milestone).filter_by(project_id=project_id).all()
    tasks = db.query(models.Task).filter_by(project_id=project_id).all()
    risks = db.query(models.Risk).filter_by(project_id=project_id).all()
    graph = orchestrator.build_graph(db, project_id)
    health = compute_health_score(
        [orchestrator._task_to_dict(t) for t in tasks],
        [orchestrator._milestone_to_dict(m) for m in milestones],
        [orchestrator._risk_to_dict(r) for r in risks],
    )
    recent_runs = (db.query(models.AgentRun).filter_by(project_id=project_id)
                    .order_by(models.AgentRun.started_at.desc()).limit(8).all())
    return {
        "project": s_project(project),
        "health": health,
        "milestone_count": len(milestones),
        "task_count": len(tasks),
        "completed_tasks": len([t for t in tasks if t.status == "completed"]),
        "open_risks": len([r for r in risks if r.status == "open"]),
        "blocked_tasks": graph.blocked_tasks(),
        "ready_tasks": graph.ready_tasks(),
        "recent_agent_activity": [s_agent_run(r) for r in recent_runs],
    }


@app.get("/api/projects/{project_id}/health-score")
def health_score(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    return orchestrator.project_health(db, project_id)


# =====================================================================
# ORCHESTRATION
# =====================================================================

@app.post("/api/projects/{project_id}/run")
def run_workflow(project_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    if project.workflow_status == "running":
        raise HTTPException(status_code=409, detail="Workflow is already running for this project.")
    if not settings.configured_providers:
        raise HTTPException(status_code=400, detail="No AI provider configured. Add at least one API key to .env.")
    project.workflow_status = "running"
    project.workflow_message = "Workflow started."
    db.commit()
    background_tasks.add_task(orchestrator.run_full_workflow, project_id)
    return {"status": "started", "project_id": project_id}


@app.get("/api/projects/{project_id}/workflow-status")
def workflow_status(project_id: str, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    runs = []
    if project.last_run_group_id:
        runs = (db.query(models.AgentRun)
                 .filter_by(project_id=project_id, run_group_id=project.last_run_group_id)
                 .order_by(models.AgentRun.started_at.asc()).all())
    return {
        "workflow_status": project.workflow_status, "workflow_message": project.workflow_message,
        "revisions_used": project.revisions_used, "run_group_id": project.last_run_group_id,
        "agent_runs": [s_agent_run(r) for r in runs],
    }


# =====================================================================
# AGENTS
# =====================================================================

@app.get("/api/agents")
def api_list_agents(db: Session = Depends(get_db)):
    out = []
    for agent in list_agents():
        last_run = (db.query(models.AgentRun).filter_by(agent_name=agent.name)
                     .order_by(models.AgentRun.started_at.desc()).first())
        out.append({
            "name": agent.name, "display_name": agent.display_name,
            "responsibility": agent.responsibility,
            "configured_provider": get_agent_provider_setting(db, agent.name),
            "last_run": s_agent_run(last_run) if last_run else None,
        })
    return out


@app.post("/api/projects/{project_id}/agents/{agent_name}/run")
def run_single_agent_endpoint(project_id: str, agent_name: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    if agent_name not in AGENT_ORDER:
        raise HTTPException(status_code=404, detail=f"Unknown agent '{agent_name}'.")
    if not settings.configured_providers:
        raise HTTPException(status_code=400, detail="No AI provider configured. Add at least one API key to .env.")
    result = orchestrator.run_single_agent(project_id, agent_name)
    if not result.get("success"):
        raise HTTPException(status_code=502, detail=result.get("error", "Agent run failed on all configured providers."))
    return result


@app.get("/api/projects/{project_id}/agent-runs")
def project_agent_runs(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    runs = (db.query(models.AgentRun).filter_by(project_id=project_id)
             .order_by(models.AgentRun.started_at.desc()).limit(100).all())
    return [s_agent_run(r) for r in runs]


@app.get("/api/agent-runs/{run_id}")
def agent_run_detail(run_id: str, db: Session = Depends(get_db)):
    run = _get_or_404(db, models.AgentRun, run_id, "Agent run")
    output_row = db.query(models.AgentOutput).filter_by(agent_run_id=run_id).order_by(models.AgentOutput.version.desc()).first()
    data = s_agent_run(run)
    data["output"] = json.loads(output_row.output_json) if output_row else None
    return data


# =====================================================================
# MILESTONES
# =====================================================================

@app.get("/api/projects/{project_id}/milestones")
def list_milestones(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    rows = (db.query(models.Milestone).filter_by(project_id=project_id)
             .order_by(models.Milestone.order_index.asc()).all())
    return [s_milestone(m) for m in rows]


@app.post("/api/projects/{project_id}/milestones")
def create_milestone(project_id: str, payload: schemas.MilestoneCreate, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    row = models.Milestone(project_id=project_id, ai_generated=False, accepted=True, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return s_milestone(row)


@app.put("/api/milestones/{milestone_id}")
def update_milestone(milestone_id: str, payload: schemas.MilestoneUpdate, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Milestone, milestone_id, "Milestone")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return s_milestone(row)


@app.delete("/api/milestones/{milestone_id}")
def delete_milestone(milestone_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Milestone, milestone_id, "Milestone")
    db.delete(row)
    db.commit()
    return {"deleted": True}


@app.patch("/api/milestones/{milestone_id}/accept")
def accept_milestone(milestone_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Milestone, milestone_id, "Milestone")
    row.accepted = True
    db.commit()
    return s_milestone(row)


# =====================================================================
# TASKS
# =====================================================================

@app.get("/api/projects/{project_id}/tasks")
def list_tasks(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    rows = db.query(models.Task).filter_by(project_id=project_id).order_by(models.Task.created_at.asc()).all()
    deps_map = _task_deps_map(db, project_id)
    return [s_task(t, deps_map.get(t.id, [])) for t in rows]


@app.post("/api/projects/{project_id}/tasks")
def create_task(project_id: str, payload: schemas.TaskCreate, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    existing_count = db.query(models.Task).filter_by(project_id=project_id).count()
    if existing_count >= settings.MAX_PROJECT_TASKS:
        raise HTTPException(status_code=400, detail=f"Project task limit reached ({settings.MAX_PROJECT_TASKS}).")
    data = payload.model_dump()
    deps = data.pop("dependencies", [])
    row = models.Task(project_id=project_id, task_code=f"TASK-{existing_count + 1:03d}",
                        ai_generated=False, accepted=True, **data)
    db.add(row)
    db.flush()

    # validate dependencies won't create a cycle before committing
    all_tasks = db.query(models.Task).filter_by(project_id=project_id).all()
    all_edges = [(d.task_id, d.depends_on_task_id) for d in db.query(models.TaskDependency).filter_by(project_id=project_id).all()]
    for dep_id in deps:
        if dep_id == row.id or not db.query(models.Task).filter_by(id=dep_id, project_id=project_id).first():
            continue
        all_edges.append((row.id, dep_id))
    task_dicts = [{"id": t.id, "status": t.status, "estimated_hours": t.estimated_hours} for t in all_tasks] + \
                 [{"id": row.id, "status": row.status, "estimated_hours": row.estimated_hours}]
    graph = DependencyGraph(task_dicts, all_edges)
    if graph.detect_cycles():
        db.rollback()
        raise HTTPException(status_code=400, detail="This dependency set would create a circular dependency.")

    for dep_id in deps:
        if dep_id != row.id and db.query(models.Task).filter_by(id=dep_id, project_id=project_id).first():
            db.add(models.TaskDependency(project_id=project_id, task_id=row.id, depends_on_task_id=dep_id))
    db.commit()
    db.refresh(row)
    return s_task(row, deps)


@app.put("/api/tasks/{task_id}")
def update_task(task_id: str, payload: schemas.TaskUpdate, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Task, task_id, "Task")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    deps = [d.depends_on_task_id for d in db.query(models.TaskDependency).filter_by(task_id=task_id).all()]
    return s_task(row, deps)


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Task, task_id, "Task")
    db.query(models.TaskDependency).filter(
        (models.TaskDependency.task_id == task_id) | (models.TaskDependency.depends_on_task_id == task_id)
    ).delete(synchronize_session=False)
    db.delete(row)
    db.commit()
    return {"deleted": True}


@app.patch("/api/tasks/{task_id}/accept")
def accept_task(task_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Task, task_id, "Task")
    row.accepted = True
    db.commit()
    return s_task(row)


@app.post("/api/tasks/{task_id}/dependencies")
def add_dependency(task_id: str, payload: schemas.DependencyCreate, db: Session = Depends(get_db)):
    task = _get_or_404(db, models.Task, task_id, "Task")
    dep = _get_or_404(db, models.Task, payload.depends_on_task_id, "Dependency task")
    if dep.id == task.id:
        raise HTTPException(status_code=400, detail="A task cannot depend on itself.")

    edges = [(d.task_id, d.depends_on_task_id) for d in db.query(models.TaskDependency).filter_by(project_id=task.project_id).all()]
    edges.append((task.id, dep.id))
    tasks = db.query(models.Task).filter_by(project_id=task.project_id).all()
    task_dicts = [{"id": t.id, "status": t.status, "estimated_hours": t.estimated_hours} for t in tasks]
    graph = DependencyGraph(task_dicts, edges)
    if graph.detect_cycles():
        raise HTTPException(status_code=400, detail="Adding this dependency would create a circular dependency.")

    exists = db.query(models.TaskDependency).filter_by(task_id=task.id, depends_on_task_id=dep.id).first()
    if not exists:
        db.add(models.TaskDependency(project_id=task.project_id, task_id=task.id, depends_on_task_id=dep.id))
        db.commit()
    deps = [d.depends_on_task_id for d in db.query(models.TaskDependency).filter_by(task_id=task_id).all()]
    return s_task(task, deps)


@app.delete("/api/tasks/{task_id}/dependencies/{dep_task_id}")
def remove_dependency(task_id: str, dep_task_id: str, db: Session = Depends(get_db)):
    db.query(models.TaskDependency).filter_by(task_id=task_id, depends_on_task_id=dep_task_id).delete()
    db.commit()
    return {"deleted": True}


@app.get("/api/projects/{project_id}/dependency-graph")
def dependency_graph(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    graph = orchestrator.build_graph(db, project_id)
    deps_map = _task_deps_map(db, project_id)
    tasks = db.query(models.Task).filter_by(project_id=project_id).all()
    nodes = [{"id": t.id, "title": t.title, "status": t.status, "priority": t.priority,
               "estimated_hours": t.estimated_hours} for t in tasks]
    edges = [{"from": tid, "to": dep_id} for tid, deps in deps_map.items() for dep_id in deps]
    return {"nodes": nodes, "edges": edges, **graph.summary()}


# =====================================================================
# RISKS
# =====================================================================

@app.get("/api/projects/{project_id}/risks")
def list_risks(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    rows = db.query(models.Risk).filter_by(project_id=project_id).order_by(models.Risk.created_at.desc()).all()
    return [s_risk(r) for r in rows]


@app.post("/api/projects/{project_id}/risks")
def create_risk(project_id: str, payload: schemas.RiskCreate, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    row = models.Risk(project_id=project_id, ai_generated=False, accepted=True, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return s_risk(row)


@app.put("/api/risks/{risk_id}")
def update_risk(risk_id: str, payload: schemas.RiskUpdate, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Risk, risk_id, "Risk")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return s_risk(row)


@app.delete("/api/risks/{risk_id}")
def delete_risk(risk_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Risk, risk_id, "Risk")
    db.delete(row)
    db.commit()
    return {"deleted": True}


@app.patch("/api/risks/{risk_id}/accept")
def accept_risk(risk_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Risk, risk_id, "Risk")
    row.accepted = True
    db.commit()
    return s_risk(row)


# =====================================================================
# DECISIONS
# =====================================================================

@app.get("/api/projects/{project_id}/decisions")
def list_decisions(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    rows = db.query(models.Decision).filter_by(project_id=project_id).order_by(models.Decision.created_at.desc()).all()
    return [s_decision(d) for d in rows]


@app.post("/api/projects/{project_id}/decisions")
def create_decision(project_id: str, payload: schemas.DecisionCreate, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    row = models.Decision(project_id=project_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return s_decision(row)


# =====================================================================
# ASSUMPTIONS
# =====================================================================

@app.get("/api/projects/{project_id}/assumptions")
def list_assumptions(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    rows = db.query(models.Assumption).filter_by(project_id=project_id).order_by(models.Assumption.created_at.desc()).all()
    return [s_assumption(a) for a in rows]


@app.post("/api/assumptions/{assumption_id}/accept")
def accept_assumption(assumption_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Assumption, assumption_id, "Assumption")
    row.status = "accepted"
    db.commit()
    project = db.query(models.Project).filter_by(id=row.project_id).first()
    if project:
        db.add(models.Decision(project_id=project.id, decision=f"Accepted assumption: {row.text}",
                                 reason="User confirmed missing information should be assumed.", actor="user"))
        db.commit()
    return s_assumption(row)


@app.post("/api/assumptions/{assumption_id}/reject")
def reject_assumption(assumption_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Assumption, assumption_id, "Assumption")
    row.status = "rejected"
    db.commit()
    return s_assumption(row)


# =====================================================================
# REPORTS  (deterministic export - works with or without AI keys)
# =====================================================================

def _md_table(headers: List[str], rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |")
    return "\n".join(out)


def _build_report_content(db: Session, project: models.Project, report_type: str) -> tuple[str, str]:
    milestones = db.query(models.Milestone).filter_by(project_id=project.id).order_by(models.Milestone.order_index).all()
    tasks = db.query(models.Task).filter_by(project_id=project.id).all()
    risks = db.query(models.Risk).filter_by(project_id=project.id).all()
    health = compute_health_score(
        [orchestrator._task_to_dict(t) for t in tasks],
        [orchestrator._milestone_to_dict(m) for m in milestones],
        [orchestrator._risk_to_dict(r) for r in risks],
    )

    def latest_ai_doc(field: str) -> Optional[str]:
        row = (db.query(models.Report).filter_by(project_id=project.id, report_type=field)
                .order_by(models.Report.created_at.desc()).first())
        return row.content if row else None

    if report_type == "project_plan":
        title = f"Project Plan - {project.name}"
        lines = [f"# {title}", "", f"**Goal:** {project.goal}", f"**Deadline:** {project.deadline or 'Not set'}", ""]
        lines.append("## Milestones")
        lines.append(_md_table(["Phase", "Title", "Deadline", "Status"],
                                 [[m.phase, m.title, m.deadline or "-", m.status] for m in milestones]) or "_No milestones yet._")
        content = "\n".join(lines)

    elif report_type == "task_list":
        title = f"Task List - {project.name}"
        content = f"# {title}\n\n" + _md_table(
            ["Code", "Title", "Priority", "Status", "Est. Hours"],
            [[t.task_code, t.title, t.priority, t.status, t.estimated_hours] for t in tasks]
        )

    elif report_type == "risk_register":
        title = f"Risk Register - {project.name}"
        content = f"# {title}\n\n" + _md_table(
            ["Risk", "Category", "Probability", "Impact", "Severity", "Status"],
            [[r.title, r.category, r.probability, r.impact, r.severity, r.status] for r in risks]
        )

    elif report_type == "status_report":
        title = f"Status Report - {project.name}"
        ai = latest_ai_doc("status_report")
        body = ai or (
            f"Overall Status: {health['label'].upper()} (score {health['score']}/100)\n\n"
            f"Progress: {health['factors']['completion_pct']}% of tasks complete "
            f"({health['factors']['completed_tasks']}/{health['factors']['total_tasks']}).\n\n"
            f"Blocked tasks: {health['factors']['blocked_tasks']}. "
            f"Overdue tasks: {health['factors']['overdue_tasks']}. "
            f"Open high-severity risks: {health['factors']['open_high_risks']}."
        )
        content = f"# {title}\n\n{body}"

    elif report_type == "executive_summary":
        title = f"Executive Summary - {project.name}"
        ai = latest_ai_doc("executive_summary")
        body = ai or f"Project health is {health['label']} ({health['score']}/100). Generate the full agent workflow for a narrative executive summary."
        content = f"# {title}\n\n{body}"

    elif report_type == "project_charter":
        title = f"Project Charter - {project.name}"
        ai = latest_ai_doc("project_charter")
        body = ai or (f"**Purpose:** {project.goal}\n\n**Scope:** {project.description}\n\n"
                       f"**Deliverables:** {project.deliverables}\n\n**Constraints:** {project.constraints}")
        content = f"# {title}\n\n{body}"

    elif report_type == "quality_review":
        title = f"Quality Review - {project.name}"
        last_run = (db.query(models.AgentRun).filter_by(project_id=project.id, agent_name="quality", status="completed")
                     .order_by(models.AgentRun.started_at.desc()).first())
        if last_run:
            out_row = db.query(models.AgentOutput).filter_by(agent_run_id=last_run.id).first()
            data = json.loads(out_row.output_json) if out_row else {}
            lines = [f"# {title}", "", f"**Approval Status:** {data.get('approval_status','-')}", "",
                     f"**Summary:** {data.get('summary','')}", "", "## Strengths"]
            lines += [f"- {s}" for s in data.get("strengths", [])] or ["- (none recorded)"]
            lines.append("\n## Problems")
            lines += [f"- [{p.get('severity')}] {p.get('issue')}" for p in data.get("problems", [])] or ["- (none recorded)"]
            lines.append("\n## Recommendations")
            lines += [f"- {r}" for r in data.get("recommendations", [])] or ["- (none recorded)"]
            content = "\n".join(lines)
        else:
            content = f"# {title}\n\nNo Quality Reviewer run has completed yet. Run the agent workflow first."

    elif report_type == "documentation":
        title = f"Full Documentation - {project.name}"
        fields = ["project_summary", "project_charter", "milestone_summary", "task_summary",
                   "risk_register_summary", "status_report", "executive_summary", "handover_notes"]
        parts = [f"# {title}"]
        any_ai = False
        for f in fields:
            v = latest_ai_doc(f)
            if v:
                any_ai = True
                parts.append(f"## {f.replace('_',' ').title()}\n\n{v}")
        content = "\n\n".join(parts) if any_ai else f"# {title}\n\nRun the full agent workflow to generate AI documentation."

    else:
        title = report_type
        content = f"# {title}\n\n(No generator implemented for this report type.)"

    return title, content


def _markdown_to_html(md: str) -> str:
    html_lines = []
    in_list = False
    for line in md.splitlines():
        line_stripped = line.strip()
        if line_stripped.startswith("### "):
            html_lines.append(f"<h3>{line_stripped[4:]}</h3>")
        elif line_stripped.startswith("## "):
            html_lines.append(f"<h2>{line_stripped[3:]}</h2>")
        elif line_stripped.startswith("# "):
            html_lines.append(f"<h1>{line_stripped[2:]}</h1>")
        elif line_stripped.startswith("- "):
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            html_lines.append(f"<li>{line_stripped[2:]}</li>")
        else:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            if line_stripped:
                html_lines.append(f"<p>{line_stripped}</p>")
    if in_list:
        html_lines.append("</ul>")
    body = "\n".join(html_lines)
    body = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", body)
    return f"<!doctype html><html><head><meta charset='utf-8'><title>Report</title></head><body>{body}</body></html>"


def _markdown_to_txt(md: str) -> str:
    txt = re.sub(r"^#+\s*", "", md, flags=re.MULTILINE)
    txt = re.sub(r"\*\*(.+?)\*\*", r"\1", txt)
    txt = re.sub(r"^\|.*\|$", lambda m: m.group(0).replace("|", "\t"), txt, flags=re.MULTILINE)
    return txt


@app.post("/api/projects/{project_id}/reports/generate")
def generate_report(project_id: str, payload: schemas.ReportGenerate, db: Session = Depends(get_db)):
    project = _get_or_404(db, models.Project, project_id, "Project")
    title, md_content = _build_report_content(db, project, payload.report_type)

    if payload.format == "markdown":
        final_content = md_content
    elif payload.format == "html":
        final_content = _markdown_to_html(md_content)
    elif payload.format == "txt":
        final_content = _markdown_to_txt(md_content)
    else:  # json
        final_content = json.dumps({"title": title, "report_type": payload.report_type,
                                      "generated_at": dt.datetime.utcnow().isoformat(), "content": md_content}, indent=2)

    row = models.Report(project_id=project_id, report_type=payload.report_type, format=payload.format,
                          title=title, content=final_content)
    db.add(row)
    db.commit()
    db.refresh(row)
    return s_report(row)


@app.get("/api/projects/{project_id}/reports")
def list_reports(project_id: str, db: Session = Depends(get_db)):
    _get_or_404(db, models.Project, project_id, "Project")
    rows = db.query(models.Report).filter_by(project_id=project_id).order_by(models.Report.created_at.desc()).all()
    return [s_report(r) for r in rows]


@app.get("/api/reports/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db)):
    row = _get_or_404(db, models.Report, report_id, "Report")
    media_types = {"markdown": "text/markdown", "html": "text/html", "txt": "text/plain", "json": "application/json"}
    ext = {"markdown": "md", "html": "html", "txt": "txt", "json": "json"}[row.format]
    filename = re.sub(r"[^a-zA-Z0-9_-]+", "_", row.title or row.report_type) + f".{ext}"
    return Response(content=row.content, media_type=media_types[row.format],
                     headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# =====================================================================
# TEMPLATES
# =====================================================================

@app.get("/api/templates")
def list_templates():
    return [{"key": k, **v} for k, v in TEMPLATES.items()]


@app.post("/api/projects/from-template/{template_key}")
def create_from_template(template_key: str, payload: schemas.ProjectCreate, db: Session = Depends(get_db)):
    tpl = TEMPLATES.get(template_key)
    if not tpl:
        raise HTTPException(status_code=404, detail="Unknown template.")
    data = payload.model_dump()
    if not data.get("project_type") or data["project_type"] == "Software":
        data["project_type"] = tpl["project_type"]
    project = models.Project(**data)
    db.add(project)
    db.flush()
    for i, m in enumerate(tpl["milestones"]):
        db.add(models.Milestone(project_id=project.id, title=m["title"], phase=m["phase"],
                                  order_index=i, ai_generated=False, accepted=True))
    db.commit()
    db.refresh(project)
    return s_project(project)


# =====================================================================
# AI PROVIDERS
# =====================================================================

@app.get("/api/ai/providers")
def ai_providers(db: Session = Depends(get_db)):
    return provider_status(db)


@app.post("/api/ai/test/{provider}")
def ai_test_provider(provider: str):
    if provider not in PROVIDER_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{provider}'.")
    instance = get_provider_instance(provider)
    return instance.health_check()


@app.post("/api/ai/test-all")
def ai_test_all():
    out = []
    for name in PROVIDER_REGISTRY:
        out.append(get_provider_instance(name).health_check())
    return out


# =====================================================================
# SETTINGS (provider routing configuration)
# =====================================================================

@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    routing = {name: get_agent_provider_setting(db, name) for name in AGENT_ORDER}
    return {
        "provider_routing": routing,
        "default_chain": {
            "primary": settings.PRIMARY_AI_PROVIDER,
            "fallback": settings.FALLBACK_AI_PROVIDER,
            "secondary_fallback": settings.SECONDARY_FALLBACK_AI_PROVIDER,
        },
        "limits": {
            "max_agent_iterations": settings.MAX_AGENT_ITERATIONS,
            "max_agent_retries": settings.MAX_AGENT_RETRIES,
            "max_revisions": settings.MAX_REVISIONS,
            "max_project_tasks": settings.MAX_PROJECT_TASKS,
        },
        "configured_providers": settings.configured_providers,
    }


@app.put("/api/settings/provider-routing")
def update_provider_routing(payload: schemas.ProviderConfigUpdate, db: Session = Depends(get_db)):
    if payload.agent_name not in AGENT_ORDER:
        raise HTTPException(status_code=400, detail="Unknown agent name.")
    if payload.provider not in list(PROVIDER_REGISTRY.keys()) + ["auto"]:
        raise HTTPException(status_code=400, detail="Unknown provider.")
    set_agent_provider_setting(db, payload.agent_name, payload.provider)
    return {"agent_name": payload.agent_name, "provider": payload.provider}


# =====================================================================
# DASHBOARD
# =====================================================================

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    projects = db.query(models.Project).all()
    active_projects = len([p for p in projects if p.status == "active"])
    tasks = db.query(models.Task).all()
    completed_tasks = len([t for t in tasks if t.status == "completed"])
    milestones = db.query(models.Milestone).count()
    open_risks = db.query(models.Risk).filter_by(status="open").count()
    agent_runs = db.query(models.AgentRun).count()
    fallbacks = db.query(models.AgentRun).filter_by(fallback_used=True).count()
    reports = db.query(models.Report).count()
    recent_runs = db.query(models.AgentRun).order_by(models.AgentRun.started_at.desc()).limit(10).all()
    return {
        "active_projects": active_projects, "total_projects": len(projects),
        "tasks": len(tasks), "completed_tasks": completed_tasks, "milestones": milestones,
        "open_risks": open_risks, "agent_runs": agent_runs, "provider_fallbacks": fallbacks,
        "generated_reports": reports, "recent_agent_activity": [s_agent_run(r) for r in recent_runs],
        "ai_configured": bool(settings.configured_providers),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=settings.PORT, reload=True)
