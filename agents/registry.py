"""OrchestraFlow AI - Agent Registry.

A single place that lists every available agent instance. Used by the
orchestrator, the Agents API endpoints, and the AI Providers page.
"""
from agents.project_manager import ProjectManagerAgent
from agents.planner import PlanningAgent
from agents.task_agent import TaskBreakdownAgent
from agents.risk_agent import RiskAgent
from agents.priority_agent import PriorityAgent
from agents.quality_agent import QualityAgent
from agents.documentation_agent import DocumentationAgent
from agents.architect_agent import ArchitectAgent

AGENT_CLASSES = {
    "project_manager": ProjectManagerAgent,
    "planning": PlanningAgent,
    "task_breakdown": TaskBreakdownAgent,
    "risk": RiskAgent,
    "priority": PriorityAgent,
    "quality": QualityAgent,
    "documentation": DocumentationAgent,
    "architect": ArchitectAgent,
}

AGENT_ORDER = [
    "project_manager", "planning", "task_breakdown", "risk",
    "priority", "quality", "documentation", "architect",
]


def get_agent(name: str):
    cls = AGENT_CLASSES.get(name)
    return cls() if cls else None


def list_agents():
    return [get_agent(n) for n in AGENT_ORDER]
