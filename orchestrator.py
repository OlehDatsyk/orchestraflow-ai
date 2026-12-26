"""
OrchestraFlow AI - Orchestrator
===================================
The real orchestration layer. This module:
  1. Loads project state from the database.
  2. Runs each specialised agent in the correct order, in code.
  3. Passes only the structured context each agent actually needs.
  4. Persists every agent's execution record + validated output.
  5. Runs deterministic dependency-graph analysis (never delegated to AI).
  6. Drives a bounded revision loop when the Quality Reviewer requests changes.
  7. Enforces MAX_AGENT_ITERATIONS / MAX_REVISIONS / MAX_AGENT_RETRIES safety limits.
  8. Never lets one provider failure crash the whole run.
"""
from __future__ import annotations
import json
import uuid
import datetime as dt
from typing import Optional

from sqlalchemy.orm import Session

from core.config import settings
from core.database import SessionLocal
from core import models
from core.dependency_engine import DependencyGraph
from core.health_score import compute_health_score
from agents.registry import get_agent


class WorkflowStopped(Exception):
    """Raised internally to cleanly halt a workflow run once a safety
    limit is reached. Always caught - never bubbles up as a crash."""


# =====================================================================
# Context builders (agents only ever see the fields they need)
# =====================================================================

def _project_to_dict(p: models.Project) -> dict:
    return {
        "id": p.id, "name": p.name, "description": p.description, "goal": p.goal,
        "project_type": p.project_type, "start_date": p.start_date, "deadline": p.deadline,
        "priority": p.priority, "budget": p.budget, "team_size": p.team_size,
        "constraints": p.constraints, "technology": p.technology,
        "deliverables": p.deliverables, "additional_notes": p.additional_notes,
        "status": p.status, "current_phase": p.current_phase,
    }


def _milestone_to_dict(m: models.Milestone) -> dict:
    return {"id": m.id, "title": m.title, "description": m.description, "phase": m.phase,
            "deadline": m.deadline, "status": m.status, "order_index": m.order_index}


def _task_to_dict(t: models.Task, deps: list[str] = None) -> dict:
    return {"id": t.id, "task_code": t.task_code, "title": t.title, "description": t.description,
            "phase": t.phase, "priority": t.priority, "status": t.status,
            "estimated_hours": t.estimated_hours, "milestone_id": t.milestone_id,
            "deadline": t.deadline, "dependencies": deps or []}


def _risk_to_dict(r: models.Risk) -> dict:
    return {"id": r.id, "title": r.title, "category": r.category, "probability": r.probability,
            "impact": r.impact, "severity": r.severity, "status": r.status}


# =====================================================================
# Safe activity summaries (NEVER chain-of-thought - just facts)
# =====================================================================

def summarize_output(agent_name: str, output: dict) -> str:
    try:
        if agent_name == "project_manager":
            return (f"Project Manager analysed requirements: {len(output.get('objectives', []))} objectives set, "
                    f"{len(output.get('missing_information', []))} missing-info items flagged")
        if agent_name == "planning":
            return (f"Planning Agent created {len(output.get('phases', []))} phases and "
                    f"{len(output.get('milestones', []))} milestones")
        if agent_name == "task_breakdown":
            return f"Task Breakdown Agent generated {len(output.get('tasks', []))} tasks"
        if agent_name == "risk":
            return f"Risk Agent identified {len(output.get('risks', []))} risks"
        if agent_name == "priority":
            return f"Priority Agent produced {len(output.get('recommended_focus', []))} resourcing recommendations"
        if agent_name == "quality":
            status = output.get("approval_status", "unknown")
            return f"Quality Agent reviewed the plan: {len(output.get('problems', []))} issues found, status = {status}"
        if agent_name == "documentation":
            return "Documentation Agent generated the final project documentation set"
        if agent_name == "architect":
            return f"Architect Agent proposed a stack with {len(output.get('technology_stack', []))} components"
    except Exception:  # noqa: BLE001
        pass
    return f"{agent_name} agent completed"


# =====================================================================
# Agent execution + persistence
# =====================================================================

def run_agent(db: Session, project: models.Project, run_group_id: str, agent, context: dict):
    run_row = models.AgentRun(
        project_id=project.id, run_group_id=run_group_id, agent_name=agent.name,
        status="running", started_at=dt.datetime.utcnow(),
        input_summary=f"context keys: {', '.join(context.keys())}",
    )
    db.add(run_row)
    db.commit()
    db.refresh(run_row)

    start = dt.datetime.utcnow()
    result = agent.run(db, context)
    end = dt.datetime.utcnow()

    run_row.completed_at = end
    run_row.duration_ms = int((end - start).total_seconds() * 1000)
    run_row.provider = result.provider_used
    run_row.model = result.model_used
    run_row.fallback_used = result.fallback_used

    if result.success:
        run_row.status = "completed"
        output_dict = result.output.model_dump()
        run_row.output_summary = summarize_output(agent.name, output_dict)
        db.add(models.AgentOutput(agent_run_id=run_row.id, version=1,
                                    output_json=json.dumps(output_dict)))
    else:
        run_row.status = "failed"
        run_row.error_category = result.error_category
        run_row.error_message = (result.error_message or "")[:500]
        run_row.output_summary = "Agent failed on all configured providers."

    db.commit()
    return result


def _add_decision(db: Session, project_id: str, decision: str, reason: str, actor: str,
                   alternatives: str = "", impact: str = ""):
    db.add(models.Decision(project_id=project_id, decision=decision, reason=reason,
                             actor=actor, alternatives=alternatives, impact=impact))
    db.commit()


def _sync_assumptions(db: Session, project_id: str, missing_info: list[str]):
    existing = {a.text for a in db.query(models.Assumption).filter_by(project_id=project_id).all()}
    for text in missing_info:
        if text and text not in existing:
            db.add(models.Assumption(project_id=project_id, field="", text=text, status="pending"))
    db.commit()


# =====================================================================
# Persistence of AI-generated planning artefacts
# =====================================================================

def _replace_run_generated(db: Session, model_cls, ids: list[str]):
    if not ids:
        return
    db.query(model_cls).filter(model_cls.id.in_(ids)).delete(synchronize_session=False)
    db.commit()


def _persist_milestones(db: Session, project: models.Project, milestones: list[dict]) -> tuple[list[str], dict]:
    created_ids = []
    title_to_id = {}
    for i, m in enumerate(milestones):
        row = models.Milestone(
            project_id=project.id, title=m["title"], description=m.get("description", ""),
            phase=m.get("phase", ""), deadline=m.get("deadline", ""), status="pending",
            order_index=m.get("order", i), ai_generated=True, accepted=False,
        )
        db.add(row)
        db.flush()
        created_ids.append(row.id)
        title_to_id[m["title"]] = row.id
    db.commit()
    return created_ids, title_to_id


def _persist_tasks(db: Session, project: models.Project, tasks: list[dict], title_to_milestone: dict) -> list[str]:
    created_ids = []
    batch_id_to_db_id = {}
    existing_count = db.query(models.Task).filter_by(project_id=project.id).count()
    budget_left = max(0, settings.MAX_PROJECT_TASKS - existing_count)
    tasks = tasks[:budget_left]
    first_number = models.next_task_number(db, project.id)

    for i, t in enumerate(tasks):
        row = models.Task(
            project_id=project.id,
            milestone_id=title_to_milestone.get(t.get("milestone_title", "")),
            task_code=f"TASK-{first_number + i:03d}",
            title=t["title"], description=t.get("description", ""), phase=t.get("phase", ""),
            priority=t.get("priority", "medium"), status="todo",
            estimated_hours=t.get("estimated_hours", 4),
            required_skills=", ".join(t.get("required_skills", [])),
            suggested_owner_type=t.get("suggested_owner_type", ""),
            definition_of_done=t.get("definition_of_done", ""),
            ai_generated=True, accepted=False,
        )
        db.add(row)
        db.flush()
        created_ids.append(row.id)
        batch_id_to_db_id[t["id"]] = row.id
    db.commit()

    # Build & clean dependency edges (deterministic cycle removal)
    edges = []
    for t in tasks:
        db_id = batch_id_to_db_id.get(t["id"])
        if not db_id:
            continue
        for dep_batch_id in t.get("dependencies", []):
            dep_db_id = batch_id_to_db_id.get(dep_batch_id)
            if dep_db_id and dep_db_id != db_id:
                edges.append((db_id, dep_db_id))

    task_dicts = [{"id": tid, "status": "todo", "estimated_hours": 0} for tid in created_ids]
    graph = DependencyGraph(task_dicts, edges)
    removed = graph.remove_edges_in_cycles()
    if removed:
        _add_decision(db, project.id,
                       decision=f"Removed {len(removed)} circular dependency edge(s) detected in AI-generated tasks.",
                       reason="Deterministic cycle-detection safeguard.", actor="orchestrator")

    for task_id, dep_id in graph.edges:
        db.add(models.TaskDependency(project_id=project.id, task_id=task_id, depends_on_task_id=dep_id))
    db.commit()
    return created_ids


def _persist_risks(db: Session, project: models.Project, risks: list[dict]) -> list[str]:
    created_ids = []
    for r in risks:
        row = models.Risk(
            project_id=project.id, title=r["risk"], category=r.get("category", "technical"),
            probability=r.get("probability", "medium"), impact=r.get("impact", "medium"),
            severity=r.get("severity", "medium"), trigger=r.get("trigger", ""),
            mitigation=r.get("mitigation", ""), contingency=r.get("contingency", ""),
            status="open", ai_generated=True, accepted=False,
        )
        db.add(row)
        db.flush()
        created_ids.append(row.id)
    db.commit()
    return created_ids


def _persist_reports(db: Session, project: models.Project, doc: dict):
    field_titles = {
        "project_summary": "Project Summary", "project_charter": "Project Charter",
        "milestone_summary": "Milestone Summary", "task_summary": "Task Summary",
        "risk_register_summary": "Risk Register Summary", "status_report": "Status Report",
        "executive_summary": "Executive Summary", "handover_notes": "Handover Notes",
    }
    for key, title in field_titles.items():
        content = doc.get(key, "")
        if content:
            db.add(models.Report(project_id=project.id, report_type=key, format="markdown",
                                   title=title, content=content))
    db.commit()


# =====================================================================
# Dependency graph snapshot (used by API + priority agent)
# =====================================================================

def build_graph(db: Session, project_id: str) -> DependencyGraph:
    tasks = db.query(models.Task).filter_by(project_id=project_id).all()
    deps = db.query(models.TaskDependency).filter_by(project_id=project_id).all()
    task_dicts = [{"id": t.id, "title": t.title, "status": t.status,
                    "estimated_hours": t.estimated_hours or 0, "priority": t.priority} for t in tasks]
    edges = [(d.task_id, d.depends_on_task_id) for d in deps]
    return DependencyGraph(task_dicts, edges)


def project_health(db: Session, project_id: str) -> dict:
    tasks = [_task_to_dict(t) for t in db.query(models.Task).filter_by(project_id=project_id).all()]
    milestones = [_milestone_to_dict(m) for m in db.query(models.Milestone).filter_by(project_id=project_id).all()]
    risks = [_risk_to_dict(r) for r in db.query(models.Risk).filter_by(project_id=project_id).all()]
    return compute_health_score(tasks, milestones, risks)


def project_progress(db: Session, project_id: str) -> int:
    tasks = db.query(models.Task).filter_by(project_id=project_id).all()
    if not tasks:
        return 0
    done = len([t for t in tasks if t.status == "completed"])
    return round(done / len(tasks) * 100)


# =====================================================================
# FULL WORKFLOW
# =====================================================================

def run_full_workflow(project_id: str):
    """Runs the complete multi-agent pipeline for a project. Designed to
    be called from a FastAPI BackgroundTask - opens its own DB session."""
    db = SessionLocal()
    iteration_count = {"n": 0}

    def tick():
        iteration_count["n"] += 1
        if iteration_count["n"] > settings.MAX_AGENT_ITERATIONS:
            raise WorkflowStopped("Agent workflow stopped because the maximum agent iteration limit was reached.")

    try:
        project = db.query(models.Project).filter_by(id=project_id).first()
        if not project:
            return
        run_group_id = uuid.uuid4().hex[:10]
        project.workflow_status = "running"
        project.workflow_message = ""
        project.last_run_group_id = run_group_id
        db.commit()

        project_ctx = _project_to_dict(project)

        # ---- 1. Project Manager Agent ----
        tick()
        pm_result = run_agent(db, project, run_group_id, get_agent("project_manager"),
                               {"project": project_ctx})
        pm_output = pm_result.output.model_dump() if pm_result.success else {}
        if pm_output.get("missing_information"):
            _sync_assumptions(db, project.id, pm_output["missing_information"])
        if pm_result.success:
            _add_decision(db, project.id,
                           decision=f"Project Manager set {len(pm_output.get('objectives', []))} objectives "
                                    f"and flagged {len(pm_output.get('missing_information', []))} missing-info items.",
                           reason="Initial project intake analysis.", actor="project_manager")

        # ---- Revision-bounded planning loop ----
        revision_notes: Optional[list] = None
        approval_status = "needs_revision"
        revisions_used = 0
        gen_milestone_ids: list[str] = []
        gen_task_ids: list[str] = []
        gen_risk_ids: list[str] = []
        quality_output = {}

        max_passes = settings.MAX_REVISIONS + 1
        for rev_pass in range(max_passes):
            # replace previously-generated-this-run artefacts before regenerating
            _replace_run_generated(db, models.TaskDependency, [])  # deps cascade via task delete below only if FK; explicit cleanup:
            if gen_task_ids:
                db.query(models.TaskDependency).filter(
                    (models.TaskDependency.task_id.in_(gen_task_ids)) |
                    (models.TaskDependency.depends_on_task_id.in_(gen_task_ids))
                ).delete(synchronize_session=False)
                db.commit()
            _replace_run_generated(db, models.Task, gen_task_ids)
            _replace_run_generated(db, models.Risk, gen_risk_ids)
            _replace_run_generated(db, models.Milestone, gen_milestone_ids)

            # ---- 2. Planning Agent ----
            tick()
            planning_ctx = {"project": project_ctx, "pm_summary": pm_output}
            if revision_notes:
                planning_ctx["revision_notes"] = revision_notes
            planning_result = run_agent(db, project, run_group_id, get_agent("planning"), planning_ctx)
            planning_output = planning_result.output.model_dump() if planning_result.success else {"milestones": []}
            gen_milestone_ids, title_to_id = _persist_milestones(db, project, planning_output.get("milestones", []))

            # ---- 3. Task Breakdown Agent ----
            tick()
            milestones_ctx = [_milestone_to_dict(m) for m in
                               db.query(models.Milestone).filter(models.Milestone.id.in_(gen_milestone_ids)).all()]
            task_ctx = {"project": project_ctx, "milestones": milestones_ctx,
                        "task_budget": min(settings.MAX_PROJECT_TASKS, 30)}
            if revision_notes:
                task_ctx["revision_notes"] = revision_notes
            task_result = run_agent(db, project, run_group_id, get_agent("task_breakdown"), task_ctx)
            task_output = task_result.output.model_dump() if task_result.success else {"tasks": []}
            gen_task_ids = _persist_tasks(db, project, task_output.get("tasks", []), title_to_id)

            # ---- 4. Risk Analyst Agent ----
            tick()
            tasks_ctx = [_task_to_dict(t) for t in db.query(models.Task).filter(models.Task.id.in_(gen_task_ids)).all()]
            risk_ctx = {"project": project_ctx, "milestones": milestones_ctx, "tasks": tasks_ctx}
            risk_result = run_agent(db, project, run_group_id, get_agent("risk"), risk_ctx)
            risk_output = risk_result.output.model_dump() if risk_result.success else {"risks": []}
            gen_risk_ids = _persist_risks(db, project, risk_output.get("risks", []))

            # ---- 5. Resource & Priority Agent (deterministic graph + AI annotation) ----
            tick()
            graph = build_graph(db, project.id)
            graph_summary = graph.summary()
            priority_ctx = {"project": project_ctx, "graph_summary": graph_summary}
            run_agent(db, project, run_group_id, get_agent("priority"), priority_ctx)

            # ---- 6. Quality Reviewer Agent ----
            tick()
            risks_ctx = [_risk_to_dict(r) for r in db.query(models.Risk).filter(models.Risk.id.in_(gen_risk_ids)).all()]
            quality_ctx = {"project": project_ctx, "milestones": milestones_ctx, "tasks": tasks_ctx, "risks": risks_ctx}
            quality_result = run_agent(db, project, run_group_id, get_agent("quality"), quality_ctx)
            quality_output = quality_result.output.model_dump() if quality_result.success else {}
            approval_status = quality_output.get("approval_status", "approved_with_changes" if quality_result.success else "unknown")

            if approval_status == "needs_revision" and rev_pass < max_passes - 1:
                revisions_used += 1
                problems = quality_output.get("problems", [])
                revision_notes = [f"{p['issue']} (severity: {p['severity']}, area: {p.get('area','general')})"
                                    for p in problems]
                for p in problems[:6]:
                    _add_decision(db, project.id,
                                   decision=f"Planning/Task agents will revise the plan to address: {p['issue']}",
                                   reason="Quality Reviewer Agent flagged this issue.", actor="quality")
                continue
            break

        project.revisions_used = revisions_used

        # ---- Accept AI content automatically is NOT done - user reviews it.
        # Mark milestones/tasks/risks generated in the FINAL accepted pass as
        # visible AI suggestions (accepted stays False until user approves).

        # ---- 7. Documentation Agent (final accepted structured state) ----
        tick()
        final_milestones = [_milestone_to_dict(m) for m in db.query(models.Milestone).filter_by(project_id=project.id).all()]
        final_tasks = [_task_to_dict(t) for t in db.query(models.Task).filter_by(project_id=project.id).all()]
        final_risks = [_risk_to_dict(r) for r in db.query(models.Risk).filter_by(project_id=project.id).all()]
        health = project_health(db, project.id)
        doc_ctx = {"project": project_ctx, "milestones": final_milestones, "tasks": final_tasks,
                   "risks": final_risks, "health": health}
        doc_result = run_agent(db, project, run_group_id, get_agent("documentation"), doc_ctx)
        if doc_result.success:
            _persist_reports(db, project, doc_result.output.model_dump())

        # ---- 8. Technical Architect Agent (optional, technical projects only) ----
        if project.project_type == "Software" or (project.technology or "").strip():
            tick()
            arch_result = run_agent(db, project, run_group_id, get_agent("architect"),
                                      {"project": project_ctx})
            if arch_result.success:
                out = arch_result.output.model_dump()
                content = (
                    f"**Technology Stack:** {', '.join(out.get('technology_stack', []))}\n\n"
                    f"**Architecture Overview:**\n{out.get('architecture_overview','')}\n\n"
                    f"**Services:** {', '.join(out.get('services', []))}\n\n"
                    f"**Database:** {out.get('database','')}\n\n"
                    f"**APIs:** {', '.join(out.get('apis', []))}\n\n"
                    f"**Deployment:** {out.get('deployment','')}\n\n"
                    f"**Security:** {', '.join(out.get('security', []))}\n\n"
                    f"**Testing Strategy:** {out.get('testing_strategy','')}\n\n"
                    f"**Key Dependencies:** {', '.join(out.get('dependencies', []))}\n"
                )
                db.add(models.Report(project_id=project.id, report_type="architecture",
                                       format="markdown", title="Technical Architecture", content=content))
                db.commit()

        # ---- Finalise ----
        if project.workflow_status != "stopped_max_revisions":
            if approval_status == "needs_revision":
                project.workflow_status = "stopped_max_revisions"
                project.workflow_message = "Agent workflow stopped because maximum revision limit was reached."
            else:
                project.workflow_status = "completed"
                project.workflow_message = f"Workflow completed. Quality review status: {approval_status}."
        if project.status == "draft":
            project.status = "active"
        if final_milestones:
            project.current_phase = final_milestones[0]["phase"] or project.current_phase
        project.progress = project_progress(db, project.id)
        db.commit()

    except WorkflowStopped as exc:
        project = db.query(models.Project).filter_by(id=project_id).first()
        if project:
            project.workflow_status = "stopped_max_revisions" if "revision" in str(exc) else "stopped_max_iterations"
            project.workflow_message = str(exc)
            db.commit()
    except Exception as exc:  # noqa: BLE001 - never crash the whole app
        db.rollback()
        project = db.query(models.Project).filter_by(id=project_id).first()
        if project:
            project.workflow_status = "failed"
            project.workflow_message = f"Workflow failed unexpectedly: {exc}"
            db.commit()
    finally:
        db.close()


def run_single_agent(project_id: str, agent_name: str) -> dict:
    """Run exactly one agent on demand, using current DB state as context.
    Returns a small JSON-safe summary dict for the API response."""
    db = SessionLocal()
    try:
        project = db.query(models.Project).filter_by(id=project_id).first()
        if not project:
            return {"success": False, "error": "Project not found."}
        agent = get_agent(agent_name)
        if not agent:
            return {"success": False, "error": f"Unknown agent: {agent_name}"}

        project_ctx = _project_to_dict(project)
        milestones = [_milestone_to_dict(m) for m in db.query(models.Milestone).filter_by(project_id=project.id).all()]
        tasks = [_task_to_dict(t) for t in db.query(models.Task).filter_by(project_id=project.id).all()]
        risks = [_risk_to_dict(r) for r in db.query(models.Risk).filter_by(project_id=project.id).all()]

        run_group_id = "manual-" + uuid.uuid4().hex[:8]

        if agent_name == "project_manager":
            context = {"project": project_ctx}
        elif agent_name == "planning":
            context = {"project": project_ctx}
        elif agent_name == "task_breakdown":
            context = {"project": project_ctx, "milestones": milestones or [{"title": "General", "phase": "", "description": ""}],
                       "task_budget": min(settings.MAX_PROJECT_TASKS, 15)}
        elif agent_name == "risk":
            context = {"project": project_ctx, "milestones": milestones, "tasks": tasks}
        elif agent_name == "priority":
            graph = build_graph(db, project.id)
            context = {"project": project_ctx, "graph_summary": graph.summary()}
        elif agent_name == "quality":
            context = {"project": project_ctx, "milestones": milestones, "tasks": tasks, "risks": risks}
        elif agent_name == "documentation":
            health = project_health(db, project.id)
            context = {"project": project_ctx, "milestones": milestones, "tasks": tasks, "risks": risks, "health": health}
        elif agent_name == "architect":
            context = {"project": project_ctx}
        else:
            context = {"project": project_ctx}

        result = run_agent(db, project, run_group_id, agent, context)
        if not result.success:
            return {"success": False, "error": result.error_message or "All configured providers failed.",
                     "error_category": result.error_category}

        output = result.output.model_dump()

        # Persist any generated entities additively (does not touch existing data)
        if agent_name == "planning" and output.get("milestones"):
            _persist_milestones(db, project, output["milestones"])
        elif agent_name == "task_breakdown" and output.get("tasks"):
            existing_ms = {m.title: m.id for m in db.query(models.Milestone).filter_by(project_id=project.id).all()}
            _persist_tasks(db, project, output["tasks"], existing_ms)
        elif agent_name == "risk" and output.get("risks"):
            _persist_risks(db, project, output["risks"])
        elif agent_name == "documentation":
            _persist_reports(db, project, output)

        db.commit()
        return {"success": True, "agent": agent_name, "provider": result.provider_used,
                 "model": result.model_used, "fallback_used": result.fallback_used,
                 "summary": summarize_output(agent_name, output), "output": output}
    finally:
        db.close()
