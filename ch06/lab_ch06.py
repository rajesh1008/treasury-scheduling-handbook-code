"""Chapter 06: Job Catalogue — runnable verification lab."""

from datetime import date
from treasury_sched.cli import default_catalogue
from treasury_sched.catalogue import JobTemplate

def main() -> dict:
    cat = default_catalogue()
    ok1, msg1, prev = cat.validate_and_preview("daily-risk-close", "treasury_analyst", "MERCIA-UK", date(2026, 3, 10), date(2026, 3, 12))
    ok2, msg2, _ = cat.validate_and_preview("daily-risk-close", "treasury_analyst", "FOREIGN-ENT", date(2026, 3, 12), date(2026, 3, 12))
    # Mutate catalogue version -> preview expires
    cat.version = "2026.12.2"
    expired = not cat.is_preview_valid(prev)
    return {"chapter": 6, "valid_preview": ok1, "cross_entity_denied": not ok2, "denial_msg": msg2, "preview_expired_on_bump": expired}

if __name__ == "__main__":
    print(main())
