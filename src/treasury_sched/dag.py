"""Chapters 3 and 12: DAG topological sort, CPM slack, cycle path reporting, and trigger rules."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class TaskNode:
    task_id: str
    duration_min: int
    deps: tuple[str, ...] = ()
    optional_deps: tuple[str, ...] = ()
    trigger_rule: str = "all_success"  # "all_success", "all_done", "none_failed_min_one_success"


class CycleDetectedError(ValueError):
    def __init__(self, cycle_path: list[str]) -> None:
        self.cycle_path = cycle_path
        super().__init__(f"Cyclic catalogue dependency rejected: {' -> '.join(cycle_path)}")


def detect_cycle(nodes: dict[str, TaskNode]) -> Optional[list[str]]:
    """Return an explicit cycle path [A, B, ..., A] if a cycle exists, else None."""
    state: dict[str, int] = {k: 0 for k in nodes}  # 0=unvisited, 1=visiting, 2=done
    parent: dict[str, Optional[str]] = {}

    def dfs(u: str) -> Optional[list[str]]:
        state[u] = 1
        # Traverse prerequisite edges u -> dep (or downstream edges). Here follow dep -> u.
        for dep in nodes[u].deps:
            if dep not in nodes:
                raise KeyError(f"Unknown predecessor {dep!r} referenced by {u!r}")
            if state[dep] == 1:
                path = [dep, u]
                cur = parent.get(u)
                while cur is not None and cur != dep:
                    path.append(cur)
                    cur = parent.get(cur)
                path.append(dep)
                path.reverse()
                return path
            if state[dep] == 0:
                parent[dep] = u
                found = dfs(dep)
                if found:
                    return found
        state[u] = 2
        return None

    for node_id in sorted(nodes):
        if state[node_id] == 0:
            parent[node_id] = None
            cyc = dfs(node_id)
            if cyc:
                return cyc
    return None


def topological_sort(nodes: dict[str, TaskNode]) -> list[str]:
    """Kahn's deterministic topological sort; raises CycleDetectedError with exact path on cycle."""
    cycle = detect_cycle(nodes)
    if cycle is not None:
        raise CycleDetectedError(cycle)

    in_degree: dict[str, int] = {k: len(v.deps) for k, v in nodes.items()}
    children: dict[str, list[str]] = {k: [] for k in nodes}
    for task_id, node in nodes.items():
        for d in node.deps:
            children[d].append(task_id)

    ready = sorted(k for k, deg in in_degree.items() if deg == 0)
    queue = deque(ready)
    order: list[str] = []
    while queue:
        u = queue.popleft()
        order.append(u)
        newly_ready = []
        for child in children[u]:
            in_degree[child] -= 1
            if in_degree[child] == 0:
                newly_ready.append(child)
        for nxt in sorted(newly_ready):
            queue.append(nxt)
    return order


def critical_path_metrics(
    nodes: dict[str, TaskNode], deadline_min: Optional[int] = None
) -> dict[str, dict[str, int | bool]]:
    """Compute ES, EF, LS, LF, and total float for an infinite-worker DAG."""
    order = topological_sort(nodes)
    es: dict[str, int] = {}
    ef: dict[str, int] = {}
    for u in order:
        es[u] = max((ef[d] for d in nodes[u].deps), default=0)
        ef[u] = es[u] + nodes[u].duration_min

    horizon = deadline_min if deadline_min is not None else max(ef.values(), default=0)
    children: dict[str, list[str]] = {k: [] for k in nodes}
    for task_id, node in nodes.items():
        for d in node.deps:
            children[d].append(task_id)

    ls: dict[str, int] = {}
    lf: dict[str, int] = {}
    for u in reversed(order):
        lf[u] = min((ls[c] for c in children[u]), default=horizon)
        ls[u] = lf[u] - nodes[u].duration_min

    result: dict[str, dict[str, int | bool]] = {}
    for u in order:
        flt = ls[u] - es[u]
        result[u] = {
            "duration": nodes[u].duration_min,
            "ES": es[u],
            "EF": ef[u],
            "LS": ls[u],
            "LF": lf[u],
            "float": flt,
            "critical": flt <= 0,
        }
    return result


def single_worker_schedule(nodes: dict[str, TaskNode]) -> list[dict[str, int | str]]:
    """Recalculate execution timeline when all tasks share a single serial worker."""
    order = topological_sort(nodes)
    clock = 0
    schedule: list[dict[str, int | str]] = []
    for u in order:
        start = clock
        end = start + nodes[u].duration_min
        schedule.append({"task_id": u, "start": start, "end": end, "duration": nodes[u].duration_min})
        clock = end
    return schedule


def evaluate_trigger_admission(
    node: TaskNode,
    upstream_outcomes: dict[str, str],
    entity: str,
    interval: str,
    current_versions: dict[str, str],
) -> dict[str, object]:
    """Chapter 12: Separate upstream completion from business eligibility and explain blocked reasons."""
    missing_or_failed = []
    for dep in node.deps:
        status = upstream_outcomes.get(dep, "missing")
        if dep in node.optional_deps and status == "skipped":
            continue
        if status != "published":
            missing_or_failed.append((dep, status))

    if node.trigger_rule == "all_done":
        # Demonstrates Airflow-style all_done leaf trap: runs even when upstream failed!
        all_finished = all(
            upstream_outcomes.get(dep, "missing") in {"published", "failed", "skipped"}
            for dep in node.deps
        )
        return {
            "task_id": node.task_id,
            "admitted": all_finished,
            "masks_upstream_failure": bool(all_finished and missing_or_failed),
            "upstream_failures": missing_or_failed,
            "blocked_reason": None
            if all_finished
            else f"Waiting for terminal status on {missing_or_failed}",
        }

    if missing_or_failed:
        first_dep, first_status = missing_or_failed[0]
        return {
            "task_id": node.task_id,
            "admitted": False,
            "masks_upstream_failure": False,
            "blocked_reason": (
                f"Blocked: predecessor={first_dep} status={first_status} "
                f"entity={entity} interval={interval} "
                f"current_version={current_versions.get(first_dep, 'none')} "
                f"next_event=await_certified_publication({first_dep})"
            ),
        }

    return {
        "task_id": node.task_id,
        "admitted": True,
        "masks_upstream_failure": False,
        "blocked_reason": None,
    }


def affected_descendants(nodes: dict[str, TaskNode], repaired_node: str) -> list[str]:
    """Return only the repaired node and its transitive descendants in topological order."""
    order = topological_sort(nodes)
    affected = {repaired_node}
    for u in order:
        if any(d in affected for d in nodes[u].deps):
            affected.add(u)
    return [u for u in order if u in affected]
