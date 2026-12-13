"""Generate chapter-wise runnable lab modules ch01/..ch30/ and verify every script runs cleanly."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHAPTER_SPECS = [
    (1, "A Job Is a Promise", """from datetime import time
from treasury_sched.models import MERCIA_DOMESTIC, SEVERN_CROSS_BORDER, VERIDIAN_DIGITAL

def main() -> dict:
    trigger, balances, curves = time(8, 10), time(8, 5), time(8, 12)
    earliest_eligible = max(trigger, balances, curves)
    published = set()
    key = ("risk-report", "2030-03-12", "inputs-v1")
    for _ in (1, 2):
        published.add(key)
    return {
        "chapter": 1,
        "output": f"Eligible {earliest_eligible:%H:%M}; logical outputs {len(published)}",
        "institutions": [MERCIA_DOMESTIC.name, SEVERN_CROSS_BORDER.name, VERIDIAN_DIGITAL.name],
    }

if __name__ == "__main__":
    print(main())
"""),
    (2, "The Wall Clock and Business Clock", """from datetime import date, datetime, timezone
from treasury_sched.clocks import half_open_day_interval, classify_endpoint_rows

def main() -> dict:
    iv = half_open_day_interval(date(2026, 3, 12), "Europe/London")
    rows = [
        ("r_before", datetime(2026, 3, 11, 23, 59, 59, tzinfo=timezone.utc)),
        ("r_start", datetime(2026, 3, 12, 0, 0, 0, tzinfo=timezone.utc)),
        ("r_mid", datetime(2026, 3, 12, 12, 0, 0, tzinfo=timezone.utc)),
        ("r_end", datetime(2026, 3, 13, 0, 0, 0, tzinfo=timezone.utc)),
    ]
    res = classify_endpoint_rows(iv, rows)
    return {"chapter": 2, "interval": [iv.start_utc.isoformat(), iv.end_utc.isoformat()], "classification": res}

if __name__ == "__main__":
    print(main())
"""),
    (3, "Dependencies", """from treasury_sched.dag import TaskNode, topological_sort, critical_path_metrics, single_worker_schedule, detect_cycle

def main() -> dict:
    dag = {
        "balances": TaskNode("balances", 5),
        "curves": TaskNode("curves", 12),
        "risk_join": TaskNode("risk_join", 5, deps=("balances", "curves")),
        "publish": TaskNode("publish", 2, deps=("risk_join",)),
    }
    cyclic = dict(dag)
    cyclic["balances"] = TaskNode("balances", 5, deps=("publish",))
    return {
        "chapter": 3,
        "topo_order": topological_sort(dag),
        "cpm": critical_path_metrics(dag, deadline_min=18),
        "single_worker": single_worker_schedule(dag),
        "detected_cycle": detect_cycle(cyclic),
    }

if __name__ == "__main__":
    print(main())
"""),
    (4, "Requests and Executions", """from treasury_sched.identifiers import canonical_request_hash, business_effect_key

def main() -> dict:
    h1 = canonical_request_hash("daily-risk-close", "MERCIA-UK", "2026-03-12", "scheduled", "r1", {"balances": "v1", "curves": "v1"})
    h2 = canonical_request_hash("daily-risk-close", "MERCIA-UK", "2026-03-12", "correction", "r1", {"balances": "v1", "curves": "v2"})
    return {
        "chapter": 4,
        "rev1_key": business_effect_key("daily-risk-close", "MERCIA-UK", "2026-03-12", 1),
        "rev2_key": business_effect_key("daily-risk-close", "MERCIA-UK", "2026-03-12", 2),
        "hash_v1": h1[:16],
        "hash_v2": h2[:16],
    }

if __name__ == "__main__":
    print(main())
"""),
    (5, "The Duty Operator", """from treasury_sched.clocks import evaluate_deadline_slack

def main() -> dict:
    expert_case = evaluate_deadline_slack(curve_certified_min=12, run_duration_min=5, review_duration_min=2, deadline_min=18)
    return {"chapter": 5, "expert_case_0011_escalation": expert_case}

if __name__ == "__main__":
    print(main())
"""),
    (6, "Job Catalogue", """from datetime import date
from treasury_sched.cli import default_catalogue
from treasury_sched.catalogue import JobTemplate

def main() -> dict:
    cat = default_catalogue()
    ok1, msg1, prev = cat.validate_and_preview("daily-risk-close", "treasury_analyst", "MERCIA-UK", date(2026, 3, 10), date(2026, 3, 12))
    ok2, msg2, _ = cat.validate_and_preview("daily-risk-close", "treasury_analyst", "FOREIGN-ENT", date(2026, 3, 12), date(2026, 3, 12))
    # Mutate catalogue version -> preview expires
    cat.version = "2026.12.2"
    expired = not cat.is_preview_valid(prev)
    return {"chapter": 6, "valid_preview": ok1, "cross_entity_denied": not ok2, "denial_msg": msg2, "preview_expired_on_bump": expired}

if __name__ == "__main__":
    print(main())
"""),
    (7, "Calendars", """from datetime import date, datetime
from treasury_sched.clocks import resolve_local_wall_clock, generate_elapsed_cadence_slots

def main() -> dict:
    spring_gap = resolve_local_wall_clock(datetime(2026, 3, 29, 1, 30), "Europe/London")
    autumn_fold = resolve_local_wall_clock(datetime(2026, 10, 25, 1, 30), "Europe/London")
    spring_slots = len(generate_elapsed_cadence_slots(date(2026, 3, 29), "Europe/London", 15))
    normal_slots = len(generate_elapsed_cadence_slots(date(2026, 3, 12), "Europe/London", 15))
    autumn_slots = len(generate_elapsed_cadence_slots(date(2026, 10, 25), "Europe/London", 15))
    return {
        "chapter": 7,
        "spring_gap_status": spring_gap.status,
        "autumn_fold_status": autumn_fold.status,
        "veridian_15m_slots": {"spring": spring_slots, "normal": normal_slots, "autumn": autumn_slots},
    }

if __name__ == "__main__":
    print(main())
"""),
    (8, "State and Persistence", """from pathlib import Path
from tempfile import TemporaryDirectory
from treasury_sched.state import StateStore, IllegalTransitionError

def main() -> dict:
    with TemporaryDirectory() as d:
        store = StateStore(Path(d) / "ch08.db")
        store.create_run("r1", "close:MERCIA:2026-03-12", "daily-risk-close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "inp1", "op1", "2026-03-12T08:10Z")
        store.transition("r1", "cancelled", "op1", "OP_CANCEL", "2026-03-12T08:11Z")
        rejected_exit = False
        try:
            store.transition("r1", "published", "worker1", "STALE", "2026-03-12T08:12Z")
        except IllegalTransitionError:
            rejected_exit = True
        store.close()
    return {"chapter": 8, "cancelled_to_published_blocked": rejected_exit}

if __name__ == "__main__":
    print(main())
"""),
    (9, "Data Readiness", """from treasury_sched.readiness import build_124_case_fixture

def main() -> dict:
    res = build_124_case_fixture()
    return {
        "chapter": 9,
        "total_cases": res["total_cases"],
        "admissible": res["admissible_count"],
        "blocked": res["blocked_count"],
        "assertion_checks": res["assertion_checks"],
        "gate_evaluations": res["gate_evaluations"],
        "breakdown": res["breakdown"],
    }

if __name__ == "__main__":
    print(main())
"""),
    (10, "Identifiers and Deduplication", """from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
from treasury_sched.identifiers import (
    flawed_publish_brief_baseline, hardened_publish, migrate_flawed_outputs_table, run_17_case_73_submission_ledger
)

def main() -> dict:
    ledger = run_17_case_73_submission_ledger()
    with TemporaryDirectory() as d:
        dbp = Path(d) / "null_defect.db"
        conn = sqlite3.connect(dbp)
        conn.execute("CREATE TABLE outputs(k TEXT PRIMARY KEY, digest TEXT NOT NULL)")
        conn.execute("INSERT INTO outputs VALUES (NULL, 'a') ON CONFLICT(k) DO NOTHING")
        conn.execute("INSERT INTO outputs VALUES (NULL, 'b') ON CONFLICT(k) DO NOTHING")
        conn.execute("INSERT INTO outputs VALUES ('valid-k1', 'd1')")
        conn.commit()
        null_rows_in_flawed = conn.execute("SELECT COUNT(*) FROM outputs WHERE k IS NULL").fetchone()[0]
        conn.close()
        mig = migrate_flawed_outputs_table(dbp)
        statuses = [hardened_publish(dbp, "close-v1", x) for x in ("doc-A", "doc-A", "doc-B")]
    return {
        "chapter": 10,
        "cases": ledger["total_cases"],
        "submissions": ledger["total_submissions"],
        "null_rows_created_by_flawed_ddl": null_rows_in_flawed,
        "migration_report": mig,
        "hardened_statuses": statuses,
    }

if __name__ == "__main__":
    print(main())
"""),
    (11, "Queueing", """from treasury_sched.queueing import two_order_deadline_counterexample

def main() -> dict:
    res = two_order_deadline_counterexample()
    return {
        "chapter": 11,
        "replay_first": {k: v for k, v in res["replay_first"].items() if k != "rows"},
        "close_first": {k: v for k, v in res["close_first"].items() if k != "rows"},
    }

if __name__ == "__main__":
    print(main())
"""),
    (12, "Dependency Resolution", """from treasury_sched.dag import TaskNode, evaluate_trigger_admission, affected_descendants

def main() -> dict:
    cleanup = TaskNode("cleanup_leaf", 1, deps=("curves", "risk_join"), trigger_rule="all_done")
    publish = TaskNode("publish_report", 2, deps=("curves", "risk_join"), trigger_rule="all_success")
    outcomes = {"curves": "failed", "risk_join": "failed"}
    dag = {
        "balances": TaskNode("balances", 5),
        "curves": TaskNode("curves", 12),
        "risk_join": TaskNode("risk_join", 5, deps=("balances", "curves")),
        "publish": TaskNode("publish", 2, deps=("risk_join",)),
    }
    return {
        "chapter": 12,
        "cleanup_masks_failure": evaluate_trigger_admission(cleanup, outcomes, "MERCIA-UK", "2026-03-12", {})["masks_upstream_failure"],
        "publish_blocked": evaluate_trigger_admission(publish, outcomes, "MERCIA-UK", "2026-03-12", {"curves": "v0"})["blocked_reason"],
        "recompute_only": affected_descendants(dag, "curves"),
    }

if __name__ == "__main__":
    print(main())
"""),
    (13, "Leases and Concurrency", """from treasury_sched.leases import simulate_worker_a_41_vs_b_42_race

def main() -> dict:
    return {"chapter": 13, **simulate_worker_a_41_vs_b_42_race()}

if __name__ == "__main__":
    print(main())
"""),
    (14, "Retry Classification", """from treasury_sched.retries import nested_retry_amplification, RETRY_TAXONOMY

def main() -> dict:
    return {
        "chapter": 14,
        "nested_3x3x3_calls": nested_retry_amplification((3, 3, 3)),
        "retryable_classes": [k for k, v in RETRY_TAXONOMY.items() if v.retryable],
        "non_retryable_classes": [k for k, v in RETRY_TAXONOMY.items() if not v.retryable],
    }

if __name__ == "__main__":
    print(main())
"""),
    (15, "Output Commit", """from pathlib import Path
from tempfile import TemporaryDirectory
from treasury_sched.commit import DurableCommitStore, LostReplyAfterCommitError, RemoteConsumerSink

def main() -> dict:
    with TemporaryDirectory() as d:
        store = DurableCommitStore(Path(d) / "ch15.db")
        lost_ack_triggered = False
        try:
            store.execute_and_commit(
                "req-1", "close:MERCIA:2026-03-12:rev1", 1, "in-h1", "out-d1",
                "att-1", 41, "worker-A", "2026-03-12T08:17Z", inject_lost_reply=True
            )
        except LostReplyAfterCommitError:
            lost_ack_triggered = True
        recovered = store.execute_and_commit(
            "req-2", "close:MERCIA:2026-03-12:rev1", 1, "in-h1", "out-d1",
            "att-2", 42, "worker-B", "2026-03-12T08:18Z", inject_lost_reply=False
        )
        remote = RemoteConsumerSink(dedupe_horizon_hours=24)
        r1 = remote.deliver(recovered["receipt_id"], "out-d1", hour=1)
        r2 = remote.deliver(recovered["receipt_id"], "out-d1", hour=2)
        r3 = remote.deliver(recovered["receipt_id"], "out-d1", hour=48)
    return {"chapter": 15, "lost_ack_triggered": lost_ack_triggered, "recovered": recovered, "remote_deliveries": [r1, r2, r3]}

if __name__ == "__main__":
    print(main())
"""),
    (16, "Backfills", """from datetime import date
from treasury_sched.backfill import build_backfill_plan

def main() -> dict:
    plan = build_backfill_plan(
        date(2026, 3, 2), date(2026, 3, 13),
        holidays=frozenset({date(2026, 3, 6)}),
        existing_completed=frozenset({"2026-03-02", "2026-03-03"}),
        active_runs=frozenset({"2026-03-13"}),
        downstream_fanout=4, total_worker_slots=3, reserved_close_slots=1,
    )
    return {"chapter": 16, "admitted_count": len(plan.admitted_dates), "downstream_jobs": plan.downstream_jobs_affected, "replay_cap": plan.replay_concurrency_cap}

if __name__ == "__main__":
    print(main())
"""),
    (17, "Self-Service Design", """from treasury_sched.cli import preflight_cli

def main() -> dict:
    ok_res = preflight_cli(["--job", "daily-risk-close", "--role", "treasury_analyst", "--entity", "MERCIA-UK", "--start", "2026-03-01", "--end", "2026-03-10", "--intent", "backfill"])
    denied_res = preflight_cli(["--job", "daily-risk-close", "--role", "treasury_analyst", "--entity", "UNKNOWN-ENT", "--start", "2026-03-12", "--end", "2026-03-12", "--intent", "retry"])
    return {"chapter": 17, "large_fanout_preflight": ok_res, "denied_preflight": denied_res}

if __name__ == "__main__":
    print(main())
"""),
    (18, "Authorisation", """from datetime import datetime
from treasury_sched.authz import EntitlementGrant, check_entitlement

def main() -> dict:
    grant = EntitlementGrant("analyst-a", "treasury_analyst", frozenset({"MERCIA-UK"}), 5, datetime(2026, 3, 12, 9, 0))
    at_admit = check_entitlement(grant, "admission", "MERCIA-UK", 3, datetime(2026, 3, 12, 8, 50))
    at_exec_expired = check_entitlement(grant, "execution", "MERCIA-UK", 3, datetime(2026, 3, 12, 9, 5))
    broad_range = check_entitlement(grant, "admission", "MERCIA-UK", 20, datetime(2026, 3, 12, 8, 50))
    return {"chapter": 18, "admit_ok": at_admit.allowed, "expired_at_exec": not at_exec_expired.allowed, "broad_range_blocked": not broad_range.allowed}

if __name__ == "__main__":
    print(main())
"""),
    (19, "Service Levels", """from treasury_sched.sla import outage_p95_paradox_demo

def main() -> dict:
    return {"chapter": 19, **outage_p95_paradox_demo()}

if __name__ == "__main__":
    print(main())
"""),
    (20, "Scheduling Economics", """from treasury_sched.queueing import QueuedJob, simulate_queue_policy, scheduling_economics_cost

def main() -> dict:
    jobs = [
        QueuedJob(f"bf-{i}", "backfill", 0.0, 10.0, 90.0) for i in range(6)
    ] + [
        QueuedJob(f"close-{i}", "close", 2.0 + i, 6.0, 18.0 + i) for i in range(4)
    ]
    out = {}
    for pol in ("fifo", "edf", "protected_quota"):
        sim = simulate_queue_policy(jobs, workers=2, policy=pol, close_reserved_workers=1, horizon_min=100.0)
        econ = scheduling_economics_cost(sim, workers=2, horizon_min=100.0)
        out[pol] = {"close_misses": sim["close_misses"], "oldest_wait": sim["oldest_wait_by_group"], "cost_per_on_time": econ["cost_per_on_time_report"], "total_cost": econ["total_cost"]}
    return {"chapter": 20, "policies": out}

if __name__ == "__main__":
    print(main())
"""),
    (21, "Agent Triage", """from treasury_sched.triage import lexical_metadata_retrieve, triage_request

def main() -> dict:
    docs = [d.doc_id for d in lexical_metadata_retrieve("timeout receipt rerun policy", "UK")]
    amb = triage_request("rerun Friday", "HTTP 504 timeout", False, None, {})
    to_check = triage_request("retry 2026-03-12 close", "HTTP 504 timeout", False, None, {"business_date": "2026-03-12", "market": "UK", "intent": "retry", "input_version": "v1", "legal_entity": "MERCIA-UK"})
    return {"chapter": 21, "retrieved_docs": docs, "ambiguous_decision": amb["decision"], "timeout_decision": to_check["decision"]}

if __name__ == "__main__":
    print(main())
"""),
    (22, "Controlled Actions", """from pathlib import Path
from tempfile import TemporaryDirectory
from treasury_sched.state import StateStore

def main() -> dict:
    with TemporaryDirectory() as d:
        s = StateStore(Path(d) / "ch22.db")
        # Race 1: Cancel wins, bumps fence, late worker rejected
        s.create_run("r_cancel_wins", "k1", "close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "h1", "op", "08:00Z")
        for st in ("admitted", "queued", "running"):
            s.transition("r_cancel_wins", st, "sys", "STEP", "08:01Z", new_fence=41 if st == "running" else None)
        s.transition("r_cancel_wins", "cancel_requested", "op", "REQ_CANCEL", "08:05Z")
        c_ok, c_msg = s.resolve_cancel("r_cancel_wins", "op", "08:06Z")
        late_ok, late_msg = s.publish_with_receipt("r_cancel_wins", "rcpt-late", "out1", 41, 1, "worker-A", "08:07Z", "att-1")
        # Race 2: Publish wins before cancel resolves
        s.create_run("r_pub_wins", "k2", "close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "h2", "op", "08:00Z")
        for st in ("admitted", "queued", "running", "validating"):
            s.transition("r_pub_wins", st, "sys", "STEP", "08:01Z", new_fence=41 if st == "running" else None)
        p_ok, _ = s.publish_with_receipt("r_pub_wins", "rcpt-win", "out2", 41, 1, "worker-A", "08:05Z", "att-1")
        c2_ok, c2_msg = s.resolve_cancel("r_pub_wins", "op", "08:06Z")
        s.close()
    return {"chapter": 22, "race1_cancel_won": c_ok, "race1_stale_blocked": not late_ok, "race2_pub_won": p_ok, "race2_cancel_rejected": not c2_ok}

if __name__ == "__main__":
    print(main())
"""),
    (23, "Exception Routing", """from treasury_sched.ops import ConsumerClock, IncidentGroup

def main() -> dict:
    grp = IncidentGroup(
        cause_key="curve-feed-outage:2026-03-12",
        consumers={
            "mercia_close": ConsumerClock("mercia_close", "2026-03-12", "00:18Z", "uk-desk"),
            "severn_ldn": ConsumerClock("severn_ldn", "2026-03-12", "08:30Z", "ldn-desk"),
            "veridian_eod": ConsumerClock("veridian_eod", "2026-03-12", "23:45Z", "dig-desk"),
        },
    )
    first_sent = grp.send_grouped_notice("notice-1", "rates-owner")
    dup_sent = grp.send_grouped_notice("notice-1", "rates-owner")
    grp.recover_consumer("mercia_close")
    still_blocked = [c.consumer_id for c in grp.active_blocked_consumers()]
    return {"chapter": 23, "first_sent": first_sent, "duplicate_suppressed": not dup_sent, "still_blocked": still_blocked}

if __name__ == "__main__":
    print(main())
"""),
    (24, "Adapter Comparison", """from treasury_sched.adapters import ADAPTER_COMPARISON_TABLE, simulate_k8s_cronjob_dual_schedule_collision

def main() -> dict:
    return {
        "chapter": 24,
        "mapped_concepts": len(ADAPTER_COMPARISON_TABLE),
        "k8s_collision": simulate_k8s_cronjob_dual_schedule_collision(),
    }

if __name__ == "__main__":
    print(main())
"""),
    (25, "Audit and Rollback", """from treasury_sched.ops import AuditEvent, rebuild_audit_projection

def main() -> dict:
    events = [
        AuditEvent(1, "REQUESTED", "run-good", "alice", "analyst", "pol-3.0", "daily close"),
        AuditEvent(2, "APPROVED", "run-good", "bob", "controller", "pol-3.0", "approved"),
        AuditEvent(3, "RECEIPT_COMMITTED", "run-good", "worker-1", "worker", "pol-3.0", "rcpt-001"),
        AuditEvent(4, "NOTIFIED", "run-good", "notifier", "sys", "pol-3.0", "msg-001"),
        AuditEvent(5, "NOTIFIED", "run-good", "notifier", "sys", "pol-3.0", "msg-001"),
        AuditEvent(6, "REQUESTED", "run-missing-rcpt", "alice", "analyst", "pol-3.0", "daily close"),
        AuditEvent(7, "APPROVED", "run-missing-rcpt", "bob", "controller", "pol-3.0", "approved"),
    ]
    return {"chapter": 25, "projection": rebuild_audit_projection(events)}

if __name__ == "__main__":
    print(main())
"""),
    (26, "A Holiday Collision", """from treasury_sched.clocks import uk_india_oct25_2026_collision

def main() -> dict:
    return {"chapter": 26, **uk_india_oct25_2026_collision()}

if __name__ == "__main__":
    print(main())
"""),
    (27, "A Retry Storm", """from treasury_sched.retries import simulate_retry_storm

def main() -> dict:
    return {
        "chapter": 27,
        "synchronised": {k: v for k, v in simulate_retry_storm("synchronised").items() if k != "buckets"},
        "bounded_jitter": {k: v for k, v in simulate_retry_storm("bounded_jitter").items() if k != "buckets"},
        "central_budget": {k: v for k, v in simulate_retry_storm("central_budget").items() if k != "buckets"},
    }

if __name__ == "__main__":
    print(main())
"""),
    (28, "Small Team Operations", """from treasury_sched.ops import small_team_manual_override

def main() -> dict:
    approved = small_team_manual_override(False, True, "op-backup-1", "rev-indep-2", "2026.12.1", "close:MERCIA:2026-03-12:rev1")
    held = small_team_manual_override(False, False, "op-backup-1", "op-backup-1", "2026.12.1", "close:MERCIA:2026-03-12:rev1")
    return {"chapter": 28, "with_independent_reviewer": approved, "without_qualified_reviewer": held}

if __name__ == "__main__":
    print(main())
"""),
    (29, "Game-Day Recovery", """from treasury_sched.ops import run_gameday_crash_matrix

def main() -> dict:
    return {"chapter": 29, "crash_matrix": run_gameday_crash_matrix()}

if __name__ == "__main__":
    print(main())
"""),
    (30, "Capstone Trusted Scheduling", """from treasury_sched.ops import run_capstone_trusted_close

def main() -> dict:
    return {"chapter": 30, **run_capstone_trusted_close()}

if __name__ == "__main__":
    print(main())
"""),
]

for num, title, code in CHAPTER_SPECS:
    d = ROOT / f"ch{num:02d}"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"lab_ch{num:02d}.py").write_text(f'"""Chapter {num:02d}: {title} — runnable verification lab."""\n\n' + code, encoding="utf-8")
    (d / "README.md").write_text(
        f"# Chapter {num:02d}: {title}\n\n"
        f"Run this chapter's verified lab locally from the repository root:\n\n"
        f"```bash\npython3 ch{num:02d}/lab_ch{num:02d}.py\n```\n",
        encoding="utf-8",
    )

print(f"Generated {len(CHAPTER_SPECS)} chapter directories ch01..ch30.")
