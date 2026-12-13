"""Chapter 05: The Duty Operator — runnable verification lab."""

from treasury_sched.clocks import evaluate_deadline_slack

def main() -> dict:
    expert_case = evaluate_deadline_slack(curve_certified_min=12, run_duration_min=5, review_duration_min=2, deadline_min=18)
    return {"chapter": 5, "expert_case_0011_escalation": expert_case}

if __name__ == "__main__":
    print(main())
