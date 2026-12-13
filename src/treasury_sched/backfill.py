"""Chapter 16: Backfill interval expansion, downstream enumeration, capacity reservation, and stop/resume."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class BackfillPlan:
    eligible_dates: tuple[str, ...]
    skipped_holidays: tuple[str, ...]
    skipped_existing_or_active: tuple[str, ...]
    admitted_dates: tuple[str, ...]
    downstream_jobs_affected: int
    reserved_close_slots: int
    replay_concurrency_cap: int
    estimated_replay_waves: int


def build_backfill_plan(
    start_day: date,
    end_day: date,
    holidays: frozenset[date],
    existing_completed: frozenset[str],
    active_runs: frozenset[str],
    downstream_fanout: int,
    total_worker_slots: int,
    reserved_close_slots: int,
    approved_subset: frozenset[str] | None = None,
) -> BackfillPlan:
    if reserved_close_slots >= total_worker_slots:
        raise ValueError("Must leave at least one slot or defer replay outside close window.")
    eligible: list[str] = []
    skipped_hol: list[str] = []
    skipped_exist: list[str] = []
    admitted: list[str] = []

    cur = start_day
    while cur <= end_day:
        iso = cur.isoformat()
        if cur.weekday() >= 5 or cur in holidays:
            skipped_hol.append(iso)
        else:
            eligible.append(iso)
            if iso in existing_completed or iso in active_runs:
                skipped_exist.append(iso)
            elif approved_subset is None or iso in approved_subset:
                admitted.append(iso)
        cur += timedelta(days=1)

    replay_cap = max(1, total_worker_slots - reserved_close_slots)
    waves = (len(admitted) + replay_cap - 1) // replay_cap if admitted else 0
    return BackfillPlan(
        eligible_dates=tuple(eligible),
        skipped_holidays=tuple(skipped_hol),
        skipped_existing_or_active=tuple(skipped_exist),
        admitted_dates=tuple(admitted),
        downstream_jobs_affected=len(admitted) * downstream_fanout,
        reserved_close_slots=reserved_close_slots,
        replay_concurrency_cap=replay_cap,
        estimated_replay_waves=waves,
    )
