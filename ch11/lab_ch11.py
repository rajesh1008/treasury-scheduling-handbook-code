"""Chapter 11: Queueing — runnable verification lab."""

from treasury_sched.queueing import two_order_deadline_counterexample

def main() -> dict:
    res = two_order_deadline_counterexample()
    return {
        "chapter": 11,
        "replay_first": {k: v for k, v in res["replay_first"].items() if k != "rows"},
        "close_first": {k: v for k, v in res["close_first"].items() if k != "rows"},
    }

if __name__ == "__main__":
    print(main())
