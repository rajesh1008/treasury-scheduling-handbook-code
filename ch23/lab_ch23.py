"""Chapter 23: Exception Routing — runnable verification lab."""

from treasury_sched.ops import ConsumerClock, IncidentGroup

def main() -> dict:
    grp = IncidentGroup(
        cause_key="curve-feed-outage:2026-03-12",
        consumers={
            "mercia_close": ConsumerClock("mercia_close", "2026-03-12", "00:18Z", "uk-desk"),
            "severn_ldn": ConsumerClock("severn_ldn", "2026-03-12", "08:30Z", "ldn-desk"),
            "veridian_eod": ConsumerClock("veridian_eod", "2026-03-12", "23:45Z", "dig-desk"),
        },
    )
    first_sent = grp.send_grouped_notice("notice-1", "rates-owner")
    dup_sent = grp.send_grouped_notice("notice-1", "rates-owner")
    grp.recover_consumer("mercia_close")
    still_blocked = [c.consumer_id for c in grp.active_blocked_consumers()]
    return {"chapter": 23, "first_sent": first_sent, "duplicate_suppressed": not dup_sent, "still_blocked": still_blocked}

if __name__ == "__main__":
    print(main())
