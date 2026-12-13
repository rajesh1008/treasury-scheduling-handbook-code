"""Chapter 20: Scheduling Economics — runnable verification lab."""

from treasury_sched.queueing import QueuedJob, simulate_queue_policy, scheduling_economics_cost

def main() -> dict:
    jobs = [
        QueuedJob(f"bf-{i}", "backfill", 0.0, 10.0, 90.0) for i in range(6)
    ] + [
        QueuedJob(f"close-{i}", "close", 2.0 + i, 6.0, 18.0 + i) for i in range(4)
    ]
    out = {}
    for pol in ("fifo", "edf", "protected_quota"):
        sim = simulate_queue_policy(jobs, workers=2, policy=pol, close_reserved_workers=1, horizon_min=100.0)
        econ = scheduling_economics_cost(sim, workers=2, horizon_min=100.0)
        out[pol] = {"close_misses": sim["close_misses"], "oldest_wait": sim["oldest_wait_by_group"], "cost_per_on_time": econ["cost_per_on_time_report"], "total_cost": econ["total_cost"]}
    return {"chapter": 20, "policies": out}

if __name__ == "__main__":
    print(main())
