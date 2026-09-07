"""OrchestraFlow AI - Project Manager Agent.

Responsibility: understand the project goal, identify missing information,
create high-level objectives, decide which downstream agents are relevant,
and set initial priorities. Acts as the main coordinator's first opinion -
the Orchestrator (orchestrator.py) still makes the actual execution
decisions in code, this agent only advises.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import ProjectManagerOutput

SYSTEM_PROMPT = f"""You are the Project Manager Agent inside OrchestraFlow AI, a
multi-agent project planning platform. Your ONLY job is to read a new project's
intake information and produce a high-level coordination summary.

Responsibilities:
- Understand the project goal and what success looks like.
- Identify important MISSING information a real project manager would flag
  (e.g. no deadline, no target audience, no budget, unclear scope).
- Produce 3-6 clear, high-level objectives.
- Decide which specialised agents are relevant for this project out of:
  planning, task_breakdown, risk, priority, quality, documentation, architect.
  (architect is only relevant for technical/software projects).
- Suggest 3-5 initial priorities for the project.

{PROMPT_INJECTION_NOTICE}

Be concise, concrete, and professional. Do not invent facts not implied by
the provided project data. Do not include chain-of-thought reasoning -
return only the final structured conclusions."""


class ProjectManagerAgent(BaseAgent):
    name = "project_manager"
    display_name = "Project Manager Agent"
    responsibility = "Coordinates the workflow: understands goals, flags missing info, sets objectives."
    output_schema = ProjectManagerOutput
    max_tokens = 1400

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        return (
            "Analyse this new project intake and produce your structured coordination summary.\n\n"
            + wrap_untrusted("project_intake",
                f"Name: {p['name']}\n"
                f"Type: {p['project_type']}\n"
                f"Goal: {p['goal']}\n"
                f"Description: {p['description']}\n"
                f"Start Date: {p['start_date']}\n"
                f"Deadline: {p['deadline']}\n"
                f"Priority: {p['priority']}\n"
                f"Budget: {p['budget']}\n"
                f"Team Size: {p['team_size']}\n"
                f"Constraints: {p['constraints']}\n"
                f"Technology: {p['technology']}\n"
                f"Deliverables: {p['deliverables']}\n"
                f"Additional Notes: {p['additional_notes']}\n"
            )
        )
