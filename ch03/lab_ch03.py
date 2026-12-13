"""Chapter 03: Dependencies — runnable verification lab."""

from treasury_sched.dag import TaskNode, topological_sort, critical_path_metrics, single_worker_schedule, detect_cycle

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
