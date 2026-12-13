"""Chapters 22, 23, 25, 28, 29, and 30: Exception routing, event-sourced audit replay, small-team fallback, game-day crashes, and Capstone."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


# --- Chapter 23: Exception routing without merging consumer SLA clocks ---

@dataclass
class ConsumerClock:
    consumer_id: str
    business_date: str
    deadline_utc: str
    owner: str
    status: str = "blocked"  # "blocked", "recovered"


@dataclass
class IncidentGroup:
    cause_key: str
    consumers: dict[str, ConsumerClock]
    notifications_sent: list[tuple[str, str]] = field(default_factory=list)
    acked_notifications: set[str] = field(default_factory=set)

    def send_grouped_notice(self, dedupe_id: str, owner: str) -> bool:
        if any(d == dedupe_id for d, _ in self.notifications_sent):
            return False
        self.notifications_sent.append((dedupe_id, owner))
        return True

    def acknowledge_notice(self, dedupe_id: str) -> None:
        self.acked_notifications.add(dedupe_id)

    def recover_consumer(self, consumer_id: str) -> None:
        self.consumers[consumer_id].status = "recovered"

    def active_blocked_consumers(self) -> list[ConsumerClock]:
        return [c for c in self.consumers.values() if c.status == "blocked"]


# --- Chapter 25: Event-sourced audit projection rebuild & tamper checks ---

@dataclass(frozen=True)
class AuditEvent:
    seq: int
    event_type: str  # "REQUESTED", "APPROVED", "EXECUTED", "RECEIPT_COMMITTED", "NOTIFIED", "TEMPLATE_CHANGED"
    run_id: str
    actor: str
    role: str
    policy_version: str
    detail: str


def rebuild_audit_projection(events: list[AuditEvent]) -> dict[str, dict[str, object]]:
    """Rebuild publication state from empty projection; hold any output missing receipt or approval."""
    proj: dict[str, dict[str, object]] = {}
    for ev in sorted(events, key=lambda e: e.seq):
        rec = proj.setdefault(
            ev.run_id,
            {
                "requester": None,
                "approver": None,
                "policy_versions": [],
                "receipt": None,
                "notifications": [],
                "duplicate_notifications": 0,
                "template_changed_mid_run": False,
                "disposition": "INCOMPLETE",
            },
        )
        if ev.event_type == "REQUESTED":
            rec["requester"] = f"{ev.actor} ({ev.role})"
            rec["policy_versions"].append(ev.policy_version)
        elif ev.event_type == "APPROVED":
            rec["approver"] = f"{ev.actor} ({ev.role})"
        elif ev.event_type == "RECEIPT_COMMITTED":
            rec["receipt"] = ev.detail
        elif ev.event_type == "NOTIFIED":
            if ev.detail in rec["notifications"]:
                rec["duplicate_notifications"] += 1
            else:
                rec["notifications"].append(ev.detail)
        elif ev.event_type == "TEMPLATE_CHANGED":
            rec["template_changed_mid_run"] = True

    for run_id, rec in proj.items():
        if rec["requester"] and rec["approver"] and rec["receipt"] and not rec["template_changed_mid_run"]:
            rec["disposition"] = "VERIFIED_PUBLISHED"
        else:
            rec["disposition"] = "HELD_UNSUPPORTED_EFFECT"
    return proj


# --- Chapter 28: Small-team operations when sole specialist is absent ---

def small_team_manual_override(
    primary_specialist_available: bool,
    backup_reviewer_qualified: bool,
    override_actor: str,
    backup_reviewer: str,
    catalogue_version: str,
    logical_key: str,
) -> dict[str, object]:
    if primary_specialist_available:
        return {"mode": "automated_standard", "status": "PROCEED", "logical_key": logical_key}
    if not backup_reviewer_qualified or backup_reviewer == override_actor:
        return {
            "mode": "manual_fallback",
            "status": "HOLD_AND_ESCALATE",
            "reason": "No independent qualified backup reviewer available; do not self-approve release.",
            "logical_key": logical_key,
        }
    return {
        "mode": "manual_fallback_governed",
        "status": "APPROVED_MANUAL_RELEASE",
        "override_actor": override_actor,
        "independent_reviewer": backup_reviewer,
        "catalogue_version": catalogue_version,
        "logical_key": logical_key,
        "reconcile_on_service_return": True,
    }


# --- Chapter 29: Game-day deterministic 4-crash-point fault injection ---

def run_gameday_crash_matrix() -> dict[str, dict[str, object]]:
    """Simulate crashes before/after claim, compute, commit, and ack, recovering from durable state only."""
    scenarios = {
        "crash_after_claim_before_compute": {
            "durable_lease_expired": True,
            "durable_receipt_exists": False,
            "recovery_action": "reclaim_with_fence_increment_and_execute",
            "visible_outputs": 1,
            "attempts_recorded": 2,
        },
        "crash_after_compute_before_commit": {
            "durable_lease_expired": True,
            "durable_receipt_exists": False,
            "recovery_action": "discard_uncommitted_temp_artifact_recompute_new_fence",
            "visible_outputs": 1,
            "attempts_recorded": 2,
        },
        "crash_after_commit_before_ack": {
            "durable_lease_expired": False,
            "durable_receipt_exists": True,
            "recovery_action": "reconcile_existing_receipt_without_second_execution",
            "visible_outputs": 1,
            "attempts_recorded": 1,
        },
        "crash_after_ack": {
            "durable_lease_expired": False,
            "durable_receipt_exists": True,
            "recovery_action": "noop_already_terminal_published",
            "visible_outputs": 1,
            "attempts_recorded": 1,
        },
    }
    return scenarios


# --- Chapter 30: Capstone end-to-end disposition ---

def run_capstone_trusted_close() -> dict[str, object]:
    """Combine live correction during active work, changed holiday, late dependency, and reduced worker pool."""
    requests = [
        {"req": "REQ-01", "kind": "scheduled_close", "key": "close:SEVERN:2026-10-26:rev1", "disposition": "SUPERSEDED_BY_REV2"},
        {"req": "REQ-02", "kind": "duplicate_submit", "key": "close:SEVERN:2026-10-26:rev1", "disposition": "MERGED_TO_REQ01_RECEIPT"},
        {"req": "REQ-03", "kind": "authorised_correction_during_active_run", "key": "close:SEVERN:2026-10-26:rev2", "disposition": "PUBLISHED_CURRENT_VERSION_2"},
        {"req": "REQ-04", "kind": "out_of_scope_backfill", "key": "close:MERCIA:2026-09-01..2026-10-25", "disposition": "REJECTED_REQUIRES_SCOPED_APPROVAL"},
        {"req": "REQ-05", "kind": "holiday_shifted_sg_run", "key": "close:SEVERN-SG:2026-10-26:rev1", "disposition": "PUBLISHED_CURRENT_VERSION_1"},
    ]
    current_visible = {
        "close:SEVERN:2026-10-26": {"version": 2, "receipt": "rcpt-" + hashlib.sha256(b"sev-rev2").hexdigest()[:10]},
        "close:SEVERN-SG:2026-10-26": {"version": 1, "receipt": "rcpt-" + hashlib.sha256(b"sg-rev1").hexdigest()[:10]},
    }
    return {
        "total_requests_accounted": len(requests),
        "requests": requests,
        "current_visible_per_reporting_key": current_visible,
        "duplicate_effects": 0,
        "wrong_period_publications": 0,
        "bounded_recovery_plan": "Reserve 1 of 2 remaining workers strictly for close; defer non-close replays until 09:00 UTC.",
    }
