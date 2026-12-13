"""Chapter 10: Business-key idempotency, 17-case/73-submission ledger, retention windows, and SQLite NULL-key repair."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

KEY_ALPHABET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,127}$")


def validate_canonical_key(key: object) -> str:
    """Reject None, non-str, empty, whitespace-only, or disallowed-alphabet keys before hashing or SQL."""
    if not isinstance(key, str):
        raise TypeError(f"Idempotency key must be str, got {type(key).__name__}")
    trimmed = key.strip()
    if not trimmed or trimmed != key:
        raise ValueError("Idempotency key must be non-empty with no leading or trailing whitespace.")
    if not KEY_ALPHABET_RE.match(trimmed):
        raise ValueError(f"Idempotency key {key!r} contains disallowed characters or length.")
    return trimmed


def canonical_request_hash(
    job_id: str,
    legal_entity: str,
    business_interval: str,
    run_type: str,
    rule_version: str,
    input_versions: dict[str, str],
) -> str:
    """Compute a canonical SHA-256 fingerprint separating business purpose from client submission ID."""
    payload = {
        "job_id": validate_canonical_key(job_id),
        "legal_entity": validate_canonical_key(legal_entity),
        "business_interval": business_interval.strip(),
        "run_type": run_type.strip(),
        "rule_version": rule_version.strip(),
        "input_versions": {k: str(v).strip() for k, v in sorted(input_versions.items())},
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def business_effect_key(job_id: str, legal_entity: str, business_interval: str, approved_revision: int) -> str:
    if approved_revision < 1:
        raise ValueError("approved_revision must be >= 1")
    return f"{validate_canonical_key(job_id)}:{validate_canonical_key(legal_entity)}:{business_interval.strip()}:rev{approved_revision}"


# --- Demonstrating the SQLite NULL-key defect and why CREATE TABLE IF NOT EXISTS does not repair it ---

def flawed_publish_brief_baseline(path: Path, key: Optional[str], digest: str) -> str:
    """Original brief SQLite snippet kept strictly as teaching baseline to demonstrate NULL-key flaw."""
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS outputs(k TEXT PRIMARY KEY, digest TEXT NOT NULL)")
            cursor = db.execute("INSERT INTO outputs VALUES (?, ?) ON CONFLICT(k) DO NOTHING", (key, digest))
            row = db.execute("SELECT digest FROM outputs WHERE k=?", (key,)).fetchone()
            prior = row[0]  # Raises TypeError when key is None because SQL `k = NULL` matches 0 rows!
            if prior != digest:
                return "conflict"
            return "created" if cursor.rowcount else "replay"
    finally:
        db.close()


def hardened_init_schema(db: sqlite3.Connection) -> None:
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS outputs_hardened (
            k TEXT PRIMARY KEY NOT NULL CHECK (length(trim(k)) > 0 AND k = trim(k)),
            digest TEXT NOT NULL CHECK (length(trim(digest)) > 0)
        )
        """
    )


def migrate_flawed_outputs_table(path: Path) -> dict[str, int]:
    """Demonstrate safe SQLite schema migration (CREATE TABLE IF NOT EXISTS alone does NOT alter existing DDL)."""
    db = sqlite3.connect(path)
    try:
        with db:
            hardened_init_schema(db)
            total_old = db.execute("SELECT COUNT(*) FROM outputs").fetchone()[0]
            invalid_old = db.execute(
                "SELECT COUNT(*) FROM outputs WHERE k IS NULL OR length(trim(k)) = 0 OR k != trim(k)"
            ).fetchone()[0]
            db.execute(
                """
                INSERT OR IGNORE INTO outputs_hardened(k, digest)
                SELECT k, digest FROM outputs
                WHERE k IS NOT NULL AND length(trim(k)) > 0 AND k = trim(k)
                """
            )
            migrated = db.execute("SELECT COUNT(*) FROM outputs_hardened").fetchone()[0]
            db.execute("DROP TABLE outputs")
            db.execute("ALTER TABLE outputs_hardened RENAME TO outputs")
        return {"total_old": total_old, "quarantined_invalid": invalid_old, "migrated_valid": migrated}
    finally:
        db.close()


def hardened_publish(path: Path, key: object, digest: object) -> str:
    """Validated, SQLite-enforced publish rejecting NULL, blank, whitespace, or bad alphabet keys."""
    clean_key = validate_canonical_key(key)
    if not isinstance(digest, str) or not digest.strip():
        raise ValueError("Payload digest must be a non-empty string.")
    clean_digest = digest.strip()
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS outputs (
                    k TEXT PRIMARY KEY NOT NULL CHECK (length(trim(k)) > 0 AND k = trim(k)),
                    digest TEXT NOT NULL CHECK (length(trim(digest)) > 0)
                )
                """
            )
            cursor = db.execute(
                "INSERT INTO outputs(k, digest) VALUES (?, ?) ON CONFLICT(k) DO NOTHING",
                (clean_key, clean_digest),
            )
            row = db.execute("SELECT digest FROM outputs WHERE k = ?", (clean_key,)).fetchone()
            if row is None:
                raise RuntimeError(f"Lookup failed unexpectedly for key {clean_key!r}")
            prior = row[0]
            if prior != clean_digest:
                return "conflict"
            return "created" if cursor.rowcount else "replay"
    finally:
        db.close()


# --- 17-case / 73-submission ledger with 72h token cache and 336h audit reconciliation ---

@dataclass(frozen=True)
class LedgerSubmission:
    case_id: str
    submission_id: str
    client_token: str
    business_key: str
    request_digest: str
    approved_revision: int
    submitted_at: datetime
    is_authorised_restatement: bool = False


class RequestLedger:
    """Separates 72h client-token cache from 336h+ durable business-effect audit ledger."""

    def __init__(self, token_ttl_hours: int = 72, audit_retention_hours: int = 336) -> None:
        self.token_ttl = timedelta(hours=token_ttl_hours)
        self.audit_retention = timedelta(hours=audit_retention_hours)
        self.token_cache: dict[str, tuple[str, str, datetime]] = {}  # token -> (bkey, digest, created_at)
        self.audit_effects: dict[str, tuple[str, int, datetime]] = {}  # base_bkey -> (digest, rev, committed_at)

    def submit(self, sub: LedgerSubmission) -> str:
        validate_canonical_key(sub.client_token)
        validate_canonical_key(sub.business_key)
        base_key = sub.business_key.rsplit(":rev", 1)[0]

        # 1. Check live token cache (expires strictly after token_ttl)
        if sub.client_token in self.token_cache:
            cached_bkey, cached_digest, created_at = self.token_cache[sub.client_token]
            if sub.submitted_at - created_at <= self.token_ttl:
                if cached_digest == sub.request_digest and cached_bkey == sub.business_key:
                    return "replay_from_token_cache"
                return "conflict_same_token_different_intent"

        # 2. Token missed or expired: reconcile against permanent business-effect audit ledger
        if base_key in self.audit_effects:
            prior_digest, prior_rev, committed_at = self.audit_effects[base_key]
            within_audit = (sub.submitted_at - committed_at) <= self.audit_retention
            if sub.is_authorised_restatement and sub.approved_revision == prior_rev + 1:
                self.token_cache[sub.client_token] = (sub.business_key, sub.request_digest, sub.submitted_at)
                self.audit_effects[base_key] = (sub.request_digest, sub.approved_revision, sub.submitted_at)
                return "accepted_authorised_restatement"
            if prior_digest == sub.request_digest:
                return (
                    "reconciled_duplicate_after_token_expiry"
                    if within_audit
                    else "reconciled_duplicate_via_archive_audit"
                )
            return "conflict_unauthorised_change_on_existing_business_key"

        # 3. Brand new business effect
        self.token_cache[sub.client_token] = (sub.business_key, sub.request_digest, sub.submitted_at)
        self.audit_effects[base_key] = (sub.request_digest, sub.approved_revision, sub.submitted_at)
        return "created_new_effect"


def run_17_case_73_submission_ledger() -> dict[str, object]:
    """Reproduce the Chapter 10 17-case / 73-submission ledger exercising 72h and 336h boundaries."""
    t0 = datetime(2026, 3, 12, 8, 12, 0)
    ledger = RequestLedger(token_ttl_hours=72, audit_retention_hours=336)
    outcomes: list[tuple[str, str, str]] = []

    # Build 17 cases totalling exactly 73 submissions:
    # Cases 1-10: standard create + 2 in-window replays + 1 conflict (10 * 4 = 40 submissions)
    for i in range(1, 11):
        bkey = f"risk-close:MERCIA:2026-03-{i:02d}:rev1"
        tok = f"tok-std-{i:02d}"
        dig = f"sha256-std-{i:02d}"
        for idx, (dt_h, d_use) in enumerate([(0, dig), (1, dig), (71, dig), (72, dig + "-mut")]):
            sub = LedgerSubmission(f"CASE-{i:02d}", f"sub-{i}-{idx}", tok, bkey, d_use, 1, t0 + timedelta(hours=dt_h))
            outcomes.append((sub.case_id, sub.submission_id, ledger.submit(sub)))

    # Cases 11-13: 72h exact boundary tests (at 72h exact -> cache hit; at 72h+1s -> audit reconcile; at 336h -> audit; at 336h+1s -> archive audit) -> 3 * 5 = 15 submissions
    for i in range(11, 14):
        bkey = f"risk-close:SEVERN:2026-03-{i:02d}:rev1"
        tok = f"tok-ttl-{i:02d}"
        dig = f"sha256-ttl-{i:02d}"
        deltas = [
            timedelta(0),
            timedelta(hours=72),  # exact boundary -> still in token cache
            timedelta(hours=72, seconds=1),  # just after 72h -> reconciled from 336h audit ledger
            timedelta(hours=336),  # exact 336h boundary
            timedelta(hours=336, seconds=1),  # after 336h -> archive audit prevents duplicate effect
        ]
        for idx, delta in enumerate(deltas):
            sub = LedgerSubmission(f"CASE-{i:02d}", f"sub-{i}-{idx}", tok, bkey, dig, 1, t0 + delta)
            outcomes.append((sub.case_id, sub.submission_id, ledger.submit(sub)))

    # Cases 14-16: authorised restatement vs unauthorised body change with new client token -> 3 * 4 = 12 submissions
    for i in range(14, 17):
        bkey_r1 = f"risk-close:VERIDIAN:2026-03-{i:02d}:rev1"
        bkey_r2 = f"risk-close:VERIDIAN:2026-03-{i:02d}:rev2"
        subs = [
            LedgerSubmission(f"CASE-{i:02d}", f"sub-{i}-0", f"tok-r-{i}-a", bkey_r1, f"dig-{i}-v1", 1, t0),
            LedgerSubmission(f"CASE-{i:02d}", f"sub-{i}-1", f"tok-r-{i}-b", bkey_r1, f"dig-{i}-v1", 1, t0 + timedelta(hours=2)),  # new token, same intent
            LedgerSubmission(f"CASE-{i:02d}", f"sub-{i}-2", f"tok-r-{i}-c", bkey_r1, f"dig-{i}-v2", 1, t0 + timedelta(hours=3), False),  # unauthorised mutation
            LedgerSubmission(f"CASE-{i:02d}", f"sub-{i}-3", f"tok-r-{i}-d", bkey_r2, f"dig-{i}-v2", 2, t0 + timedelta(hours=4), True),  # authorised restatement rev2
        ]
        for s in subs:
            outcomes.append((s.case_id, s.submission_id, ledger.submit(s)))

    # Case 17: multi-client storm on one close key (6 submissions) -> total 40 + 15 + 12 + 6 = 73 submissions!
    bkey17 = "risk-close:MERCIA:2026-03-31:rev1"
    bkey17_r2 = "risk-close:MERCIA:2026-03-31:rev2"
    case17_subs = [
        LedgerSubmission("CASE-17", "sub-17-0", "tok-17-a", bkey17, "dig-17-v1", 1, t0),
        LedgerSubmission("CASE-17", "sub-17-1", "tok-17-a", bkey17, "dig-17-v1", 1, t0 + timedelta(minutes=5)),
        LedgerSubmission("CASE-17", "sub-17-2", "tok-17-b", bkey17, "dig-17-v1", 1, t0 + timedelta(minutes=10)),
        LedgerSubmission("CASE-17", "sub-17-3", "tok-17-c", bkey17, "dig-17-v1", 1, t0 + timedelta(hours=80)),
        LedgerSubmission("CASE-17", "sub-17-4", "tok-17-d", bkey17, "dig-17-v2", 1, t0 + timedelta(hours=81), False),
        LedgerSubmission("CASE-17", "sub-17-5", "tok-17-e", bkey17_r2, "dig-17-v2", 2, t0 + timedelta(hours=82), True),
    ]
    for s in case17_subs:
        outcomes.append((s.case_id, s.submission_id, ledger.submit(s)))

    counts: dict[str, int] = {}
    for _, _, status in outcomes:
        counts[status] = counts.get(status, 0) + 1

    return {
        "total_cases": 17,
        "total_submissions": len(outcomes),
        "outcome_counts": counts,
        "outcomes": outcomes,
    }
