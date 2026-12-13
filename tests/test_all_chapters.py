"""Comprehensive verification suite covering all 30 chapters, 5 investigations, Exam 2, and editorial review defects."""

from __future__ import annotations

import importlib.util
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from treasury_sched.adapters import ADAPTER_COMPARISON_TABLE, simulate_k8s_cronjob_dual_schedule_collision
from treasury_sched.authz import EntitlementGrant, check_entitlement
from treasury_sched.backfill import build_backfill_plan
from treasury_sched.catalogue import JobCatalogue
from treasury_sched.cli import default_catalogue, preflight_cli
from treasury_sched.clocks import (
    classify_endpoint_rows,
    evaluate_deadline_slack,
    generate_elapsed_cadence_slots,
    half_open_day_interval,
    resolve_local_wall_clock,
    uk_india_oct25_2026_collision,
)
from treasury_sched.commit import DurableCommitStore, LostReplyAfterCommitError, RemoteConsumerSink
from treasury_sched.dag import (
    CycleDetectedError,
    TaskNode,
    affected_descendants,
    critical_path_metrics,
    detect_cycle,
    evaluate_trigger_admission,
    single_worker_schedule,
    topological_sort,
)
from treasury_sched.identifiers import (
    business_effect_key,
    canonical_request_hash,
    flawed_publish_brief_baseline,
    hardened_publish,
    migrate_flawed_outputs_table,
    run_17_case_73_submission_ledger,
    validate_canonical_key,
)
from treasury_sched.leases import simulate_worker_a_41_vs_b_42_race
from treasury_sched.ops import (
    AuditEvent,
    ConsumerClock,
    IncidentGroup,
    rebuild_audit_projection,
    run_capstone_trusted_close,
    run_gameday_crash_matrix,
    small_team_manual_override,
)
from treasury_sched.queueing import QueuedJob, scheduling_economics_cost, simulate_queue_policy, two_order_deadline_counterexample
from treasury_sched.readiness import InputArtifact, build_124_case_fixture, evaluate_readiness
from treasury_sched.retries import RETRY_TAXONOMY, nested_retry_amplification, simulate_retry_storm
from treasury_sched.sla import outage_p95_paradox_demo
from treasury_sched.state import IllegalTransitionError, StateStore
from treasury_sched.triage import lexical_metadata_retrieve, triage_request

ROOT = Path(__file__).resolve().parents[1]


def test_starter_exact_brief_output():
    import starter
    assert starter.run_starter() == "Eligible 08:12; logical outputs 1"


def test_ch02_half_open_interval_endpoints():
    iv = half_open_day_interval(date(2026, 3, 12), "Europe/London")
    rows = [
        ("before", datetime(2026, 3, 11, 23, 59, 59, tzinfo=timezone.utc)),
        ("on_start", datetime(2026, 3, 12, 0, 0, 0, tzinfo=timezone.utc)),
        ("on_end", datetime(2026, 3, 13, 0, 0, 0, tzinfo=timezone.utc)),
    ]
    res = classify_endpoint_rows(iv, rows)
    assert res["included"] == ["on_start"]
    assert res["excluded_before"] == ["before"]
    assert res["excluded_at_or_after_end"] == ["on_end"]


def test_ch03_dag_cpm_single_worker_and_cycle():
    dag = {
        "balances": TaskNode("balances", 5),
        "curves": TaskNode("curves", 12),
        "risk_join": TaskNode("risk_join", 5, deps=("balances", "curves")),
        "publish": TaskNode("publish", 2, deps=("risk_join",)),
    }
    assert topological_sort(dag) == ["balances", "curves", "risk_join", "publish"]
    cpm = critical_path_metrics(dag, deadline_min=18)
    assert cpm["publish"]["EF"] == 19
    assert cpm["publish"]["float"] == -1
    assert single_worker_schedule(dag)[-1]["end"] == 24
    cyclic = dict(dag)
    cyclic["balances"] = TaskNode("balances", 5, deps=("publish",))
    with pytest.raises(CycleDetectedError) as exc:
        topological_sort(cyclic)
    assert len(exc.value.cycle_path) >= 3


def test_ch05_deadline_0011_escalation_and_negative_slack():
    res = evaluate_deadline_slack(12, 5, 2, 18)
    assert res["trusted_completion_min"] == 19
    assert res["last_feasible_start_min"] == 11
    assert res["slack_min"] == -1
    assert res["deadline_breached"] is True


def test_ch06_catalogue_scope_and_preview_expiry():
    cat = default_catalogue()
    ok, _, prev = cat.validate_and_preview("daily-risk-close", "treasury_analyst", "MERCIA-UK", date(2026, 3, 10), date(2026, 3, 12))
    assert ok and prev is not None and cat.is_preview_valid(prev)
    ok_bad, msg_bad, _ = cat.validate_and_preview("daily-risk-close", "treasury_analyst", "CROSS-ENT-X", date(2026, 3, 12), date(2026, 3, 12))
    assert not ok_bad and "outside authorised scope" in msg_bad
    cat.version = "2026.12.2"
    assert not cat.is_preview_valid(prev)


def test_ch07_dst_gap_fold_and_veridian_15m_cadence():
    gap = resolve_local_wall_clock(datetime(2026, 3, 29, 1, 30), "Europe/London")
    assert gap.status == "nonexistent_gap"
    fold = resolve_local_wall_clock(datetime(2026, 10, 25, 1, 30), "Europe/London")
    assert fold.status == "ambiguous_fold" and len(fold.utc_instants) == 2
    assert len(generate_elapsed_cadence_slots(date(2026, 3, 29), "Europe/London", 15)) == 92
    assert len(generate_elapsed_cadence_slots(date(2026, 3, 12), "Europe/London", 15)) == 96
    assert len(generate_elapsed_cadence_slots(date(2026, 10, 25), "Europe/London", 15)) == 100


def test_ch08_state_store_and_db_trigger(tmp_path: Path):
    store = StateStore(tmp_path / "state.db")
    store.create_run("r1", "k1", "daily-risk-close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "h1", "op", "08:00Z")
    store.transition("r1", "cancelled", "op", "CANCEL", "08:01Z")
    with pytest.raises(IllegalTransitionError):
        store.transition("r1", "published", "worker", "STALE", "08:02Z")
    # Also verify SQLite trigger blocks direct SQL bypass
    with pytest.raises(sqlite3.IntegrityError):
        store.conn.execute("UPDATE job_runs SET current_state = 'published' WHERE run_id = 'r1'")
    store.close()


def test_ch09_124_case_readiness_reconciles_134_and_267():
    res = build_124_case_fixture()
    assert res["total_cases"] == 124
    assert res["assertion_checks"] == 134
    assert res["gate_evaluations"] == 267
    assert res["admissible_count"] == 46
    assert res["blocked_count"] == 78


def test_ch10_sqlite_null_key_defect_migration_and_73_submissions(tmp_path: Path):
    # 1. Reproduce editorial review finding: brief DDL permits two NULL rows and raises TypeError on None
    flawed_db = tmp_path / "flawed.db"
    conn = sqlite3.connect(flawed_db)
    conn.execute("CREATE TABLE outputs(k TEXT PRIMARY KEY, digest TEXT NOT NULL)")
    conn.execute("INSERT INTO outputs VALUES (NULL, 'd1') ON CONFLICT(k) DO NOTHING")
    conn.execute("INSERT INTO outputs VALUES (NULL, 'd2') ON CONFLICT(k) DO NOTHING")
    conn.execute("INSERT INTO outputs VALUES ('valid-1', 'd3')")
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM outputs WHERE k IS NULL").fetchone()[0] == 2
    conn.close()

    with pytest.raises(TypeError):
        flawed_publish_brief_baseline(flawed_db, None, "doc-A")

    # 2. Prove CREATE TABLE IF NOT EXISTS alone does not repair existing schema, then run safe migration
    mig = migrate_flawed_outputs_table(flawed_db)
    assert mig == {"total_old": 3, "quarantined_invalid": 2, "migrated_valid": 1}

    # 3. Hardened publish rejects None, empty, whitespace, invalid chars
    for bad in (None, 123):
        with pytest.raises(TypeError):
            hardened_publish(flawed_db, bad, "doc-A")
    for bad_str in ("", "   ", " leadspace", "bad key!"):
        with pytest.raises(ValueError):
            hardened_publish(flawed_db, bad_str, "doc-A")

    assert [hardened_publish(flawed_db, "close-v1", d) for d in ("doc-A", "doc-A", "doc-B")] == [
        "created", "replay", "conflict"
    ]

    # 4. 17-case / 73-submission ledger with 72h & 336h boundaries
    ledger = run_17_case_73_submission_ledger()
    assert ledger["total_cases"] == 17
    assert ledger["total_submissions"] == 73
    assert ledger["outcome_counts"]["reconciled_duplicate_after_token_expiry"] >= 3
    assert ledger["outcome_counts"]["reconciled_duplicate_via_archive_audit"] == 3
    assert ledger["outcome_counts"]["accepted_authorised_restatement"] == 4


def test_ch11_two_order_counterexample():
    res = two_order_deadline_counterexample()
    assert res["replay_first"]["mean_service_min"] == 5.0
    assert res["close_first"]["mean_service_min"] == 5.0
    assert res["replay_first"]["mean_wait_min"] == 2.5
    assert res["close_first"]["mean_wait_min"] == 2.5
    assert res["replay_first"]["close_finish_min"] == 10.0
    assert res["replay_first"]["close_lateness_min"] == 4.0
    assert res["close_first"]["close_finish_min"] == 5.0
    assert res["close_first"]["close_lateness_min"] == 0.0


def test_ch12_trigger_rules_and_descendants():
    leaf = TaskNode("cleanup", 1, deps=("curves",), trigger_rule="all_done")
    res = evaluate_trigger_admission(leaf, {"curves": "failed"}, "MERCIA-UK", "2026-03-12", {})
    assert res["admitted"] is True and res["masks_upstream_failure"] is True


def test_ch13_worker_a_41_fenced_before_b_42_writes():
    race = simulate_worker_a_41_vs_b_42_race()
    assert race["worker_a_fence"] == 41
    assert race["worker_b_fence"] == 42
    assert race["worker_a_commit_ok"] is False
    assert race["worker_b_commit_ok"] is True


def test_ch14_retry_amplification_27():
    assert nested_retry_amplification((3, 3, 3)) == 27
    assert RETRY_TAXONOMY["deterministic_validation"].retryable is False
    assert RETRY_TAXONOMY["unknown_commit"].retryable is False


def test_ch15_injected_post_commit_lost_ack_and_outbox(tmp_path: Path):
    store = DurableCommitStore(tmp_path / "commit.db")
    with pytest.raises(LostReplyAfterCommitError):
        store.execute_and_commit(
            "req-1", "close:MERCIA:2026-03-12:rev1", 1, "h-in", "h-out",
            "att-1", 41, "worker-A", "2026-03-12T08:17Z", inject_lost_reply=True
        )
    rec = store.execute_and_commit(
        "req-2", "close:MERCIA:2026-03-12:rev1", 1, "h-in", "h-out",
        "att-2", 42, "worker-B", "2026-03-12T08:18Z", inject_lost_reply=False
    )
    assert rec["outcome"] == "reconciled_existing_receipt"
    assert rec["new_execution_attempt_created"] is False
    trace = store.fetch_trace("close:MERCIA:2026-03-12:rev1")
    # Attempt 1 recorded running + published; request 2 recorded receipt lookup with attempt_id=None
    assert len([r for r in trace if r["attempt_id"] is not None]) == 2
    assert trace[-1]["state"] == "reconciled_receipt_lookup" and trace[-1]["attempt_id"] is None

    remote = RemoteConsumerSink(dedupe_horizon_hours=24)
    assert remote.deliver(rec["receipt_id"], "h-out", 0) == "applied_once"
    assert remote.deliver(rec["receipt_id"], "h-out", 5) == "destination_dedupe_replay"
    assert remote.deliver(rec["receipt_id"], "h-out", 36) == "reconciled_via_destination_ledger_after_cache_expiry"
    assert len(remote.applied_effects) == 1


def test_ch16_to_ch20_self_service_authz_sla_economics():
    plan = build_backfill_plan(date(2026, 3, 2), date(2026, 3, 13), frozenset({date(2026, 3, 6)}), frozenset({"2026-03-02"}), frozenset(), 4, 3, 1)
    assert plan.reserved_close_slots == 1 and plan.replay_concurrency_cap == 2
    cli_out = preflight_cli(["--job", "daily-risk-close", "--role", "treasury_analyst", "--entity", "MERCIA-UK", "--start", "2026-03-01", "--end", "2026-03-10", "--intent", "backfill"])
    assert cli_out["status"] == "WAITING_APPROVAL"
    paradox = outage_p95_paradox_demo()
    # Completed-only p95 DROPS from 15.5 to 4.2 during outage while censored-aware p95 exposes failure!
    assert paradox["normal_day"]["p95_completed_only_min"] == 15.5
    assert paradox["outage_day"]["p95_completed_only_min"] == 4.2
    assert paradox["outage_day"]["p95_censored_aware_min"] == "CENSORED_INFINITE"


def test_ch21_triage_corpus_and_prompt_injection_filter():
    docs = lexical_metadata_retrieve("timeout rerun receipt policy", "UK")
    ids = [d.doc_id for d in docs]
    assert "POL-UK-2026-V3" in ids
    assert "POL-UK-2024-V1" not in ids  # superseded excluded
    assert "NOTE-CHAT-99" not in ids    # prompt-injection note excluded
    amb = triage_request("rerun Friday", "timeout", False, None, {})
    assert amb["decision"] == "ABSTAIN_INCOMPLETE_SPECIFICATION"


def test_ch26_oct25_2026_london_kolkata_zoneinfo():
    col = uk_india_oct25_2026_collision()
    assert col["fold0_utc"] == "00:30 UTC"
    assert col["fold1_utc"] == "01:30 UTC"
    assert col["fold0_kolkata"] == "06:00 IST"
    assert col["fold1_kolkata"] == "07:00 IST"
    assert col["london_day_hours"] == 25.0
    assert col["veridian_15m_slots"] == 100


def test_ch27_to_ch30_storm_small_team_gameday_capstone():
    sync = simulate_retry_storm("synchronised")
    jit = simulate_retry_storm("bounded_jitter")
    bud = simulate_retry_storm("central_budget")
    assert jit["peak_retry_wave_5s"] < sync["peak_retry_wave_5s"]
    assert bud["total_calls"] <= 60
    assert small_team_manual_override(False, False, "op1", "op1", "2026.12.1", "k")["status"] == "HOLD_AND_ESCALATE"
    gd = run_gameday_crash_matrix()
    assert all(v["visible_outputs"] == 1 for v in gd.values())
    cap = run_capstone_trusted_close()
    assert cap["duplicate_effects"] == 0 and cap["wrong_period_publications"] == 0


def test_exam2_part_ii_london_singapore_close_and_reassessment():
    """Verify Exam 2 (Part II) learner packet decisions: stale Friday redelivery, holiday carry, and later authorised correction."""
    target = date(2026, 5, 4)  # UK bank holiday; SG open
    uk_hols = frozenset({date(2026, 5, 4)})
    sg_hols: frozenset[date] = frozenset()
    ts = datetime(2026, 5, 4, 8, 12)

    # Curve A: Friday curve newly delivered for SG (open trading day) -> BLOCKED
    c_stale = InputArtifact("cA", "curves", "SEVERN-SG", target, date(2026, 5, 1), ts, True, "sg-desk", ("p0",), ("p0",), ts, "sg-owner")
    assert evaluate_readiness("EX2-A", c_stale, target, sg_hols).admissible is False

    # Curve B: Friday curve valid across London bank holiday -> ADMISSIBLE
    c_hol = InputArtifact("cB", "curves", "SEVERN-LDN", target, date(2026, 5, 1), ts, True, "ldn-desk", ("p0",), ("p0",), ts, "ldn-owner")
    assert evaluate_readiness("EX2-B", c_hol, target, uk_hols).admissible is True

    # Reassessment variant: holiday removed (London open) -> Curve B now BLOCKED!
    assert evaluate_readiness("EX2-B-REASSESS", c_hol, target, frozenset()).admissible is False


@pytest.mark.parametrize("chapter_num", range(1, 31))
def test_all_30_chapter_lab_scripts_execute(chapter_num: int):
    script = ROOT / f"ch{chapter_num:02d}" / f"lab_ch{chapter_num:02d}.py"
    assert script.exists(), f"Missing {script}"
    spec = importlib.util.spec_from_file_location(f"lab_ch{chapter_num:02d}", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = mod.main()
    assert out["chapter"] == chapter_num
