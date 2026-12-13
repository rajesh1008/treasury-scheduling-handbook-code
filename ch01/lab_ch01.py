"""Chapter 01: A Job Is a Promise — runnable verification lab."""

from datetime import time
from treasury_sched.models import MERCIA_DOMESTIC, SEVERN_CROSS_BORDER, VERIDIAN_DIGITAL

def main() -> dict:
    trigger, balances, curves = time(8, 10), time(8, 5), time(8, 12)
    earliest_eligible = max(trigger, balances, curves)
    published = set()
    key = ("risk-report", "2030-03-12", "inputs-v1")
    for _ in (1, 2):
        published.add(key)
    return {
        "chapter": 1,
        "output": f"Eligible {earliest_eligible:%H:%M}; logical outputs {len(published)}",
        "institutions": [MERCIA_DOMESTIC.name, SEVERN_CROSS_BORDER.name, VERIDIAN_DIGITAL.name],
    }

if __name__ == "__main__":
    print(main())
