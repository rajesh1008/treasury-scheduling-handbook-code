"""Chapters 11 and 20: Queueing counterexample, Little's law boundaries, FIFO/EDF/quotas, and scheduling economics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class QueuedJob:
    job_id: str
    group: str  # "close" or "backfill" or "self_service"
    arrival_min: float
    service_min: float
    deadline_min: float


@dataclass(frozen=True)
class JobRunMetric:
    job_id: str
    group: str
    arrival_min: float
    start_min: float
    finish_min: float
    wait_min: float
    service_min: float
    deadline_min: float
    lateness_min: float  # max(0, finish - deadline)


def two_order_deadline_counterexample() -> dict[str, dict[str, object]]:
    """Chapter 11 opening counterexample: identical mean service (5.0) & mean wait (2.5), opposite SLA outcome."""
    close_job = QueuedJob("close", "close", 0.0, 5.0, 6.0)
    replay_job = QueuedJob("replay", "backfill", 0.0, 5.0, 20.0)

    def run_order(order: list[QueuedJob]) -> dict[str, object]:
        t = 0.0
        rows: list[JobRunMetric] = []
        for job in order:
            start = max(t, job.arrival_min)
            finish = start + job.service_min
            wait = start - job.arrival_min
            late = max(0.0, finish - job.deadline_min)
            rows.append(
                JobRunMetric(
                    job.job_id, job.group, job.arrival_min, start, finish, wait,
                    job.service_min, job.deadline_min, late
                )
            )
            t = finish
        return {
            "mean_service_min": sum(r.service_min for r in rows) / len(rows),
            "mean_wait_min": sum(r.wait_min for r in rows) / len(rows),
            "deadline_misses": sum(1 for r in rows if r.lateness_min > 0),
            "close_finish_min": next(r.finish_min for r in rows if r.job_id == "close"),
            "close_lateness_min": next(r.lateness_min for r in rows if r.job_id == "close"),
            "rows": rows,
        }

    return {
        "replay_first": run_order([replay_job, close_job]),
        "close_first": run_order([close_job, replay_job]),
    }


def simulate_queue_policy(
    jobs: list[QueuedJob],
    workers: int,
    policy: Literal["fifo", "edf", "protected_quota"],
    close_reserved_workers: int = 1,
    horizon_min: float = 120.0,
) -> dict[str, object]:
    """Deterministic multi-worker discrete-event simulator for FIFO, EDF, and protected close quotas."""
    pending = sorted(jobs, key=lambda j: (j.arrival_min, j.job_id))
    ready: list[QueuedJob] = []
    # Track finish times of each worker slot; slots [0..close_reserved_workers-1] reserved for close in quota policy
    worker_free_at = [0.0] * workers
    completed: list[JobRunMetric] = []
    idx = 0

    def next_arrival() -> float:
        return pending[idx].arrival_min if idx < len(pending) else float("inf")

    t = 0.0
    while (idx < len(pending) or ready) and t <= horizon_min:
        while idx < len(pending) and pending[idx].arrival_min <= t:
            ready.append(pending[idx])
            idx += 1

        # Assign idle workers
        assigned = True
        while assigned and ready:
            assigned = False
            for w in range(workers):
                if worker_free_at[w] <= t and ready:
                    if policy == "protected_quota" and w < close_reserved_workers:
                        candidates = [j for j in ready if j.group == "close"]
                    else:
                        candidates = list(ready)
                    if not candidates:
                        continue
                    if policy == "fifo":
                        chosen = min(candidates, key=lambda j: (j.arrival_min, j.job_id))
                    elif policy == "edf":
                        chosen = min(candidates, key=lambda j: (j.deadline_min, j.arrival_min, j.job_id))
                    else:  # protected_quota: EDF within allowed candidates, ageing tie-break
                        chosen = min(
                            candidates,
                            key=lambda j: (0 if j.group == "close" else 1, j.deadline_min, j.arrival_min, j.job_id),
                        )
                    ready.remove(chosen)
                    start = t
                    finish = start + chosen.service_min
                    worker_free_at[w] = finish
                    if finish <= horizon_min:
                        completed.append(
                            JobRunMetric(
                                chosen.job_id, chosen.group, chosen.arrival_min,
                                start, finish, start - chosen.arrival_min,
                                chosen.service_min, chosen.deadline_min,
                                max(0.0, finish - chosen.deadline_min),
                            )
                        )
                    assigned = True

        # Advance time to next event (arrival or worker completion)
        future_worker_times = [ft for ft in worker_free_at if ft > t]
        nxt = min([next_arrival(), *future_worker_times], default=float("inf"))
        if nxt == float("inf") or nxt > horizon_min:
            break
        t = nxt

    unfinished = len(jobs) - len(completed)
    total_service = sum(r.service_min for r in completed)
    utilisation = total_service / (workers * horizon_min) if workers * horizon_min > 0 else 0.0
    oldest_wait_by_group: dict[str, float] = {}
    for g in sorted({j.group for j in jobs}):
        waits = [r.wait_min for r in completed if r.group == g]
        # Include censored waits of unfinished jobs still in ready queue
        waits.extend(horizon_min - j.arrival_min for j in ready if j.group == g)
        oldest_wait_by_group[g] = round(max(waits, default=0.0), 2)

    return {
        "policy": policy,
        "completed_count": len(completed),
        "unfinished_count": unfinished,
        "deadline_misses": sum(1 for r in completed if r.lateness_min > 0) + unfinished,
        "close_misses": sum(1 for r in completed if r.group == "close" and r.lateness_min > 0)
        + sum(1 for j in ready if j.group == "close"),
        "mean_wait_min": round(sum(r.wait_min for r in completed) / max(len(completed), 1), 2),
        "worst_wait_min": round(max((r.wait_min for r in completed), default=0.0), 2),
        "utilisation": round(utilisation, 4),
        "oldest_wait_by_group": oldest_wait_by_group,
        "rows": completed,
    }


def scheduling_economics_cost(
    sim_result: dict[str, object],
    workers: int,
    horizon_min: float,
    worker_cost_per_min: float = 2.0,
    late_close_penalty: float = 250.0,
    late_backfill_penalty: float = 20.0,
    failed_attempt_cost: float = 15.0,
    failed_attempts: int = 0,
    review_cost_per_report: float = 8.0,
) -> dict[str, float | int]:
    """Chapter 20 unit economics: idle reservation, active compute, rework, review, and late penalty."""
    rows: list[JobRunMetric] = sim_result["rows"]  # type: ignore[assignment]
    capacity_min = workers * horizon_min
    active_min = sum(r.service_min for r in rows)
    idle_min = max(0.0, capacity_min - active_min)
    idle_cost = idle_min * worker_cost_per_min
    exec_cost = active_min * worker_cost_per_min
    rework_cost = failed_attempts * failed_attempt_cost
    review_cost = len(rows) * review_cost_per_report
    late_cost = sum(
        late_close_penalty if r.group == "close" else late_backfill_penalty
        for r in rows
        if r.lateness_min > 0
    ) + sim_result["unfinished_count"] * late_close_penalty  # type: ignore[operator]
    total_cost = round(idle_cost + exec_cost + rework_cost + review_cost + late_cost, 2)
    on_time_usable = sum(1 for r in rows if r.lateness_min == 0)
    cost_per_on_time = round(total_cost / max(on_time_usable, 1), 2)
    return {
        "idle_cost": round(idle_cost, 2),
        "exec_cost": round(exec_cost, 2),
        "rework_cost": round(rework_cost, 2),
        "review_cost": round(review_cost, 2),
        "late_cost": round(late_cost, 2),
        "total_cost": total_cost,
        "on_time_usable": on_time_usable,
        "cost_per_on_time_report": cost_per_on_time,
    }
