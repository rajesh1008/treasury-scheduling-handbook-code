"""Chapter 15: Atomic local commit, injected post-commit lost reply, reconnect recovery, and remote outbox."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Optional

from treasury_sched.identifiers import validate_canonical_key

SQL_OUTBOX_PATH = Path(__file__).resolve().parents[2] / "sql" / "ch15_outbox_commit.sql"


class LostReplyAfterCommitError(ConnectionError):
    """Controlled fault injected AFTER SQLite COMMIT succeeds, before caller receives acknowledgement."""


class DurableCommitStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(SQL_OUTBOX_PATH.read_text(encoding="utf-8"))
        finally:
            conn.close()

    def execute_and_commit(
        self,
        request_id: str,
        logical_key: str,
        approved_revision: int,
        input_hash: str,
        output_digest: str,
        attempt_id: str,
        fence: int,
        authority: str,
        event_time: str,
        inject_lost_reply: bool = False,
    ) -> dict[str, object]:
        """Record attempt durably before work, commit output+receipt+outbox atomically, optionally drop reply."""
        clean_key = validate_canonical_key(logical_key)
        conn = self._connect()
        try:
            # 1. Reconcile existing receipt FIRST (distinguishing lookup from a second execution attempt!)
            existing = conn.execute(
                "SELECT * FROM idempotent_outputs WHERE logical_key = ?", (clean_key,)
            ).fetchone()
            if existing is not None:
                if existing["input_digest"] == input_hash and existing["output_digest"] == output_digest:
                    with conn:
                        conn.execute(
                            """
                            INSERT INTO execution_trace(
                                request_id, logical_key, approved_revision, input_hash, attempt_id,
                                fence, authority, event_time, state, receipt_id, visible_version
                            ) VALUES (?, ?, ?, ?, NULL, NULL, ?, ?, 'reconciled_receipt_lookup', ?, ?)
                            """,
                            (
                                request_id, clean_key, approved_revision, input_hash,
                                authority, event_time, existing["receipt_id"], existing["visible_version"],
                            ),
                        )
                    return {
                        "outcome": "reconciled_existing_receipt",
                        "receipt_id": existing["receipt_id"],
                        "visible_version": existing["visible_version"],
                        "new_execution_attempt_created": False,
                    }
                return {
                    "outcome": "conflict_mismatched_digest",
                    "receipt_id": existing["receipt_id"],
                    "visible_version": existing["visible_version"],
                    "new_execution_attempt_created": False,
                }

            # 2. Persist attempt start durably BEFORE computation/commit
            with conn:
                conn.execute(
                    """
                    INSERT INTO execution_trace(
                        request_id, logical_key, approved_revision, input_hash, attempt_id,
                        fence, authority, event_time, state, receipt_id, visible_version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'running', NULL, NULL)
                    """,
                    (request_id, clean_key, approved_revision, input_hash, attempt_id, fence, authority, event_time),
                )

            # 3. Single atomic transaction: business output + receipt + outbox event + trace row
            receipt_id = "rcpt-" + hashlib.sha256(f"{clean_key}:{output_digest}:{fence}".encode()).hexdigest()[:12]
            event_id = "outbox-" + receipt_id
            with conn:
                conn.execute(
                    """
                    INSERT INTO idempotent_outputs(
                        logical_key, approved_revision, input_digest, output_digest,
                        receipt_id, visible_version, fence_epoch, authority, committed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        clean_key, approved_revision, input_hash, output_digest,
                        receipt_id, approved_revision, fence, authority, event_time,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO outbox_events(
                        event_id, logical_key, receipt_id, payload_digest, created_at, expires_at, delivery_state
                    ) VALUES (?, ?, ?, ?, ?, ?, 'pending')
                    """,
                    (event_id, clean_key, receipt_id, output_digest, event_time, "2026-03-19T08:12:00Z"),
                )
                conn.execute(
                    """
                    INSERT INTO execution_trace(
                        request_id, logical_key, approved_revision, input_hash, attempt_id,
                        fence, authority, event_time, state, receipt_id, visible_version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'published', ?, ?)
                    """,
                    (
                        request_id, clean_key, approved_revision, input_hash,
                        attempt_id, fence, authority, event_time, receipt_id, approved_revision,
                    ),
                )
        finally:
            conn.close()

        # 4. Controlled post-commit failure BEFORE caller receives acknowledgement!
        if inject_lost_reply:
            raise LostReplyAfterCommitError(
                f"Connection dropped after durable COMMIT of receipt {receipt_id}; caller must reconnect and reconcile."
            )

        return {
            "outcome": "created",
            "receipt_id": receipt_id,
            "visible_version": approved_revision,
            "new_execution_attempt_created": True,
        }

    def fetch_trace(self, logical_key: str) -> list[dict[str, object]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM execution_trace WHERE logical_key = ? ORDER BY trace_seq",
                (logical_key,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


class RemoteConsumerSink:
    """Demonstrates separate-boundary outbox delivery, destination dedupe horizon, and reconciliation."""

    def __init__(self, dedupe_horizon_hours: int = 24) -> None:
        self.dedupe_horizon_hours = dedupe_horizon_hours
        self.dedupe_keys: dict[str, tuple[str, int]] = {}  # receipt_id -> (digest, arrival_hour)
        self.applied_effects: list[tuple[str, str]] = []

    def deliver(self, receipt_id: str, payload_digest: str, hour: int, drop_ack: bool = False) -> str:
        if receipt_id in self.dedupe_keys:
            prev_digest, prev_hour = self.dedupe_keys[receipt_id]
            if hour - prev_hour <= self.dedupe_horizon_hours:
                if prev_digest == payload_digest:
                    if drop_ack:
                        raise ConnectionError("Remote ack lost after dedupe hit")
                    return "destination_dedupe_replay"
                return "destination_conflict"
            # Dedupe horizon expired! Reconcile against applied effects ledger to prevent double posting
            if any(r == receipt_id for r, _ in self.applied_effects):
                return "reconciled_via_destination_ledger_after_cache_expiry"
        self.dedupe_keys[receipt_id] = (payload_digest, hour)
        self.applied_effects.append((receipt_id, payload_digest))
        if drop_ack:
            raise ConnectionError("Remote ack lost AFTER remote effect applied (ambiguous outcome)")
        return "applied_once"
