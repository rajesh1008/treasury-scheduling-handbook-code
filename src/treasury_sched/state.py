"""Chapter 8: Explicit finite-state machine, SQLite persistence, and cancel-vs-commit races."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "requested": frozenset({"admitted", "failed_terminal", "cancelled"}),
    "admitted": frozenset({"waiting_data", "blocked", "queued", "cancelled"}),
    "waiting_data": frozenset({"queued", "blocked", "cancelled"}),
    "blocked": frozenset({"waiting_data", "queued", "cancelled", "failed_terminal"}),
    "queued": frozenset({"running", "cancelled", "failed_terminal"}),
    "running": frozenset({"validating", "cancel_requested", "failed_retryable", "failed_terminal"}),
    "validating": frozenset({"published", "cancel_requested", "failed_terminal"}),
    "cancel_requested": frozenset({"cancelled", "published"}),  # publish wins ONLY if commit precedes cancel fence
    "failed_retryable": frozenset({"queued", "failed_terminal", "cancelled"}),
    "published": frozenset({"superseded"}),
    "cancelled": frozenset(),  # Terminal: cannot exit to published
    "failed_terminal": frozenset(),
    "superseded": frozenset(),
}

SQL_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "sql" / "ch08_state.sql"


class IllegalTransitionError(ValueError):
    """Raised when a requested transition violates the formal transition table or DB trigger."""


class StateStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SQL_SCHEMA_PATH.read_text(encoding="utf-8"))

    def close(self) -> None:
        self.conn.close()

    def create_run(
        self,
        run_id: str,
        logical_key: str,
        job_id: str,
        legal_entity: str,
        interval_start: str,
        interval_end: str,
        business_zone: str,
        approved_revision: int,
        input_digest: str,
        authority: str,
        event_time: str,
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO job_runs(
                    run_id, logical_key, job_id, legal_entity, interval_start, interval_end,
                    business_zone, approved_revision, input_digest, current_state, lease_epoch, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'requested', 0, ?)
                """,
                (
                    run_id,
                    logical_key,
                    job_id,
                    legal_entity,
                    interval_start,
                    interval_end,
                    business_zone,
                    approved_revision,
                    input_digest,
                    event_time,
                ),
            )
            self.conn.execute(
                """
                INSERT INTO state_transitions(run_id, from_state, to_state, fence, authority, reason_code, event_time)
                VALUES (?, NULL, 'requested', 0, ?, 'SUBMIT_ACCEPTED', ?)
                """,
                (run_id, authority, event_time),
            )

    def get_run(self, run_id: str) -> dict[str, object]:
        row = self.conn.execute("SELECT * FROM job_runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"Unknown run_id {run_id!r}")
        return dict(row)

    def transition(
        self,
        run_id: str,
        to_state: str,
        authority: str,
        reason_code: str,
        event_time: str,
        attempt_id: Optional[str] = None,
        new_fence: Optional[int] = None,
    ) -> str:
        cur = self.get_run(run_id)
        from_state = str(cur["current_state"])
        if to_state not in ALLOWED_TRANSITIONS[from_state]:
            raise IllegalTransitionError(
                f"Transition {from_state!r} -> {to_state!r} is forbidden by the state table."
            )
        fence = int(new_fence) if new_fence is not None else int(cur["lease_epoch"])
        with self.conn:
            self.conn.execute(
                "UPDATE job_runs SET current_state = ?, lease_epoch = ?, updated_at = ? WHERE run_id = ?",
                (to_state, fence, event_time, run_id),
            )
            self.conn.execute(
                """
                INSERT INTO state_transitions(run_id, from_state, to_state, attempt_id, fence, authority, reason_code, event_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, from_state, to_state, attempt_id, fence, authority, reason_code, event_time),
            )
        return to_state

    def publish_with_receipt(
        self,
        run_id: str,
        receipt_id: str,
        output_digest: str,
        expected_fence: int,
        visible_version: int,
        authority: str,
        event_time: str,
        attempt_id: str,
    ) -> tuple[bool, str]:
        """Atomically publish only if run is validating/cancel_requested and fence matches."""
        cur = self.get_run(run_id)
        from_state = str(cur["current_state"])
        if from_state not in {"validating", "cancel_requested"}:
            return False, f"Rejected commit: state {from_state!r} cannot enter published."
        if int(cur["lease_epoch"]) != expected_fence:
            return (
                False,
                f"Rejected stale commit: worker fence {expected_fence} != authoritative fence {cur['lease_epoch']}.",
            )
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO publication_receipts(
                    receipt_id, run_id, logical_key, approved_revision, input_digest,
                    output_digest, fence_epoch, visible_version, published_by, published_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt_id,
                    run_id,
                    cur["logical_key"],
                    cur["approved_revision"],
                    cur["input_digest"],
                    output_digest,
                    expected_fence,
                    visible_version,
                    authority,
                    event_time,
                ),
            )
            self.conn.execute(
                """
                UPDATE job_runs
                SET current_state = 'published', receipt_id = ?, visible_version = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (receipt_id, visible_version, event_time, run_id),
            )
            self.conn.execute(
                """
                INSERT INTO state_transitions(run_id, from_state, to_state, attempt_id, fence, authority, reason_code, event_time)
                VALUES (?, ?, 'published', ?, ?, ?, 'ATOMIC_PUBLISH_COMMIT', ?)
                """,
                (run_id, from_state, attempt_id, expected_fence, authority, event_time),
            )
        return True, f"Published receipt {receipt_id} at fence {expected_fence}."

    def resolve_cancel(
        self, run_id: str, authority: str, event_time: str
    ) -> tuple[bool, str]:
        """Attempt to finalise cancellation; fails cleanly if publication already won the race."""
        cur = self.get_run(run_id)
        if cur["current_state"] == "published":
            return False, "Cancel lost race: receipt already committed; use authorised correction."
        if cur["current_state"] not in {"requested", "admitted", "waiting_data", "blocked", "queued", "cancel_requested"}:
            return False, f"Cannot finalise cancel from state {cur['current_state']!r}; request cancellation first."
        # Bump fence epoch so any still-running stale worker is fenced out at commit
        new_fence = int(cur["lease_epoch"]) + 1
        self.transition(
            run_id,
            "cancelled",
            authority=authority,
            reason_code="CANCEL_WON_FENCE_BUMPED",
            event_time=event_time,
            new_fence=new_fence,
        )
        return True, f"Cancelled at fence {new_fence}; prior worker cannot commit."
