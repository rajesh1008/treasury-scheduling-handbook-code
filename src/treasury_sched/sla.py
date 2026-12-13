"""Chapter 19: Service-level decomposition, censored unfinished jobs, and the outage p95 paradox."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RunTimingRecord:
    run_id: str
    data_wait_min: float
    queue_min: float
    exec_min: float
    validation_min: float
    publication_min: float
    published: bool
    deadline_min: float
    elapsed_since_cutoff_min: float  # used when unfinished (censored)

    @property
    def total_published_lag_min(self) -> Optional[float]:
        if not self.published:
            return None
        return round(
            self.data_wait_min + self.queue_min + self.exec_min + self.validation_min + self.publication_min, 2
        )


def percentile_nearest_rank(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil((p / 100.0) * len(s)) - 1))
    return s[idx]


def evaluate_sla_with_censoring(records: list[RunTimingRecord]) -> dict[str, object]:
    """Compare misleading completed-only p95 against full-denominator SLA accounting for censored runs."""
    completed_lags = [r.total_published_lag_min for r in records if r.total_published_lag_min is not None]
    censored_count = sum(1 for r in records if not r.published)
    # Full denominator treats unfinished runs as right-censored (>= elapsed_since_cutoff_min)
    full_lower_bounds = [
        r.total_published_lag_min if r.total_published_lag_min is not None else float("inf")
        for r in records
    ]
    on_time = sum(
        1 for r in records if r.published and (r.total_published_lag_min or 0.0) <= r.deadline_min
    )
    deadline_misses = len(records) - on_time
    p50_completed = percentile_nearest_rank(completed_lags, 50)
    p95_completed = percentile_nearest_rank(completed_lags, 95)
    p95_censored_aware = percentile_nearest_rank(full_lower_bounds, 95)
    return {
        "scheduled_total": len(records),
        "published_count": len(completed_lags),
        "censored_unfinished_count": censored_count,
        "on_time_count": on_time,
        "deadline_misses_incl_unfinished": deadline_misses,
        "on_time_rate_pct": round(100.0 * on_time / max(len(records), 1), 2),
        "p50_completed_only_min": p50_completed,
        "p95_completed_only_min": p95_completed,
        "p95_censored_aware_min": "CENSORED_INFINITE" if math.isinf(p95_censored_aware) else p95_censored_aware,
    }


def outage_p95_paradox_demo() -> dict[str, object]:
    """Demonstrates how p95 over completions alone IMPROVES during an outage when slow/complex jobs stall."""
    normal_day = [
        RunTimingRecord(f"fast-{i}", 1.0, 0.5, 2.0, 0.5, 0.2, True, 18.0, 4.2) for i in range(16)
    ] + [
        RunTimingRecord(f"heavy-{i}", 4.0, 2.0, 7.0, 2.0, 0.5, True, 18.0, 15.5) for i in range(4)
    ]
    outage_day = [
        RunTimingRecord(f"fast-{i}", 1.0, 0.5, 2.0, 0.5, 0.2, True, 18.0, 4.2) for i in range(16)
    ] + [
        # Heavy close jobs are blocked on the curve outage and never finish!
        RunTimingRecord(f"heavy-{i}", 45.0, 0.0, 0.0, 0.0, 0.0, False, 18.0, 45.0) for i in range(4)
    ]
    return {
        "normal_day": evaluate_sla_with_censoring(normal_day),
        "outage_day": evaluate_sla_with_censoring(outage_day),
    }
