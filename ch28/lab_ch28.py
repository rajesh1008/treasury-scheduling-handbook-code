"""Chapter 28: Small Team Operations — runnable verification lab."""

from treasury_sched.ops import small_team_manual_override

def main() -> dict:
    approved = small_team_manual_override(False, True, "op-backup-1", "rev-indep-2", "2026.12.1", "close:MERCIA:2026-03-12:rev1")
    held = small_team_manual_override(False, False, "op-backup-1", "op-backup-1", "2026.12.1", "close:MERCIA:2026-03-12:rev1")
    return {"chapter": 28, "with_independent_reviewer": approved, "without_qualified_reviewer": held}

if __name__ == "__main__":
    print(main())
