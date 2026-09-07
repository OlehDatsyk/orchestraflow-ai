"""OrchestraFlow AI - Technical Architect Agent (optional).

Responsibility: only runs for technical/software projects. Suggests a
technology stack, architecture, and deployment/security/testing approach.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import ArchitectOutput

SYSTEM_PROMPT = f"""You are the Technical Architect Agent inside OrchestraFlow AI.
You only run for technical/software projects. Your ONLY job is to propose a
pragmatic technical architecture.

Provide: technology_stack, architecture_overview (short paragraph),
services (list of major components/services), database (recommendation +
why), apis (list of key APIs/integrations needed), deployment (recommended
approach), security (list of key considerations), testing_strategy, and
dependencies (key third-party dependencies/services).

Favor simple, proven, lightweight technology choices over unnecessary
complexity, appropriate to the stated team size and timeline.

{PROMPT_INJECTION_NOTICE}

Return only the structured JSON. No chain-of-thought."""


class ArchitectAgent(BaseAgent):
    name = "architect"
    display_name = "Technical Architect Agent"
    responsibility = "Proposes technology stack and architecture for technical projects."
    output_schema = ArchitectOutput
    max_tokens = 1800

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        return "\n\n".join([
            "Propose a technical architecture for this project.",
            wrap_untrusted("project_context",
                f"Goal: {p['goal']}\nDescription: {p['description']}\n"
                f"Technology preferences: {p['technology']}\nTeam Size: {p['team_size']}\n"
                f"Deliverables: {p['deliverables']}\nConstraints: {p['constraints']}"),
        ])
