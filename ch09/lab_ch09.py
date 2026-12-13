"""Chapter 09: Data Readiness — runnable verification lab."""

from treasury_sched.readiness import build_124_case_fixture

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
