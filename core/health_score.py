"""
OrchestraFlow AI - Deterministic Project Health Score
========================================================
The health score is calculated entirely from real project data using a
transparent, fixed formula. AI agents may explain the score in plain
language, but they never invent or override the number itself.
"""
from __future__ import annotations
import datetime as dt
from typing import List


def _is_overdue(deadline_str: str, status: str) -> bool:
    if not deadline_str or status == "completed":
        return False
    try:
        deadline = dt.datetime.fromisoformat(deadline_str[:10])
    except Exception:
        return False
    return deadline.date() < dt.date.today()


def compute_health_score(tasks: List[dict], milestones: List[dict], risks: List[dict]) -> dict:
    total_tasks = len(tasks)
    completed_tasks = len([t for t in tasks if t.get("status") == "completed"])
    blocked_tasks = len([t for t in tasks if t.get("status") == "blocked"])
    overdue_tasks = len([t for t in tasks if _is_overdue(t.get("deadline", ""), t.get("status", ""))])

    overdue_milestones = len([m for m in milestones if _is_overdue(m.get("deadline", ""), m.get("status", ""))])
    delayed_milestones = overdue_milestones

    open_high_risks = len([
        r for r in risks
        if r.get("status") == "open" and r.get("severity") in ("high", "critical")
    ])

    completion_pct = round((completed_tasks / total_tasks) * 100, 1) if total_tasks else 0.0

    # Deterministic scoring formula (0-100, higher is healthier)
    score = 100.0
    score -= min(30, blocked_tasks * 5)
    score -= min(25, overdue_tasks * 4)
    score -= min(20, delayed_milestones * 6)
    score -= min(25, open_high_risks * 7)
    # completion bonus/penalty: projects far behind with low completion lose a little more
    if total_tasks and completion_pct < 20 and total_tasks > 5:
        score -= 5
    score = max(0.0, min(100.0, round(score, 1)))

    if score >= 80:
        label = "healthy"
    elif score >= 55:
        label = "at_risk"
    else:
        label = "critical"

    return {
        "score": score,
        "label": label,
        "factors": {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "completion_pct": completion_pct,
            "blocked_tasks": blocked_tasks,
            "overdue_tasks": overdue_tasks,
            "delayed_milestones": delayed_milestones,
            "open_high_risks": open_high_risks,
        },
    }
