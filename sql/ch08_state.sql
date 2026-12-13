-- Chapter 8 authoritative state, transition history, and publication ledger
-- Enforces explicit state machine invariants, non-null trimmed keys, and auditability.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS job_runs (
    run_id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(run_id)) > 0),
    logical_key TEXT NOT NULL CHECK (length(trim(logical_key)) > 0),
    job_id TEXT NOT NULL CHECK (length(trim(job_id)) > 0),
    legal_entity TEXT NOT NULL CHECK (length(trim(legal_entity)) > 0),
    interval_start TEXT NOT NULL,
    interval_end TEXT NOT NULL,
    business_zone TEXT NOT NULL,
    approved_revision INTEGER NOT NULL CHECK (approved_revision >= 1),
    input_digest TEXT NOT NULL CHECK (length(trim(input_digest)) > 0),
    current_state TEXT NOT NULL CHECK (
        current_state IN (
            'requested', 'admitted', 'waiting_data', 'blocked',
            'queued', 'running', 'validating', 'published',
            'cancel_requested', 'cancelled', 'failed_retryable',
            'failed_terminal', 'superseded'
        )
    ),
    lease_epoch INTEGER NOT NULL DEFAULT 0 CHECK (lease_epoch >= 0),
    receipt_id TEXT,
    visible_version INTEGER,
    updated_at TEXT NOT NULL,
    UNIQUE (logical_key, approved_revision)
);

CREATE TABLE IF NOT EXISTS state_transitions (
    transition_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES job_runs(run_id),
    from_state TEXT,
    to_state TEXT NOT NULL,
    attempt_id TEXT,
    fence INTEGER NOT NULL DEFAULT 0,
    authority TEXT NOT NULL CHECK (length(trim(authority)) > 0),
    reason_code TEXT NOT NULL CHECK (length(trim(reason_code)) > 0),
    event_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS publication_receipts (
    receipt_id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(receipt_id)) > 0),
    run_id TEXT NOT NULL UNIQUE REFERENCES job_runs(run_id),
    logical_key TEXT NOT NULL CHECK (length(trim(logical_key)) > 0),
    approved_revision INTEGER NOT NULL CHECK (approved_revision >= 1),
    input_digest TEXT NOT NULL CHECK (length(trim(input_digest)) > 0),
    output_digest TEXT NOT NULL CHECK (length(trim(output_digest)) > 0),
    fence_epoch INTEGER NOT NULL CHECK (fence_epoch >= 1),
    visible_version INTEGER NOT NULL CHECK (visible_version >= 1),
    published_by TEXT NOT NULL CHECK (length(trim(published_by)) > 0),
    published_at TEXT NOT NULL,
    UNIQUE (logical_key, approved_revision)
);

CREATE TRIGGER IF NOT EXISTS forbid_cancelled_to_published
BEFORE UPDATE ON job_runs
WHEN OLD.current_state = 'cancelled' AND NEW.current_state = 'published'
BEGIN
    SELECT RAISE(ABORT, 'ILLEGAL_TRANSITION: cancelled cannot transition directly to published');
END;

CREATE TRIGGER IF NOT EXISTS forbid_published_to_cancelled
BEFORE UPDATE ON job_runs
WHEN OLD.current_state = 'published' AND NEW.current_state = 'cancelled'
BEGIN
    SELECT RAISE(ABORT, 'ILLEGAL_TRANSITION: published cannot be cancelled; issue an authorised correction');
END;
