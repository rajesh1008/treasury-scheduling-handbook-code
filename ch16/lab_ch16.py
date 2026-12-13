"""Chapter 16: Backfills — runnable verification lab."""

from datetime import date
from treasury_sched.backfill import build_backfill_plan

def main() -> dict:
    plan = build_backfill_plan(
        date(2026, 3, 2), date(2026, 3, 13),
        holidays=frozenset({date(2026, 3, 6)}),
        existing_completed=frozenset({"2026-03-02", "2026-03-03"}),
        active_runs=frozenset({"2026-03-13"}),
        downstream_fanout=4, total_worker_slots=3, reserved_close_slots=1,
    )
    return {"chapter": 16, "admitted_count": len(plan.admitted_dates), "downstream_jobs": plan.downstream_jobs_affected, "replay_cap": plan.replay_concurrency_cap}

if __name__ == "__main__":
    print(main())
