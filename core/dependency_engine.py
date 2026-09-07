"""
OrchestraFlow AI - Deterministic Dependency Engine
=====================================================
Graph relationships (cycles, blocked tasks, ready tasks, critical path,
topological execution order) are computed with plain, deterministic code -
never delegated to an LLM. This keeps project-critical calculations
reliable, explainable, and reproducible.
"""
from __future__ import annotations
from typing import Dict, List, Set, Tuple
from collections import defaultdict, deque


class DependencyGraph:
    """
    tasks: list of dicts with at least {id, title, status, estimated_hours, priority}
    edges: list of (task_id, depends_on_task_id) tuples
    """

    def __init__(self, tasks: List[dict], edges: List[Tuple[str, str]]):
        self.tasks = {t["id"]: t for t in tasks}
        self.edges = [e for e in edges if e[0] in self.tasks and e[1] in self.tasks]
        self.deps: Dict[str, Set[str]] = defaultdict(set)      # task -> set(depends on)
        self.dependents: Dict[str, Set[str]] = defaultdict(set)  # task -> set(tasks that depend on it)
        for task_id, dep_id in self.edges:
            self.deps[task_id].add(dep_id)
            self.dependents[dep_id].add(task_id)

    # ---------------------------------------------------------------
    def detect_cycles(self) -> List[List[str]]:
        """Return a list of cycles (each a list of task ids) using DFS."""
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {tid: WHITE for tid in self.tasks}
        cycles: List[List[str]] = []
        stack_path: List[str] = []

        def dfs(node: str):
            color[node] = GRAY
            stack_path.append(node)
            for nxt in self.deps.get(node, []):
                if color.get(nxt, WHITE) == WHITE:
                    dfs(nxt)
                elif color.get(nxt) == GRAY:
                    # found a cycle - slice the path from nxt onward
                    if nxt in stack_path:
                        idx = stack_path.index(nxt)
                        cycles.append(stack_path[idx:] + [nxt])
            stack_path.pop()
            color[node] = BLACK

        for tid in self.tasks:
            if color[tid] == WHITE:
                dfs(tid)
        return cycles

    def remove_edges_in_cycles(self) -> List[Tuple[str, str]]:
        """Break cycles by removing the last edge that closes each cycle.
        Returns the list of removed (task_id, depends_on_task_id) edges."""
        removed = []
        cycles = self.detect_cycles()
        while cycles:
            cyc = cycles[0]
            # remove edge cyc[-2] -> cyc[-1] (closing edge)
            a, b = cyc[-2], cyc[-1]
            if b in self.deps.get(a, set()):
                self.deps[a].discard(b)
                self.dependents[b].discard(a)
                self.edges = [e for e in self.edges if e != (a, b)]
                removed.append((a, b))
            cycles = self.detect_cycles()
        return removed

    # ---------------------------------------------------------------
    def topological_order(self) -> List[str]:
        """Kahn's algorithm. Assumes cycles already removed."""
        indegree = {tid: len(self.deps.get(tid, [])) for tid in self.tasks}
        queue = deque([tid for tid, d in indegree.items() if d == 0])
        order = []
        indegree_copy = dict(indegree)
        while queue:
            node = queue.popleft()
            order.append(node)
            for dep_node in self.dependents.get(node, []):
                indegree_copy[dep_node] -= 1
                if indegree_copy[dep_node] == 0:
                    queue.append(dep_node)
        return order

    # ---------------------------------------------------------------
    def blocked_tasks(self) -> List[str]:
        """A task is blocked if any dependency is not completed."""
        blocked = []
        for tid, task in self.tasks.items():
            if task.get("status") == "completed":
                continue
            deps = self.deps.get(tid, set())
            if any(self.tasks.get(d, {}).get("status") != "completed" for d in deps):
                blocked.append(tid)
        return blocked

    def ready_tasks(self) -> List[str]:
        """Ready = not completed, all dependencies completed."""
        ready = []
        for tid, task in self.tasks.items():
            if task.get("status") in ("completed",):
                continue
            deps = self.deps.get(tid, set())
            if all(self.tasks.get(d, {}).get("status") == "completed" for d in deps):
                ready.append(tid)
        return ready

    # ---------------------------------------------------------------
    def critical_path(self) -> Tuple[List[str], float]:
        """Longest path by estimated_hours through the dependency DAG.
        Returns (task_id_sequence, total_hours)."""
        order = self.topological_order()
        best_finish: Dict[str, float] = {}
        best_prev: Dict[str, str] = {}

        for tid in order:
            hours = float(self.tasks.get(tid, {}).get("estimated_hours") or 0)
            deps = self.deps.get(tid, set())
            if not deps:
                best_finish[tid] = hours
            else:
                # start after the latest-finishing dependency
                prev_finish = 0.0
                prev_task = None
                for d in deps:
                    f = best_finish.get(d, 0.0)
                    if f >= prev_finish:
                        prev_finish = f
                        prev_task = d
                best_finish[tid] = prev_finish + hours
                if prev_task:
                    best_prev[tid] = prev_task

        if not best_finish:
            return [], 0.0

        end_task = max(best_finish, key=lambda k: best_finish[k])
        total = best_finish[end_task]
        path = [end_task]
        cur = end_task
        while cur in best_prev:
            cur = best_prev[cur]
            path.append(cur)
        path.reverse()
        return path, total

    def bottlenecks(self) -> List[str]:
        """Tasks with more than 2 direct dependents are potential bottlenecks."""
        return [tid for tid, dependents in self.dependents.items() if len(dependents) > 2]

    def parallel_groups(self) -> List[List[str]]:
        """Group tasks that share the same 'depth' in the dependency graph -
        these can in principle be worked on in parallel."""
        order = self.topological_order()
        depth: Dict[str, int] = {}
        for tid in order:
            deps = self.deps.get(tid, set())
            depth[tid] = 0 if not deps else 1 + max(depth.get(d, 0) for d in deps)
        groups: Dict[int, List[str]] = defaultdict(list)
        for tid, d in depth.items():
            groups[d].append(tid)
        return [groups[k] for k in sorted(groups.keys())]

    def summary(self) -> dict:
        cycles = self.detect_cycles()
        return {
            "cycles": cycles,
            "has_cycles": bool(cycles),
            "blocked_tasks": self.blocked_tasks(),
            "ready_tasks": self.ready_tasks(),
            "critical_path": self.critical_path()[0],
            "critical_path_hours": self.critical_path()[1],
            "bottlenecks": self.bottlenecks(),
            "parallel_groups": self.parallel_groups(),
            "topological_order": self.topological_order(),
        }
