"""Chapter 27: A Retry Storm — runnable verification lab."""

from treasury_sched.retries import simulate_retry_storm

def main() -> dict:
    return {
        "chapter": 27,
        "synchronised": {k: v for k, v in simulate_retry_storm("synchronised").items() if k != "buckets"},
        "bounded_jitter": {k: v for k, v in simulate_retry_storm("bounded_jitter").items() if k != "buckets"},
        "central_budget": {k: v for k, v in simulate_retry_storm("central_budget").items() if k != "buckets"},
    }

if __name__ == "__main__":
    print(main())
