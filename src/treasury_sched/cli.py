"""Chapter 17: Self-service CLI around real user questions with preflight preview and plain-English statuses."""

from __future__ import annotations

import argparse
import json
from datetime import date

from treasury_sched.catalogue import JobCatalogue, JobTemplate
from treasury_sched.models import OPERATOR_PLAIN_STATUS


def default_catalogue() -> JobCatalogue:
    return JobCatalogue(
        version="2026.12.1",
        templates={
            "daily-risk-close": JobTemplate(
                job_id="daily-risk-close",
                template_version="3.2.0",
                permitted_roles=frozenset({"treasury_analyst", "duty_operator", "desk_lead"}),
                allowed_entities=frozenset({"MERCIA-UK", "SEVERN-LDN", "SEVERN-SG"}),
                max_date_span_days=5,
                dependency_fanout=4,
                estimated_cpu_minutes_per_day=12.0,
                allowed_run_window_utc=(0, 23),
            ),
            "veridian-intraday-15m": JobTemplate(
                job_id="veridian-intraday-15m",
                template_version="2.1.0",
                permitted_roles=frozenset({"digital_ops", "duty_operator"}),
                allowed_entities=frozenset({"VERIDIAN-UK"}),
                max_date_span_days=1,
                dependency_fanout=2,
                estimated_cpu_minutes_per_day=6.0,
                allowed_run_window_utc=(0, 23),
            ),
        },
    )


def preflight_cli(args: list[str] | None = None) -> dict[str, object]:
    parser = argparse.ArgumentParser(prog="treasury-cli", description="Self-service treasury job preflight CLI")
    parser.add_argument("--job", required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--entity", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--intent", choices=["retry", "correction", "backfill"], required=True)
    ns = parser.parse_args(args)

    cat = default_catalogue()
    ok, msg, preview = cat.validate_and_preview(
        job_id=ns.job,
        role=ns.role,
        legal_entity=ns.entity,
        start_date=date.fromisoformat(ns.start),
        end_date=date.fromisoformat(ns.end),
    )
    if not ok or preview is None:
        return {"status": "DENIED", "plain_message": msg, "preview": None}
    state = "waiting_approval" if preview.requires_approval else "admitted"
    return {
        "status": state.upper(),
        "intent": ns.intent,
        "plain_message": (
            f"Approval required via {preview.approval_path} ({preview.estimated_fanout_jobs} fan-out jobs, "
            f"{preview.estimated_cpu_minutes} CPU-min)."
            if preview.requires_approval
            else OPERATOR_PLAIN_STATUS["admitted"]
        ),
        "preview": {
            "preview_id": preview.preview_id,
            "catalogue_digest": preview.catalogue_digest,
            "date_count": preview.date_count,
            "estimated_fanout_jobs": preview.estimated_fanout_jobs,
            "estimated_cpu_minutes": preview.estimated_cpu_minutes,
            "requires_approval": preview.requires_approval,
        },
    }


if __name__ == "__main__":
    print(json.dumps(preflight_cli(), indent=2))
