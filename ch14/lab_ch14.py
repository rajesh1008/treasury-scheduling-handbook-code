"""Chapter 14: Retry Classification — runnable verification lab."""

from treasury_sched.retries import nested_retry_amplification, RETRY_TAXONOMY

def main() -> dict:
    return {
        "chapter": 14,
        "nested_3x3x3_calls": nested_retry_amplification((3, 3, 3)),
        "retryable_classes": [k for k, v in RETRY_TAXONOMY.items() if v.retryable],
        "non_retryable_classes": [k for k, v in RETRY_TAXONOMY.items() if not v.retryable],
    }

if __name__ == "__main__":
    print(main())
