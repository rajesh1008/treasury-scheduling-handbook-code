"""Chapters 2, 7, and 26: Wall clocks, business clocks, half-open intervals, and DST calendars."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from treasury_sched.models import BusinessInterval


def half_open_day_interval(business_day: date, zone_name: str) -> BusinessInterval:
    """Return [00:00 local, next 00:00 local) converted to exact UTC instants."""
    tz = ZoneInfo(zone_name)
    start_local = datetime.combine(business_day, time(0, 0), tzinfo=tz)
    end_local = datetime.combine(business_day + timedelta(days=1), time(0, 0), tzinfo=tz)
    return BusinessInterval(
        business_date=business_day.isoformat(),
        start_utc=start_local.astimezone(timezone.utc),
        end_utc=end_local.astimezone(timezone.utc),
        zone_name=zone_name,
    )


def classify_endpoint_rows(
    interval: BusinessInterval, rows: list[tuple[str, datetime]]
) -> dict[str, list[str]]:
    """Separate rows included in [start, end) from rows excluded at/beyond endpoints."""
    included: list[str] = []
    excluded_before: list[str] = []
    excluded_at_or_after_end: list[str] = []
    for row_id, ts in rows:
        ts_utc = ts.astimezone(timezone.utc)
        if ts_utc < interval.start_utc:
            excluded_before.append(row_id)
        elif ts_utc >= interval.end_utc:
            excluded_at_or_after_end.append(row_id)
        else:
            included.append(row_id)
    return {
        "included": included,
        "excluded_before": excluded_before,
        "excluded_at_or_after_end": excluded_at_or_after_end,
    }


@dataclass(frozen=True)
class WallClockResolution:
    local_label: str
    zone_name: str
    status: str  # "unique", "nonexistent_gap", "ambiguous_fold"
    utc_instants: tuple[datetime, ...]
    policy_action: str


def resolve_local_wall_clock(
    dt_naive: datetime, zone_name: str, gap_policy: str = "shift_forward_to_valid"
) -> WallClockResolution:
    """Inspect a naive wall-clock label for DST gap (nonexistent) or fold (repeated)."""
    tz = ZoneInfo(zone_name)
    dt0 = dt_naive.replace(tzinfo=tz, fold=0)
    dt1 = dt_naive.replace(tzinfo=tz, fold=1)
    u0 = dt0.astimezone(timezone.utc)
    u1 = dt1.astimezone(timezone.utc)
    rt0 = u0.astimezone(tz).replace(tzinfo=None)
    rt1 = u1.astimezone(tz).replace(tzinfo=None)

    if rt0 != dt_naive and rt1 != dt_naive:
        # Spring-forward gap: wall clock never existed
        if gap_policy == "shift_forward_to_valid":
            shifted = u0
            action = f"Shift forward to first valid instant {shifted.astimezone(tz).isoformat()}"
            return WallClockResolution(
                local_label=dt_naive.isoformat(),
                zone_name=zone_name,
                status="nonexistent_gap",
                utc_instants=(shifted,),
                policy_action=action,
            )
        return WallClockResolution(
            local_label=dt_naive.isoformat(),
            zone_name=zone_name,
            status="nonexistent_gap",
            utc_instants=(),
            policy_action="Skip missing wall-clock slot and emit calendar audit notice",
        )

    if u0 != u1:
        # Autumn fall-back fold: wall clock occurred twice
        return WallClockResolution(
            local_label=dt_naive.isoformat(),
            zone_name=zone_name,
            status="ambiguous_fold",
            utc_instants=(u0, u1),
            policy_action="Key both runs by explicit UTC instant (fold=0 and fold=1); never key by local HH:MM alone",
        )

    return WallClockResolution(
        local_label=dt_naive.isoformat(),
        zone_name=zone_name,
        status="unique",
        utc_instants=(u0,),
        policy_action="Unique wall-clock instant mapped directly to UTC",
    )


def generate_elapsed_cadence_slots(
    day: date, zone_name: str, cadence_minutes: int = 15
) -> list[tuple[datetime, datetime]]:
    """Generate exact half-open UTC slots across a local business day (92, 96, or 100 slots at 15 min)."""
    interval = half_open_day_interval(day, zone_name)
    step = timedelta(minutes=cadence_minutes)
    slots: list[tuple[datetime, datetime]] = []
    cur = interval.start_utc
    while cur < interval.end_utc:
        nxt = min(cur + step, interval.end_utc)
        slots.append((cur, nxt))
        cur = nxt
    return slots


def uk_india_oct25_2026_collision() -> dict[str, object]:
    """Chapter 26 verified zoneinfo demonstration for 25 October 2026 UK DST fall-back."""
    lon = ZoneInfo("Europe/London")
    kol = ZoneInfo("Asia/Kolkata")
    fold0_lon = datetime(2026, 10, 25, 1, 30, tzinfo=lon, fold=0)
    fold1_lon = datetime(2026, 10, 25, 1, 30, tzinfo=lon, fold=1)
    u0 = fold0_lon.astimezone(timezone.utc)
    u1 = fold1_lon.astimezone(timezone.utc)
    k0 = u0.astimezone(kol)
    k1 = u1.astimezone(kol)
    lon_day = half_open_day_interval(date(2026, 10, 25), "Europe/London")
    day_hours = (lon_day.end_utc - lon_day.start_utc).total_seconds() / 3600.0
    slots_15m = generate_elapsed_cadence_slots(date(2026, 10, 25), "Europe/London", 15)
    return {
        "fold0_london": fold0_lon.isoformat(),
        "fold1_london": fold1_lon.isoformat(),
        "fold0_utc": u0.strftime("%H:%M UTC"),
        "fold1_utc": u1.strftime("%H:%M UTC"),
        "fold0_kolkata": k0.strftime("%H:%M IST"),
        "fold1_kolkata": k1.strftime("%H:%M IST"),
        "london_day_hours": day_hours,
        "veridian_15m_slots": len(slots_15m),
    }


def evaluate_deadline_slack(
    curve_certified_min: int,
    run_duration_min: int,
    review_duration_min: int,
    deadline_min: int,
) -> dict[str, int | bool]:
    """Chapter 5 & Expert Case Conference negative-slack calculation."""
    trusted_completion = curve_certified_min + run_duration_min + review_duration_min
    last_feasible_start = deadline_min - (run_duration_min + review_duration_min)
    slack = deadline_min - trusted_completion
    return {
        "curve_certified_min": curve_certified_min,
        "trusted_completion_min": trusted_completion,
        "last_feasible_start_min": last_feasible_start,
        "deadline_min": deadline_min,
        "slack_min": slack,
        "deadline_breached": slack < 0,
    }
