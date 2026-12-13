"""Shared domain models, contracts, and operator-status translations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


OPERATOR_PLAIN_STATUS: dict[str, str] = {
    "requested": "Request received; awaiting catalogue and entitlement check.",
    "admitted": "Request accepted into schedule; checking required inputs.",
    "waiting_data": "Waiting for certified upstream data before launch.",
    "blocked": "Blocked on a missing, stale, or failed dependency; action required.",
    "queued": "All inputs certified; waiting for an available compute worker.",
    "running": "Worker holds an active lease and is producing the report.",
    "validating": "Computation finished; checking output contract and approval gate.",
    "published": "Certified output published with an attributable receipt.",
    "cancel_requested": "Cancellation requested; worker still active until fence resolves.",
    "cancelled": "Run terminated without publishing a visible business result.",
    "failed_retryable": "Transient failure recorded; eligible for bounded retry.",
    "failed_terminal": "Non-retryable failure; requires human correction or new approval.",
    "superseded": "Prior published version replaced by an authorised later revision.",
}


@dataclass(frozen=True)
class JobContract:
    job_id: str
    legal_entity: str
    interval_start: datetime
    interval_end: datetime
    business_zone: str
    required_inputs: tuple[str, ...]
    recipient: str
    approver: str
    due_at: datetime
    template_version: str = "1.0.0"


@dataclass(frozen=True)
class BusinessInterval:
    business_date: str
    start_utc: datetime
    end_utc: datetime
    zone_name: str

    def contains(self, instant_utc: datetime) -> bool:
        """Half-open interval membership [start_utc, end_utc)."""
        return self.start_utc <= instant_utc < self.end_utc


@dataclass(frozen=True)
class TraceRow:
    request_id: str
    logical_key: str
    approved_revision: int
    input_hash: str
    attempt_id: Optional[str]
    fence: Optional[int]
    authority: str
    event_time: str
    state: str
    receipt_id: Optional[str] = None
    visible_version: Optional[int] = None
    notes: str = ""

    @property
    def plain_status(self) -> str:
        return OPERATOR_PLAIN_STATUS.get(self.state, "Unknown operational state.")


@dataclass(frozen=True)
class InstitutionProfile:
    code: str
    name: str
    archetype: str
    primary_zone: str
    secondary_zones: tuple[str, ...]
    worker_slots: int
    close_cutoff_local: str
    cadence_minutes: int
    holidays: frozenset[str] = field(default_factory=frozenset)


MERCIA_DOMESTIC = InstitutionProfile(
    code="MERCIA",
    name="Mercia Domestic Bank",
    archetype="domestic_bank",
    primary_zone="Europe/London",
    secondary_zones=(),
    worker_slots=1,
    close_cutoff_local="00:18",
    cadence_minutes=1440,
    holidays=frozenset({"2026-05-04", "2026-05-25", "2026-08-31", "2026-12-25"}),
)

SEVERN_CROSS_BORDER = InstitutionProfile(
    code="SEVERN",
    name="Severn Cross-Border Group",
    archetype="cross_border_bank",
    primary_zone="Europe/London",
    secondary_zones=("Asia/Singapore", "Asia/Kolkata"),
    worker_slots=3,
    close_cutoff_local="08:30",
    cadence_minutes=1440,
    holidays=frozenset({"2026-05-04", "2026-08-09", "2026-10-26"}),
)

VERIDIAN_DIGITAL = InstitutionProfile(
    code="VERIDIAN",
    name="Veridian Digital Bank",
    archetype="digital_bank",
    primary_zone="Europe/London",
    secondary_zones=("UTC",),
    worker_slots=4,
    close_cutoff_local="23:45",
    cadence_minutes=15,
    holidays=frozenset({"2026-12-25"}),
)
