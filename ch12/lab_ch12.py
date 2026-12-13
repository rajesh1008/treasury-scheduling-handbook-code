"""Chapter 12: Dependency Resolution — runnable verification lab."""

from treasury_sched.dag import TaskNode, evaluate_trigger_admission, affected_descendants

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
