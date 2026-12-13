"""Chapters 14 and 27: Retry error taxonomy, 3x3x3=27 amplification, bounded jitter, and retry storm replay."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class RetryDecision:
    error_class: str
    retryable: bool
    max_attempts: int
    action: str
    escalation_owner: str


RETRY_TAXONOMY: dict[str, RetryDecision] = {
    "transient_transport": RetryDecision(
        "transient_transport", True, 3,
        "Retry with bounded exponential backoff + jitter within central budget and deadline.",
        "platform-oncall",
    ),
    "malformed_input": RetryDecision(
        "malformed_input", False, 1,
        "Do not retry; route immediately to source data owner with schema violation detail.",
        "upstream-data-owner",
    ),
    "deterministic_validation": RetryDecision(
        "deterministic_validation", False, 1,
        "Do not retry; expose parameter/policy denial to requester for correction.",
        "requester-or-desk-lead",
    ),
    "revoked_permission": RetryDecision(
        "revoked_permission", False, 1,
        "Halt execution; do not retry; require fresh entitlement grant and audit entry.",
        "entitlements-controller",
    ),
    "unknown_commit": RetryDecision(
        "unknown_commit", False, 1,
        "Do not blindly re-execute; execute read-only receipt reconciliation first.",
        "duty-operator",
    ),
}


def nested_retry_amplification(attempts_per_layer: tuple[int, ...]) -> int:
    """Compute worst-case downstream calls when independent layers each retry (e.g. 3*3*3 = 27)."""
    total = 1
    for a in attempts_per_layer:
        if a < 1:
            raise ValueError("Each layer must make at least 1 attempt.")
        total *= a
    return total


def bounded_jitter_delay_sec(
    attempt_num: int,
    base_sec: float = 2.0,
    cap_sec: float = 30.0,
    rng: random.Random | None = None,
) -> float:
    """Full-jitter bounded exponential backoff in [0, min(cap, base * 2^(attempt-1))]."""
    r = rng if rng is not None else random.Random(42)
    upper = min(cap_sec, base_sec * (2 ** max(0, attempt_num - 1)))
    return round(r.uniform(0.0, upper), 3)


def simulate_retry_storm(
    mode: str,  # "synchronised", "bounded_jitter", "central_budget"
    initial_jobs: int = 30,
    outage_end_sec: float = 40.0,
    max_attempts: int = 5,
    central_budget_calls: int = 60,
    seed: int = 20261214,
) -> dict[str, object]:
    """Chapter 27 seeded replay comparing synchronised retries, jitter spread, and central budgets."""
    rng = random.Random(seed)
    # Events: (time_sec, job_id, attempt)
    events: list[tuple[float, int, int]] = [(0.0, j, 1) for j in range(initial_jobs)]
    total_calls = 0
    calls_per_5s_bucket: dict[int, int] = {}
    succeeded: set[int] = set()
    budget_exhausted_drops = 0
    recovery_time_sec = 0.0

    while events:
        events.sort(key=lambda e: (e[0], e[1]))
        t, job_id, attempt = events.pop(0)
        if mode == "central_budget" and total_calls >= central_budget_calls:
            budget_exhausted_drops += 1
            continue

        total_calls += 1
        bucket = int(t // 5) * 5
        calls_per_5s_bucket[bucket] = calls_per_5s_bucket.get(bucket, 0) + 1

        if t >= outage_end_sec:
            succeeded.add(job_id)
            recovery_time_sec = max(recovery_time_sec, t)
        elif attempt < max_attempts:
            if mode == "synchronised":
                delay = min(30.0, 5.0 * (2 ** (attempt - 1)))
            elif mode == "bounded_jitter":
                delay = bounded_jitter_delay_sec(attempt, base_sec=5.0, cap_sec=30.0, rng=rng)
            else:  # central_budget: jitter + controlled pacing
                delay = max(4.0, bounded_jitter_delay_sec(attempt, base_sec=6.0, cap_sec=25.0, rng=rng))
            events.append((round(t + delay, 3), job_id, attempt + 1))

    peak_5s_concurrency = max(calls_per_5s_bucket.values(), default=0)
    peak_retry_wave_5s = max((v for k, v in calls_per_5s_bucket.items() if k > 0), default=0)
    return {
        "mode": mode,
        "seed": seed,
        "initial_jobs": initial_jobs,
        "total_calls": total_calls,
        "peak_5s_concurrency": peak_5s_concurrency,
        "peak_retry_wave_5s": peak_retry_wave_5s,
        "succeeded_jobs": len(succeeded),
        "starved_or_dropped_jobs": initial_jobs - len(succeeded),
        "budget_exhausted_drops": budget_exhausted_drops,
        "recovery_time_sec": round(recovery_time_sec, 2),
        "buckets": calls_per_5s_bucket,
    }
