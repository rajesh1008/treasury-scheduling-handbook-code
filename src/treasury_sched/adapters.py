"""Chapter 24: Adapter comparison mapping local scheduler to Apache Airflow 3.4 and Kubernetes CronJob."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AdapterMappingRow:
    concept: str
    local_scheduler: str
    airflow_3_4: str
    kubernetes_cronjob: str
    evidence_label: str  # "observed_local", "documentation_derived", "simulated"


ADAPTER_COMPARISON_TABLE: tuple[AdapterMappingRow, ...] = (
    AdapterMappingRow(
        "Data interval",
        "Half-open [interval_start, interval_end) in UTC",
        "data_interval_start .. data_interval_end on DagRun",
        "None natively; container must derive interval from wall clock or external config",
        "documentation_derived",
    ),
    AdapterMappingRow(
        "Logical date",
        "business_date + approved_revision",
        "logical_date (run identifier per scheduled interval)",
        "Scheduled firing timestamp (metadata.creationTimestamp)",
        "documentation_derived",
    ),
    AdapterMappingRow(
        "Duplicate / missed launches",
        "Business-key SQLite UNIQUE constraint + audit reconciliation",
        "DagRun uniqueness on (dag_id, logical_date); manual triggers create distinct run_ids",
        "At-least-once / may create 0 or 2 Jobs around controller restarts (official limitation)",
        "documentation_derived",
    ),
    AdapterMappingRow(
        "Concurrency guard",
        "Authoritative sink monotonic fencing token",
        "max_active_runs scoped to DAG; does not fence external sink writes",
        "concurrencyPolicy (Allow/Forbid/Replace) scoped only to one CronJob object",
        "documentation_derived",
    ),
    AdapterMappingRow(
        "Cleanup leaf after failure",
        "Explicit failed_terminal status; cleanup never flips run to published",
        "Task with trigger_rule='all_done' succeeds as leaf, masking upstream failure if unchecked",
        "Job pod exit 0 marks Job Complete regardless of partial upstream staleness",
        "simulated",
    ),
    AdapterMappingRow(
        "Publication witness",
        "Atomic publication_receipts table row in external DB",
        "Requires external transactional store; DagRun state=success is not a business receipt",
        "Requires external transactional store; Pod Completed is not a business receipt",
        "observed_local",
    ),
)


def simulate_k8s_cronjob_dual_schedule_collision() -> dict[str, object]:
    """Shows why CronJob concurrencyPolicy=Forbid does not stop two separate CronJobs colliding at the sink."""
    cronjob_a = {"name": "mercia-close-scheduled", "concurrencyPolicy": "Forbid", "target_key": "close:MERCIA:2026-03-12:rev1"}
    cronjob_b = {"name": "mercia-close-selfservice-replay", "concurrencyPolicy": "Forbid", "target_key": "close:MERCIA:2026-03-12:rev1"}
    return {
        "cronjob_a_allows_launch": True,
        "cronjob_b_allows_launch": True,
        "k8s_prevents_cross_cronjob_collision": False,
        "required_guard": "Authoritative database UNIQUE(logical_key, approved_revision) + sink fencing token",
        "schedules": [cronjob_a, cronjob_b],
    }
