"""Chapter 29: Game-Day Recovery — runnable verification lab."""

from treasury_sched.ops import run_gameday_crash_matrix

def main() -> dict:
    return {"chapter": 29, "crash_matrix": run_gameday_crash_matrix()}

if __name__ == "__main__":
    print(main())
