"""
OrchestraFlow AI - Pydantic Schemas
=====================================
Two families of schemas live here:

1. API schemas - request/response shapes for the REST API (loose,
   user-editable project-management data).
2. Agent structured-output schemas - strict, validated shapes that every
   AI agent MUST return. If a model's raw response does not validate
   against these schemas, the provider layer retries once, then falls
   back to the next configured AI provider. This is what makes agent
   output "structured & validated" rather than free-form text scraping.
"""
from __future__ import annotations
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


# =====================================================================
# API SCHEMAS
# =====================================================================

class ProjectCreate(BaseModel):
    name: str
    description: str = ""
    goal: str = ""
    project_type: str = "Software"
    start_date: str = ""
    deadline: str = ""
    priority: str = "medium"
    budget: str = ""
    team_size: int = 1
    constraints: str = ""
    technology: str = ""
    deliverables: str = ""
    additional_notes: str = ""


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    goal: Optional[str] = None
    project_type: Optional[str] = None
    start_date: Optional[str] = None
    deadline: Optional[str] = None
    priority: Optional[str] = None
    budget: Optional[str] = None
    team_size: Optional[int] = None
    constraints: Optional[str] = None
    technology: Optional[str] = None
    deliverables: Optional[str] = None
    additional_notes: Optional[str] = None
    status: Optional[str] = None
    current_phase: Optional[str] = None


class MilestoneCreate(BaseModel):
    title: str
    description: str = ""
    phase: str = ""
    deadline: str = ""
    status: str = "pending"
    order_index: int = 0


class MilestoneUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    phase: Optional[str] = None
    deadline: Optional[str] = None
    status: Optional[str] = None
    order_index: Optional[int] = None


class TaskCreate(BaseModel):
    title: str
    description: str = ""
    milestone_id: Optional[str] = None
    phase: str = ""
    priority: str = "medium"
    status: str = "todo"
    estimated_hours: float = 0
    required_skills: str = ""
    suggested_owner_type: str = ""
    definition_of_done: str = ""
    deadline: str = ""
    notes: str = ""
    dependencies: List[str] = Field(default_factory=list)  # task ids this task depends on


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    milestone_id: Optional[str] = None
    phase: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    estimated_hours: Optional[float] = None
    required_skills: Optional[str] = None
    suggested_owner_type: Optional[str] = None
    definition_of_done: Optional[str] = None
    deadline: Optional[str] = None
    notes: Optional[str] = None


class RiskCreate(BaseModel):
    title: str
    category: str = "technical"
    probability: str = "medium"
    impact: str = "medium"
    severity: str = "medium"
    trigger: str = ""
    mitigation: str = ""
    contingency: str = ""
    owner: str = "unassigned"
    status: str = "open"


class RiskUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    probability: Optional[str] = None
    impact: Optional[str] = None
    severity: Optional[str] = None
    trigger: Optional[str] = None
    mitigation: Optional[str] = None
    contingency: Optional[str] = None
    owner: Optional[str] = None
    status: Optional[str] = None


class DecisionCreate(BaseModel):
    decision: str
    reason: str = ""
    actor: str = "user"
    alternatives: str = ""
    impact: str = ""


class DependencyCreate(BaseModel):
    depends_on_task_id: str


class ReportGenerate(BaseModel):
    report_type: Literal[
        "project_plan", "task_list", "risk_register", "status_report",
        "executive_summary", "quality_review", "documentation", "project_charter",
    ]
    format: Literal["markdown", "html", "txt", "json"] = "markdown"


class ProviderConfigUpdate(BaseModel):
    agent_name: str
    provider: str  # openai / anthropic / gemini / auto


# =====================================================================
# AGENT STRUCTURED OUTPUT SCHEMAS
# (What every agent MUST return - validated with Pydantic)
# =====================================================================

class ProjectManagerOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project_summary: str
    objectives: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    required_agents: List[str] = Field(default_factory=list)
    initial_priorities: List[str] = Field(default_factory=list)


class PhaseItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str
    description: str = ""
    order: int = 0


class MilestoneItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str
    description: str = ""
    phase: str = ""
    deadline: str = ""
    order: int = 0


class PlanningOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    phases: List[PhaseItem] = Field(default_factory=list)
    milestones: List[MilestoneItem] = Field(default_factory=list)
    timeline_notes: str = ""


class TaskItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str  # batch-local id e.g. TASK-001, remapped to DB id by orchestrator
    title: str
    description: str = ""
    phase: str = ""
    milestone_title: str = ""
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    dependencies: List[str] = Field(default_factory=list)  # batch-local ids
    estimated_hours: float = 4
    required_skills: List[str] = Field(default_factory=list)
    suggested_owner_type: str = ""
    definition_of_done: str = ""


class TaskBreakdownOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    tasks: List[TaskItem] = Field(default_factory=list)


class RiskItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    risk: str
    category: Literal[
        "technical", "timeline", "resource", "budget",
        "dependency", "security", "scope"
    ] = "technical"
    probability: Literal["low", "medium", "high"] = "medium"
    impact: Literal["low", "medium", "high"] = "medium"
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    trigger: str = ""
    mitigation: str = ""
    contingency: str = ""


class RiskAnalysisOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    risks: List[RiskItem] = Field(default_factory=list)


class PriorityOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    summary: str = ""
    resource_notes: List[str] = Field(default_factory=list)
    recommended_focus: List[str] = Field(default_factory=list)


class QualityProblem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    issue: str
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    area: str = "general"


class QualityReviewOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    strengths: List[str] = Field(default_factory=list)
    problems: List[QualityProblem] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    approval_status: Literal["approved", "approved_with_changes", "needs_revision"] = "approved"
    summary: str = ""


class DocumentationOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project_summary: str = ""
    project_charter: str = ""
    milestone_summary: str = ""
    task_summary: str = ""
    risk_register_summary: str = ""
    status_report: str = ""
    executive_summary: str = ""
    handover_notes: str = ""


class ArchitectOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    technology_stack: List[str] = Field(default_factory=list)
    architecture_overview: str = ""
    services: List[str] = Field(default_factory=list)
    database: str = ""
    apis: List[str] = Field(default_factory=list)
    deployment: str = ""
    security: List[str] = Field(default_factory=list)
    testing_strategy: str = ""
    dependencies: List[str] = Field(default_factory=list)
