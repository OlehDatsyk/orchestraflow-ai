"""OrchestraFlow AI - Risk Analyst Agent.

Responsibility: analyse technical, timeline, resource, budget, dependency,
security, and scope risks. Never claims certainty about outcomes.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import RiskAnalysisOutput

SYSTEM_PROMPT = f"""You are the Risk Analyst Agent inside OrchestraFlow AI. Your
ONLY job is to identify realistic project risks across these categories:
technical, timeline, resource, budget, dependency, security, scope.

For each risk provide: risk (short description), category, probability
(low/medium/high), impact (low/medium/high), severity (low/medium/high/critical),
trigger (what would cause it), mitigation (proactive step), and contingency
(what to do if it happens anyway).

Identify 5-10 risks total, covering as many relevant categories as apply to
this specific project - do not force categories that clearly do not apply.

IMPORTANT: Never claim certainty about future outcomes. Use calibrated,
probabilistic language (e.g. "may", "could", "is likely to") rather than
definitive claims.

{PROMPT_INJECTION_NOTICE}

Return only the structured JSON. No chain-of-thought."""


class RiskAgent(BaseAgent):
    name = "risk"
    display_name = "Risk Analyst Agent"
    responsibility = "Identifies technical, timeline, resource, budget, dependency, security, and scope risks."
    output_schema = RiskAnalysisOutput
    max_tokens = 2200

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        milestones = context.get("milestones", [])
        tasks = context.get("tasks", [])
        ms_text = "\n".join(f"- {m['title']} ({m.get('deadline','no date')})" for m in milestones)
        task_text = "\n".join(
            f"- {t['title']} [{t['priority']}] ~{t['estimated_hours']}h" for t in tasks[:40]
        )
        return "\n\n".join([
            "Analyse this project for risks.",
            wrap_untrusted("project_context",
                f"Goal: {p['goal']}\nDeadline: {p['deadline']}\nBudget: {p['budget']}\n"
                f"Team Size: {p['team_size']}\nConstraints: {p['constraints']}\n"
                f"Technology: {p['technology']}"),
            wrap_untrusted("milestones", ms_text or "(none)"),
            wrap_untrusted("tasks_sample", task_text or "(none)"),
        ])
