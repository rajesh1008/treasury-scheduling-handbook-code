"""Chapter 24: Adapter Comparison — runnable verification lab."""

from treasury_sched.adapters import ADAPTER_COMPARISON_TABLE, simulate_k8s_cronjob_dual_schedule_collision

def main() -> dict:
    return {
        "chapter": 24,
        "mapped_concepts": len(ADAPTER_COMPARISON_TABLE),
        "k8s_collision": simulate_k8s_cronjob_dual_schedule_collision(),
    }

if __name__ == "__main__":
    print(main())
