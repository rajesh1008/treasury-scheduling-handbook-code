"""Chapter 02: The Wall Clock and Business Clock — runnable verification lab."""

from datetime import date, datetime, timezone
from treasury_sched.clocks import half_open_day_interval, classify_endpoint_rows

def main() -> dict:
    iv = half_open_day_interval(date(2026, 3, 12), "Europe/London")
    rows = [
        ("r_before", datetime(2026, 3, 11, 23, 59, 59, tzinfo=timezone.utc)),
        ("r_start", datetime(2026, 3, 12, 0, 0, 0, tzinfo=timezone.utc)),
        ("r_mid", datetime(2026, 3, 12, 12, 0, 0, tzinfo=timezone.utc)),
        ("r_end", datetime(2026, 3, 13, 0, 0, 0, tzinfo=timezone.utc)),
    ]
    res = classify_endpoint_rows(iv, rows)
    return {"chapter": 2, "interval": [iv.start_utc.isoformat(), iv.end_utc.isoformat()], "classification": res}

if __name__ == "__main__":
    print(main())
