"""OrchestraFlow AI - Quality Reviewer Agent.

Responsibility: review the combined plan (milestones + tasks + risks) for
gaps and issue an approval status that drives the orchestrator's revision
loop.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import QualityReviewOutput

SYSTEM_PROMPT = f"""You are the Quality Reviewer Agent inside OrchestraFlow AI. Your
ONLY job is to critically review a combined project plan (milestones + tasks
+ risks) for gaps, BEFORE it is finalised.

Check specifically for: missing tasks, unrealistic timeline given the stated
deadline/team size, dependency problems, duplicated tasks, unclear
deliverables, missing testing coverage, missing documentation tasks, missing
security considerations, and missing deployment/release tasks.

Return: strengths (what's good), problems (list of {{issue, severity, area}}),
recommendations (concrete fixes), approval_status, and a one-paragraph summary.

approval_status must be exactly one of:
- "approved": plan is solid, no material gaps.
- "approved_with_changes": minor issues exist but do not require a re-plan;
  they can be fixed by the user directly.
- "needs_revision": material gaps exist (e.g. no testing tasks at all, no
  deployment plan, unrealistic timeline) that should be sent back to
  Planning/Task Breakdown for another pass.

Be genuinely critical - do not rubber-stamp everything as approved.

{PROMPT_INJECTION_NOTICE}

Return only the structured JSON. No chain-of-thought."""


class QualityAgent(BaseAgent):
    name = "quality"
    display_name = "Quality Reviewer Agent"
    responsibility = "Reviews the combined plan for gaps and issues an approval status."
    output_schema = QualityReviewOutput
    max_tokens = 1800

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        milestones = context.get("milestones", [])
        tasks = context.get("tasks", [])
        risks = context.get("risks", [])
        ms_text = "\n".join(f"- {m['title']} [{m.get('phase','')}] due {m.get('deadline','?')}" for m in milestones)
        task_text = "\n".join(f"- {t['title']} [{t['priority']}] phase={t.get('phase','')}" for t in tasks[:60])
        risk_text = "\n".join(f"- {r['title']} [{r['category']}/{r['severity']}]" for r in risks)
        return "\n\n".join([
            "Review this combined project plan critically.",
            wrap_untrusted("project_context",
                f"Goal: {p['goal']}\nDeadline: {p['deadline']}\nTeam Size: {p['team_size']}"),
            wrap_untrusted("milestones", ms_text or "(none)"),
            wrap_untrusted("tasks", task_text or "(none)"),
            wrap_untrusted("risks", risk_text or "(none)"),
        ])
