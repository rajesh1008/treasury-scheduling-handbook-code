"""Chapter 04: Requests and Executions — runnable verification lab."""

from treasury_sched.identifiers import canonical_request_hash, business_effect_key

def main() -> dict:
    h1 = canonical_request_hash("daily-risk-close", "MERCIA-UK", "2026-03-12", "scheduled", "r1", {"balances": "v1", "curves": "v1"})
    h2 = canonical_request_hash("daily-risk-close", "MERCIA-UK", "2026-03-12", "correction", "r1", {"balances": "v1", "curves": "v2"})
    return {
        "chapter": 4,
        "rev1_key": business_effect_key("daily-risk-close", "MERCIA-UK", "2026-03-12", 1),
        "rev2_key": business_effect_key("daily-risk-close", "MERCIA-UK", "2026-03-12", 2),
        "hash_v1": h1[:16],
        "hash_v2": h2[:16],
    }

if __name__ == "__main__":
    print(main())
