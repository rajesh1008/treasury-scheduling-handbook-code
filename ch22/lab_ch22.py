"""Chapter 22: Controlled Actions — runnable verification lab."""

from pathlib import Path
from tempfile import TemporaryDirectory
from treasury_sched.state import StateStore

def main() -> dict:
    with TemporaryDirectory() as d:
        s = StateStore(Path(d) / "ch22.db")
        # Race 1: Cancel wins, bumps fence, late worker rejected
        s.create_run("r_cancel_wins", "k1", "close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "h1", "op", "08:00Z")
        for st in ("admitted", "queued", "running"):
            s.transition("r_cancel_wins", st, "sys", "STEP", "08:01Z", new_fence=41 if st == "running" else None)
        s.transition("r_cancel_wins", "cancel_requested", "op", "REQ_CANCEL", "08:05Z")
        c_ok, c_msg = s.resolve_cancel("r_cancel_wins", "op", "08:06Z")
        late_ok, late_msg = s.publish_with_receipt("r_cancel_wins", "rcpt-late", "out1", 41, 1, "worker-A", "08:07Z", "att-1")
        # Race 2: Publish wins before cancel resolves
        s.create_run("r_pub_wins", "k2", "close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "h2", "op", "08:00Z")
        for st in ("admitted", "queued", "running", "validating"):
            s.transition("r_pub_wins", st, "sys", "STEP", "08:01Z", new_fence=41 if st == "running" else None)
        p_ok, _ = s.publish_with_receipt("r_pub_wins", "rcpt-win", "out2", 41, 1, "worker-A", "08:05Z", "att-1")
        c2_ok, c2_msg = s.resolve_cancel("r_pub_wins", "op", "08:06Z")
        s.close()
    return {"chapter": 22, "race1_cancel_won": c_ok, "race1_stale_blocked": not late_ok, "race2_pub_won": p_ok, "race2_cancel_rejected": not c2_ok}

if __name__ == "__main__":
    print(main())
