"""Chapter 07: Calendars — runnable verification lab."""

from datetime import date, datetime
from treasury_sched.clocks import resolve_local_wall_clock, generate_elapsed_cadence_slots

def main() -> dict:
    spring_gap = resolve_local_wall_clock(datetime(2026, 3, 29, 1, 30), "Europe/London")
    autumn_fold = resolve_local_wall_clock(datetime(2026, 10, 25, 1, 30), "Europe/London")
    spring_slots = len(generate_elapsed_cadence_slots(date(2026, 3, 29), "Europe/London", 15))
    normal_slots = len(generate_elapsed_cadence_slots(date(2026, 3, 12), "Europe/London", 15))
    autumn_slots = len(generate_elapsed_cadence_slots(date(2026, 10, 25), "Europe/London", 15))
    return {
        "chapter": 7,
        "spring_gap_status": spring_gap.status,
        "autumn_fold_status": autumn_fold.status,
        "veridian_15m_slots": {"spring": spring_slots, "normal": normal_slots, "autumn": autumn_slots},
    }

if __name__ == "__main__":
    print(main())
