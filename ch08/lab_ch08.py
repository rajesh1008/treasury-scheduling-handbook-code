"""Chapter 08: State and Persistence — runnable verification lab."""

from pathlib import Path
from tempfile import TemporaryDirectory
from treasury_sched.state import StateStore, IllegalTransitionError

def main() -> dict:
    with TemporaryDirectory() as d:
        store = StateStore(Path(d) / "ch08.db")
        store.create_run("r1", "close:MERCIA:2026-03-12", "daily-risk-close", "MERCIA-UK", "2026-03-12T00:00Z", "2026-03-13T00:00Z", "Europe/London", 1, "inp1", "op1", "2026-03-12T08:10Z")
        store.transition("r1", "cancelled", "op1", "OP_CANCEL", "2026-03-12T08:11Z")
        rejected_exit = False
        try:
            store.transition("r1", "published", "worker1", "STALE", "2026-03-12T08:12Z")
        except IllegalTransitionError:
            rejected_exit = True
        store.close()
    return {"chapter": 8, "cancelled_to_published_blocked": rejected_exit}

if __name__ == "__main__":
    print(main())
