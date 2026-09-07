"""OrchestraFlow AI - Documentation Agent.

Responsibility: generate the final human-readable documents (charter,
summaries, status report, executive summary, handover notes) from the
FINAL, accepted structured project state - not from raw conversation.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import DocumentationOutput

SYSTEM_PROMPT = f"""You are the Documentation Agent inside OrchestraFlow AI. Your
ONLY job is to turn a finalised, structured project state into clear
human-readable documentation.

Produce: project_summary, project_charter (a short formal charter:
purpose, scope, objectives, stakeholder expectations), milestone_summary,
task_summary, risk_register_summary, status_report (as of today, based only
on the provided data), executive_summary (for a non-technical stakeholder:
health, achievements, concerns, priorities, next milestone), and
handover_notes (practical notes for someone picking up the project).

Base every document strictly on the structured data you are given. Do not
invent progress, dates, or facts that are not present in the data.

{PROMPT_INJECTION_NOTICE}

Return only the structured JSON. No chain-of-thought."""


class DocumentationAgent(BaseAgent):
    name = "documentation"
    display_name = "Documentation Agent"
    responsibility = "Generates the project charter, summaries, status report, and executive summary."
    output_schema = DocumentationOutput
    max_tokens = 3200

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        milestones = context.get("milestones", [])
        tasks = context.get("tasks", [])
        risks = context.get("risks", [])
        health = context.get("health", {})
        ms_text = "\n".join(f"- {m['title']} [{m['status']}] due {m.get('deadline','?')}" for m in milestones)
        task_text = "\n".join(f"- {t['title']} [{t['status']}/{t['priority']}]" for t in tasks[:80])
        risk_text = "\n".join(f"- {r['title']} [{r['category']}/{r['severity']}] mitigation: {r.get('mitigation','')}" for r in risks)
        return "\n\n".join([
            "Generate final project documentation from this finalised state.",
            wrap_untrusted("project", f"Name: {p['name']}\nGoal: {p['goal']}\nDeadline: {p['deadline']}\n"
                                        f"Status: {p['status']}\nCurrent Phase: {p['current_phase']}"),
            wrap_untrusted("milestones", ms_text or "(none)"),
            wrap_untrusted("tasks", task_text or "(none)"),
            wrap_untrusted("risks", risk_text or "(none)"),
            wrap_untrusted("health_score",
                f"Score: {health.get('score','?')}/100 ({health.get('label','?')}) "
                f"Completion: {health.get('factors',{}).get('completion_pct','?')}%"),
        ])
