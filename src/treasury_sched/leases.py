"""Chapter 13: Leases, heartbeats, fencing tokens (term 41 vs term 42), and sink-level enforcement."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class LeaseRecord:
    logical_key: str
    holder: str
    fence_token: int
    expires_at_sec: int


class AuthoritativeSink:
    """Enforces monotonic fencing token checks at commit, including when B holds term 42 before writing."""

    def __init__(self) -> None:
        self.highest_granted_fence: dict[str, int] = {}
        self.committed: dict[str, tuple[int, str, str]] = {}  # key -> (fence, worker, payload_digest)

    def register_lease_fence(self, logical_key: str, fence_token: int) -> None:
        prev = self.highest_granted_fence.get(logical_key, 0)
        if fence_token <= prev:
            raise ValueError(f"Fence token {fence_token} is not strictly greater than {prev}")
        self.highest_granted_fence[logical_key] = fence_token

    def commit(self, logical_key: str, worker_id: str, fence_token: int, payload_digest: str) -> tuple[bool, str]:
        current_fence = self.highest_granted_fence.get(logical_key, 0)
        if fence_token < current_fence:
            return (
                False,
                f"STALE_FENCE_REJECTED: worker={worker_id} presented fence={fence_token} < active_fence={current_fence}",
            )
        if logical_key in self.committed:
            prev_fence, prev_worker, prev_digest = self.committed[logical_key]
            if prev_digest == payload_digest:
                return True, f"IDEMPOTENT_REPLAY_ACCEPTED: fence={fence_token} matches prior commit by {prev_worker}"
            return (
                False,
                f"COMMIT_CONFLICT: {logical_key} already committed by {prev_worker} at fence={prev_fence}",
            )
        self.committed[logical_key] = (fence_token, worker_id, payload_digest)
        return True, f"COMMIT_ACCEPTED: worker={worker_id} fence={fence_token} digest={payload_digest}"


class LeaseCoordinator:
    def __init__(self, sink: AuthoritativeSink, initial_term: int = 40) -> None:
        self.sink = sink
        self.term = initial_term
        self.leases: dict[str, LeaseRecord] = {}

    def acquire(self, logical_key: str, worker_id: str, now_sec: int, ttl_sec: int = 30) -> Optional[LeaseRecord]:
        existing = self.leases.get(logical_key)
        if existing is not None and existing.expires_at_sec > now_sec and existing.holder != worker_id:
            return None
        self.term += 1
        rec = LeaseRecord(logical_key, worker_id, self.term, now_sec + ttl_sec)
        self.leases[logical_key] = rec
        # Push active fence immediately to authoritative store so stale A is fenced even BEFORE B writes!
        self.sink.register_lease_fence(logical_key, rec.fence_token)
        return rec

    def heartbeat(self, logical_key: str, worker_id: str, fence_token: int, now_sec: int, ttl_sec: int = 30) -> bool:
        existing = self.leases.get(logical_key)
        if existing is None or existing.holder != worker_id or existing.fence_token != fence_token:
            return False
        if existing.expires_at_sec <= now_sec:
            return False
        existing.expires_at_sec = now_sec + ttl_sec
        return True


def simulate_worker_a_41_vs_b_42_race() -> dict[str, object]:
    """Chapter 13 canonical race: A gets term 41, pauses past TTL, B gets term 42, A returns BEFORE B writes."""
    sink = AuthoritativeSink()
    coord = LeaseCoordinator(sink, initial_term=40)
    key = "risk-close:MERCIA:2026-03-12:rev1"

    lease_a = coord.acquire(key, "worker-A", now_sec=0, ttl_sec=30)
    assert lease_a is not None and lease_a.fence_token == 41

    # Worker A pauses (GC/network) until t=45; at t=35 Worker B acquires term 42
    lease_b = coord.acquire(key, "worker-B", now_sec=35, ttl_sec=30)
    assert lease_b is not None and lease_b.fence_token == 42

    # Critical edge case: A wakes up at t=45 and tries to commit BEFORE B has written anything
    a_ok, a_msg = sink.commit(key, "worker-A", lease_a.fence_token, "stale-output-A")
    # Now B finishes and commits cleanly at t=50
    b_ok, b_msg = sink.commit(key, "worker-B", lease_b.fence_token, "certified-output-B")

    return {
        "worker_a_fence": lease_a.fence_token,
        "worker_b_fence": lease_b.fence_token,
        "worker_a_commit_ok": a_ok,
        "worker_a_message": a_msg,
        "worker_b_commit_ok": b_ok,
        "worker_b_message": b_msg,
        "final_committed": sink.committed[key],
    }
