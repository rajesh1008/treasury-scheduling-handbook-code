"""Chapter 17: Self-Service Design — runnable verification lab."""

from treasury_sched.cli import preflight_cli

def main() -> dict:
    ok_res = preflight_cli(["--job", "daily-risk-close", "--role", "treasury_analyst", "--entity", "MERCIA-UK", "--start", "2026-03-01", "--end", "2026-03-10", "--intent", "backfill"])
    denied_res = preflight_cli(["--job", "daily-risk-close", "--role", "treasury_analyst", "--entity", "UNKNOWN-ENT", "--start", "2026-03-12", "--end", "2026-03-12", "--intent", "retry"])
    return {"chapter": 17, "large_fanout_preflight": ok_res, "denied_preflight": denied_res}

if __name__ == "__main__":
    print(main())
