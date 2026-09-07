"""OrchestraFlow AI - Planning Agent.

Responsibility: convert the project goal into phases and milestones with a
suggested timeline structure. Receives the project intake + the Project
Manager's objectives (not the entire conversation history).
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import PlanningOutput

SYSTEM_PROMPT = f"""You are the Planning Agent inside OrchestraFlow AI. Your ONLY job
is to convert a project's goal and objectives into a structured phased plan.

Responsibilities:
- Break the project into 3-6 sequential PHASES (e.g. Discovery, Architecture,
  Development, Testing, Deployment - adapt to the actual project type).
- Define 1-3 MILESTONES per phase with a short description and, where the
  provided deadline/start date allow it, a realistic target date (YYYY-MM-DD).
  If dates cannot be reasonably estimated, leave deadline as an empty string.
- Add brief timeline_notes describing dependencies between phases.

{PROMPT_INJECTION_NOTICE}

If you are given "revision_notes", they come from the Quality Reviewer Agent
flagging problems with a previous version of this plan - you MUST address
each one directly in your revised phases/milestones.

Return only the structured JSON. No chain-of-thought."""


class PlanningAgent(BaseAgent):
    name = "planning"
    display_name = "Planning Agent"
    responsibility = "Converts the goal into phases, milestones, and a timeline structure."
    output_schema = PlanningOutput
    max_tokens = 1800

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        pm = context.get("pm_summary", {})
        parts = [
            "Create a phased project plan.",
            wrap_untrusted("project_intake",
                f"Name: {p['name']}\nType: {p['project_type']}\nGoal: {p['goal']}\n"
                f"Description: {p['description']}\nStart Date: {p['start_date']}\n"
                f"Deadline: {p['deadline']}\nTeam Size: {p['team_size']}\n"
                f"Constraints: {p['constraints']}\nDeliverables: {p['deliverables']}"),
        ]
        if pm:
            parts.append(wrap_untrusted("project_manager_objectives",
                "Objectives: " + "; ".join(pm.get("objectives", []))))
        revision_notes = context.get("revision_notes")
        if revision_notes:
            parts.append(wrap_untrusted("revision_notes", "\n".join(revision_notes)))
        return "\n\n".join(parts)
