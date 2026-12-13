"""Chapter 19: Service Levels — runnable verification lab."""

from treasury_sched.sla import outage_p95_paradox_demo

def main() -> dict:
    return {"chapter": 19, **outage_p95_paradox_demo()}

if __name__ == "__main__":
    print(main())
