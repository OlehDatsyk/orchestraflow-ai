"""OrchestraFlow AI - Task Breakdown Agent.

Responsibility: break the plan's milestones into concrete, estimable tasks
with dependencies, effort, required skills, and a definition of done.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import TaskBreakdownOutput

SYSTEM_PROMPT = f"""You are the Task Breakdown Agent inside OrchestraFlow AI. Your
ONLY job is to break project milestones into concrete, actionable tasks.

Responsibilities:
- For each milestone provided, generate 2-6 tasks (do not exceed the total
  task budget you are given).
- Each task needs: a batch-local id like "TASK-001" (unique within your
  response), title, description, phase, milestone_title (must match one of
  the given milestone titles exactly), priority (low/medium/high/critical),
  dependencies (list of OTHER batch-local task ids this task depends on -
  only reference ids you yourself defined, and avoid cycles), estimated_hours
  (a realistic number), required_skills (list), suggested_owner_type (e.g.
  "Backend Engineer", "Designer", "QA Engineer"), and definition_of_done.

{PROMPT_INJECTION_NOTICE}

If given "revision_notes" from the Quality Reviewer, address each one (e.g.
add missing testing/documentation/deployment tasks it flagged).

Return only the structured JSON. No chain-of-thought."""


class TaskBreakdownAgent(BaseAgent):
    name = "task_breakdown"
    display_name = "Task Breakdown Agent"
    responsibility = "Breaks milestones into concrete tasks with effort, skills, and dependencies."
    output_schema = TaskBreakdownOutput
    max_tokens = 3000

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        milestones = context.get("milestones", [])
        budget = context.get("task_budget", 30)
        ms_text = "\n".join(f"- [{m.get('phase','')}] {m['title']}: {m.get('description','')}" for m in milestones)
        parts = [
            f"Generate up to {budget} tasks total covering the milestones below.",
            wrap_untrusted("milestones", ms_text or "(no milestones provided)"),
            wrap_untrusted("project_context",
                f"Project Type: {context['project']['project_type']}\n"
                f"Technology: {context['project']['technology']}\n"
                f"Team Size: {context['project']['team_size']}"),
        ]
        revision_notes = context.get("revision_notes")
        if revision_notes:
            parts.append(wrap_untrusted("revision_notes", "\n".join(revision_notes)))
        return "\n\n".join(parts)
