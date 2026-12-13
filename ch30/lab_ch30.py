"""Chapter 30: Capstone Trusted Scheduling — runnable verification lab."""

from treasury_sched.ops import run_capstone_trusted_close

def main() -> dict:
    return {"chapter": 30, **run_capstone_trusted_close()}

if __name__ == "__main__":
    print(main())
