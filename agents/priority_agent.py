"""OrchestraFlow AI - Resource & Priority Agent.

Responsibility: qualitative resourcing advice ONLY. All graph/priority
CALCULATIONS (execution order, blocked tasks, critical path, bottlenecks,
parallel groups) are computed deterministically in
core/dependency_engine.py and handed to this agent as already-computed
facts - the agent explains/annotates them, it never invents them.
"""
from agents.base import BaseAgent, PROMPT_INJECTION_NOTICE, wrap_untrusted
from core.schemas import PriorityOutput

SYSTEM_PROMPT = f"""You are the Resource & Priority Agent inside OrchestraFlow AI.
You are given ALREADY-COMPUTED, deterministic dependency-graph facts (critical
path, bottleneck tasks, parallel task groups, blocked tasks) - these numbers
come from real graph algorithms, not from you. Do not recompute or contradict
them.

Your ONLY job is to add qualitative resourcing judgement on top of those facts:
- resource_notes: practical notes about whether the team size can realistically
  support the parallel work identified (e.g. "3 tasks are ready in parallel but
  the team has only 2 people - expect queuing on one of them").
- recommended_focus: 3-6 concrete recommendations on what to prioritise first
  and why, referencing the given critical path / bottlenecks by name.
- summary: one short paragraph summarising the resourcing picture.

{PROMPT_INJECTION_NOTICE}

Return only the structured JSON. No chain-of-thought."""


class PriorityAgent(BaseAgent):
    name = "priority"
    display_name = "Resource & Priority Agent"
    responsibility = "Adds resourcing judgement on top of deterministic dependency-graph analysis."
    output_schema = PriorityOutput
    max_tokens = 1200

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def build_user_prompt(self, context: dict) -> str:
        p = context["project"]
        graph = context.get("graph_summary", {})
        return "\n\n".join([
            "Add resourcing judgement to this deterministic dependency analysis.",
            wrap_untrusted("team_context", f"Team Size: {p['team_size']}\nDeadline: {p['deadline']}"),
            wrap_untrusted("deterministic_graph_facts",
                f"Ready to start now: {graph.get('ready_tasks', [])}\n"
                f"Currently blocked: {graph.get('blocked_tasks', [])}\n"
                f"Critical path (task ids, in order): {graph.get('critical_path', [])}\n"
                f"Critical path total hours: {graph.get('critical_path_hours', 0)}\n"
                f"Bottleneck tasks (many dependents): {graph.get('bottlenecks', [])}\n"
                f"Parallel-eligible task groups: {graph.get('parallel_groups', [])}\n"
                f"Circular dependencies detected & removed: {graph.get('cycles', [])}"),
        ])
