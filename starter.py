"""Chapter 1 starter baseline from the commissioned brief.

Demonstrates same-day eligibility max(trigger, balances, curves) and
single-process deduplication. Persisted atomic commits, concurrency fencing,
and publication receipts are built in Chapters 8, 10, 13, and 15.
"""

from datetime import time


def run_starter() -> str:
    trigger, balances, curves = time(8, 10), time(8, 5), time(8, 12)
    earliest_eligible = max(trigger, balances, curves)  # same business day, both inputs validated
    assert earliest_eligible == time(8, 12)
    published: set[tuple[str, str, str]] = set()  # single-process illustration only
    key = ("risk-report", "2030-03-12", "inputs-v1")
    for _attempt in (1, 2):
        published.add(key)
    assert len(published) == 1
    return f"Eligible {earliest_eligible:%H:%M}; logical outputs {len(published)}"


if __name__ == "__main__":
    print(run_starter())
