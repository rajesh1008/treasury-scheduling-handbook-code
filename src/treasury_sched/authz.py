"""Chapter 18: Separation of duties (requester, approver, worker, resource owner) and multi-stage re-checks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class EntitlementGrant:
    principal: str
    role: str
    allowed_entities: frozenset[str]
    max_backfill_days: int
    expires_at: datetime


@dataclass(frozen=True)
class AuthzCheckResult:
    stage: str  # "admission", "execution", "commit"
    allowed: bool
    reason: str
    escalation_path: str


def check_entitlement(
    grant: EntitlementGrant,
    stage: str,
    legal_entity: str,
    requested_days: int,
    now: datetime,
    approver_principal: str | None = None,
    resource_owner_approved: bool = False,
) -> AuthzCheckResult:
    if now > grant.expires_at:
        return AuthzCheckResult(
            stage,
            False,
            f"Entitlement for {grant.principal} expired at {grant.expires_at.isoformat()} before {stage}.",
            "Renew time-bound grant with entitlements controller; unaffected jobs keep running.",
        )
    if legal_entity not in grant.allowed_entities:
        return AuthzCheckResult(
            stage,
            False,
            f"Principal {grant.principal} lacks scope for legal entity {legal_entity}.",
            f"Request scoped cross-entity approval from {legal_entity} resource owner.",
        )
    if requested_days > grant.max_backfill_days:
        if approver_principal is None or approver_principal == grant.principal or not resource_owner_approved:
            return AuthzCheckResult(
                stage,
                False,
                (
                    f"Requested {requested_days}-day range exceeds self-service limit "
                    f"({grant.max_backfill_days} days) for {grant.principal}; self-approval is forbidden."
                ),
                f"Route narrowly scoped {requested_days}-day backfill ticket to independent approver & resource owner.",
            )
    return AuthzCheckResult(stage, True, f"Authorised at {stage} for {grant.principal}.", "none")
