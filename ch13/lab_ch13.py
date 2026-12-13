"""Chapter 13: Leases and Concurrency — runnable verification lab."""

from treasury_sched.leases import simulate_worker_a_41_vs_b_42_race

def main() -> dict:
    return {"chapter": 13, **simulate_worker_a_41_vs_b_42_race()}

if __name__ == "__main__":
    print(main())
