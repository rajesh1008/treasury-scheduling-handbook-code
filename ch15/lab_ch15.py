"""Chapter 15: Output Commit — runnable verification lab."""

from pathlib import Path
from tempfile import TemporaryDirectory
from treasury_sched.commit import DurableCommitStore, LostReplyAfterCommitError, RemoteConsumerSink

def main() -> dict:
    with TemporaryDirectory() as d:
        store = DurableCommitStore(Path(d) / "ch15.db")
        lost_ack_triggered = False
        try:
            store.execute_and_commit(
                "req-1", "close:MERCIA:2026-03-12:rev1", 1, "in-h1", "out-d1",
                "att-1", 41, "worker-A", "2026-03-12T08:17Z", inject_lost_reply=True
            )
        except LostReplyAfterCommitError:
            lost_ack_triggered = True
        recovered = store.execute_and_commit(
            "req-2", "close:MERCIA:2026-03-12:rev1", 1, "in-h1", "out-d1",
            "att-2", 42, "worker-B", "2026-03-12T08:18Z", inject_lost_reply=False
        )
        remote = RemoteConsumerSink(dedupe_horizon_hours=24)
        r1 = remote.deliver(recovered["receipt_id"], "out-d1", hour=1)
        r2 = remote.deliver(recovered["receipt_id"], "out-d1", hour=2)
        r3 = remote.deliver(recovered["receipt_id"], "out-d1", hour=48)
    return {"chapter": 15, "lost_ack_triggered": lost_ack_triggered, "recovered": recovered, "remote_deliveries": [r1, r2, r3]}

if __name__ == "__main__":
    print(main())
