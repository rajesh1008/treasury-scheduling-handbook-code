-- Chapter 10 & 15 hardened idempotency, durable attempts, receipts, and transactional outbox
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS idempotent_outputs (
    logical_key TEXT PRIMARY KEY NOT NULL CHECK (length(trim(logical_key)) > 0),
    approved_revision INTEGER NOT NULL DEFAULT 1 CHECK (approved_revision >= 1),
    input_digest TEXT NOT NULL CHECK (length(trim(input_digest)) > 0),
    output_digest TEXT NOT NULL CHECK (length(trim(output_digest)) > 0),
    receipt_id TEXT NOT NULL UNIQUE CHECK (length(trim(receipt_id)) > 0),
    visible_version INTEGER NOT NULL CHECK (visible_version >= 1),
    fence_epoch INTEGER NOT NULL CHECK (fence_epoch >= 1),
    authority TEXT NOT NULL CHECK (length(trim(authority)) > 0),
    committed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS execution_trace (
    trace_seq INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL CHECK (length(trim(request_id)) > 0),
    logical_key TEXT NOT NULL CHECK (length(trim(logical_key)) > 0),
    approved_revision INTEGER NOT NULL CHECK (approved_revision >= 1),
    input_hash TEXT NOT NULL CHECK (length(trim(input_hash)) > 0),
    attempt_id TEXT,
    fence INTEGER,
    authority TEXT NOT NULL CHECK (length(trim(authority)) > 0),
    event_time TEXT NOT NULL,
    state TEXT NOT NULL,
    receipt_id TEXT,
    visible_version INTEGER
);

CREATE TABLE IF NOT EXISTS outbox_events (
    event_id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(event_id)) > 0),
    logical_key TEXT NOT NULL CHECK (length(trim(logical_key)) > 0),
    receipt_id TEXT NOT NULL CHECK (length(trim(receipt_id)) > 0),
    payload_digest TEXT NOT NULL CHECK (length(trim(payload_digest)) > 0),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    delivery_state TEXT NOT NULL CHECK (delivery_state IN ('pending', 'dispatched', 'acked', 'ambiguous', 'reconciled'))
);
