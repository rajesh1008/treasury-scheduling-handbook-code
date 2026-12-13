"""Chapter 18: Authorisation — runnable verification lab."""

from datetime import datetime
from treasury_sched.authz import EntitlementGrant, check_entitlement

def main() -> dict:
    grant = EntitlementGrant("analyst-a", "treasury_analyst", frozenset({"MERCIA-UK"}), 5, datetime(2026, 3, 12, 9, 0))
    at_admit = check_entitlement(grant, "admission", "MERCIA-UK", 3, datetime(2026, 3, 12, 8, 50))
    at_exec_expired = check_entitlement(grant, "execution", "MERCIA-UK", 3, datetime(2026, 3, 12, 9, 5))
    broad_range = check_entitlement(grant, "admission", "MERCIA-UK", 20, datetime(2026, 3, 12, 8, 50))
    return {"chapter": 18, "admit_ok": at_admit.allowed, "expired_at_exec": not at_exec_expired.allowed, "broad_range_blocked": not broad_range.allowed}

if __name__ == "__main__":
    print(main())
