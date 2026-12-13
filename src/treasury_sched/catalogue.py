"""Chapter 6: Versioned job catalogue, typed parameter validation, scope enforcement, and preview expiry."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class JobTemplate:
    job_id: str
    template_version: str
    permitted_roles: frozenset[str]
    allowed_entities: frozenset[str]
    max_date_span_days: int
    dependency_fanout: int
    estimated_cpu_minutes_per_day: float
    allowed_run_window_utc: tuple[int, int]  # (start_hour, end_hour)


@dataclass(frozen=True)
class PreflightPreview:
    preview_id: str
    catalogue_digest: str
    job_id: str
    legal_entity: str
    date_count: int
    estimated_fanout_jobs: int
    estimated_cpu_minutes: float
    requires_approval: bool
    approval_path: str


class JobCatalogue:
    def __init__(self, version: str, templates: dict[str, JobTemplate]) -> None:
        self.version = version
        self.templates = dict(templates)

    @property
    def digest(self) -> str:
        payload = {
            "version": self.version,
            "templates": {
                k: {
                    "template_version": v.template_version,
                    "roles": sorted(v.permitted_roles),
                    "entities": sorted(v.allowed_entities),
                    "max_days": v.max_date_span_days,
                    "fanout": v.dependency_fanout,
                }
                for k, v in sorted(self.templates.items())
            },
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]

    def validate_and_preview(
        self,
        job_id: str,
        role: str,
        legal_entity: str,
        start_date: date,
        end_date: date,
    ) -> tuple[bool, str, PreflightPreview | None]:
        if job_id not in self.templates:
            return False, f"Denied: job_id {job_id!r} is not registered in catalogue {self.version}.", None
        tpl = self.templates[job_id]
        if role not in tpl.permitted_roles:
            return (
                False,
                f"Denied: role {role!r} cannot submit {job_id!r}. Allowed roles: {sorted(tpl.permitted_roles)}.",
                None,
            )
        if legal_entity not in tpl.allowed_entities:
            return (
                False,
                (
                    f"Denied: legal_entity {legal_entity!r} is outside authorised scope for {job_id!r} "
                    f"(allowed: {sorted(tpl.allowed_entities)}). Submit through the entity-scoped template "
                    f"or request cross-entity approval from the legal-entity controller."
                ),
                None,
            )
        if end_date < start_date:
            return False, "Denied: end_date precedes start_date.", None

        days = (end_date - start_date).days + 1
        fanout_jobs = days * tpl.dependency_fanout
        est_cpu = round(days * tpl.estimated_cpu_minutes_per_day, 2)
        requires_approval = days > tpl.max_date_span_days or fanout_jobs > 20
        approval_path = (
            "treasury_change_board_backfill_approval"
            if requires_approval
            else "standard_self_service_auto_admit"
        )
        raw = f"{self.digest}:{job_id}:{legal_entity}:{start_date}:{end_date}:{days}"
        preview_id = "prev-" + hashlib.sha256(raw.encode()).hexdigest()[:12]
        preview = PreflightPreview(
            preview_id=preview_id,
            catalogue_digest=self.digest,
            job_id=job_id,
            legal_entity=legal_entity,
            date_count=days,
            estimated_fanout_jobs=fanout_jobs,
            estimated_cpu_minutes=est_cpu,
            requires_approval=requires_approval,
            approval_path=approval_path,
        )
        return True, "Preview generated; valid only against matching catalogue digest.", preview

    def is_preview_valid(self, preview: PreflightPreview) -> bool:
        """Preview approval expires automatically whenever the catalogue changes."""
        return preview.catalogue_digest == self.digest
