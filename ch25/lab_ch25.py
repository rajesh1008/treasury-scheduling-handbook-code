"""Chapter 25: Audit and Rollback — runnable verification lab."""

from treasury_sched.ops import AuditEvent, rebuild_audit_projection

def main() -> dict:
    events = [
        AuditEvent(1, "REQUESTED", "run-good", "alice", "analyst", "pol-3.0", "daily close"),
        AuditEvent(2, "APPROVED", "run-good", "bob", "controller", "pol-3.0", "approved"),
        AuditEvent(3, "RECEIPT_COMMITTED", "run-good", "worker-1", "worker", "pol-3.0", "rcpt-001"),
        AuditEvent(4, "NOTIFIED", "run-good", "notifier", "sys", "pol-3.0", "msg-001"),
        AuditEvent(5, "NOTIFIED", "run-good", "notifier", "sys", "pol-3.0", "msg-001"),
        AuditEvent(6, "REQUESTED", "run-missing-rcpt", "alice", "analyst", "pol-3.0", "daily close"),
        AuditEvent(7, "APPROVED", "run-missing-rcpt", "bob", "controller", "pol-3.0", "approved"),
    ]
    return {"chapter": 25, "projection": rebuild_audit_projection(events)}

if __name__ == "__main__":
    print(main())
