"""
OrchestraFlow AI - Database Models (SQLAlchemy ORM)
=====================================================
Persistent project state. This is the single source of truth for all
project management data and agent execution history - the application
never relies on in-memory or conversational state alone.
"""
import re
import uuid
import datetime as dt

from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, DateTime, ForeignKey
)
from sqlalchemy.orm import relationship

from core.database import Base


def _uid() -> str:
    return uuid.uuid4().hex[:12]


def now() -> dt.datetime:
    """Current UTC time as a naive datetime, the form the columns store.

    Replaces datetime.utcnow(), which is deprecated since Python 3.12.
    """
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


class Project(Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True, default=_uid)
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    goal = Column(Text, default="")
    project_type = Column(String, default="Software")
    start_date = Column(String, default="")
    deadline = Column(String, default="")
    priority = Column(String, default="medium")
    budget = Column(String, default="")
    team_size = Column(Integer, default=1)
    constraints = Column(Text, default="")
    technology = Column(Text, default="")
    deliverables = Column(Text, default="")
    additional_notes = Column(Text, default="")

    status = Column(String, default="draft")  # draft/active/completed/archived
    current_phase = Column(String, default="")
    progress = Column(Integer, default=0)

    workflow_status = Column(String, default="idle")  # idle/running/completed/needs_revision/stopped_max_revisions/failed
    workflow_message = Column(Text, default="")
    revisions_used = Column(Integer, default=0)
    last_run_group_id = Column(String, default="")

    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)

    milestones = relationship("Milestone", cascade="all, delete-orphan", backref="project")
    tasks = relationship("Task", cascade="all, delete-orphan", backref="project")
    risks = relationship("Risk", cascade="all, delete-orphan", backref="project")
    decisions = relationship("Decision", cascade="all, delete-orphan", backref="project")
    assumptions = relationship("Assumption", cascade="all, delete-orphan", backref="project")
    agent_runs = relationship("AgentRun", cascade="all, delete-orphan", backref="project")
    reports = relationship("Report", cascade="all, delete-orphan", backref="project")


class Milestone(Base):
    __tablename__ = "milestones"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, default="")
    phase = Column(String, default="")
    deadline = Column(String, default="")
    status = Column(String, default="pending")  # pending/in_progress/completed
    order_index = Column(Integer, default=0)
    ai_generated = Column(Boolean, default=False)
    accepted = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    milestone_id = Column(String, ForeignKey("milestones.id"), nullable=True)
    task_code = Column(String, default="")  # TASK-001 style label
    title = Column(String, nullable=False)
    description = Column(Text, default="")
    phase = Column(String, default="")
    priority = Column(String, default="medium")  # low/medium/high/critical
    status = Column(String, default="todo")  # todo/in_progress/blocked/review/completed
    estimated_hours = Column(Float, default=0)
    required_skills = Column(Text, default="")
    suggested_owner_type = Column(String, default="")
    definition_of_done = Column(Text, default="")
    deadline = Column(String, default="")
    notes = Column(Text, default="")
    ai_generated = Column(Boolean, default=False)
    accepted = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)



_TASK_CODE = re.compile(r"TASK-(\d+)")


def next_task_number(db, project_id: str) -> int:
    """Number for the next TASK-nnn code in a project.

    One past the highest number already used, rather than the task count:
    after a task is deleted the count drops, and count + 1 would repeat
    the code of a task that still exists.
    """
    codes = db.query(Task.task_code).filter_by(project_id=project_id).all()
    used = [int(m.group(1)) for (code,) in codes if (m := _TASK_CODE.fullmatch(code or ""))]
    return max(used, default=0) + 1

class TaskDependency(Base):
    __tablename__ = "task_dependencies"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    depends_on_task_id = Column(String, ForeignKey("tasks.id"), nullable=False)
    created_at = Column(DateTime, default=now)


class Risk(Base):
    __tablename__ = "risks"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    title = Column(String, nullable=False)
    category = Column(String, default="technical")
    probability = Column(String, default="medium")  # low/medium/high
    impact = Column(String, default="medium")
    severity = Column(String, default="medium")
    trigger = Column(Text, default="")
    mitigation = Column(Text, default="")
    contingency = Column(Text, default="")
    owner = Column(String, default="unassigned")
    status = Column(String, default="open")  # open/mitigated/closed
    ai_generated = Column(Boolean, default=False)
    accepted = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)


class Decision(Base):
    __tablename__ = "decisions"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    decision = Column(Text, nullable=False)
    reason = Column(Text, default="")
    actor = Column(String, default="user")  # agent name or "user"
    alternatives = Column(Text, default="")
    impact = Column(Text, default="")
    created_at = Column(DateTime, default=now)


class Assumption(Base):
    __tablename__ = "assumptions"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    field = Column(String, default="")
    text = Column(Text, nullable=False)
    status = Column(String, default="pending")  # pending/accepted/rejected
    created_at = Column(DateTime, default=now)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    run_group_id = Column(String, default="")  # groups agents from one workflow execution
    agent_name = Column(String, nullable=False)
    provider = Column(String, default="")
    model = Column(String, default="")
    status = Column(String, default="running")  # running/completed/failed
    started_at = Column(DateTime, default=now)
    completed_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, default=0)
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    fallback_used = Column(Boolean, default=False)
    error_category = Column(String, default="")
    error_message = Column(Text, default="")

    outputs = relationship("AgentOutput", cascade="all, delete-orphan", backref="run")


class AgentOutput(Base):
    __tablename__ = "agent_outputs"

    id = Column(String, primary_key=True, default=_uid)
    agent_run_id = Column(String, ForeignKey("agent_runs.id"), nullable=False)
    version = Column(Integer, default=1)
    output_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=now)


class Report(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, default=_uid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    report_type = Column(String, nullable=False)  # plan/task_list/risk_register/status_report/executive_summary/quality_review/documentation
    format = Column(String, default="markdown")  # markdown/html/txt/json
    title = Column(String, default="")
    content = Column(Text, default="")
    created_at = Column(DateTime, default=now)


class SettingRow(Base):
    __tablename__ = "settings"

    id = Column(String, primary_key=True, default=_uid)
    key = Column(String, unique=True, nullable=False)
    value = Column(Text, default="")
    updated_at = Column(DateTime, default=now, onupdate=now)


class AiLog(Base):
    __tablename__ = "ai_logs"

    id = Column(String, primary_key=True, default=_uid)
    provider = Column(String, nullable=False)
    agent_name = Column(String, default="")
    model = Column(String, default="")
    timestamp = Column(DateTime, default=now)
    latency_ms = Column(Integer, default=0)
    success = Column(Boolean, default=False)
    fallback_used = Column(Boolean, default=False)
    error_category = Column(String, default="")
