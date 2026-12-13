"""Chapter 10: Identifiers and Deduplication — runnable verification lab."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
from treasury_sched.identifiers import (
    flawed_publish_brief_baseline, hardened_publish, migrate_flawed_outputs_table, run_17_case_73_submission_ledger
)

def main() -> dict:
    ledger = run_17_case_73_submission_ledger()
    with TemporaryDirectory() as d:
        dbp = Path(d) / "null_defect.db"
        conn = sqlite3.connect(dbp)
        conn.execute("CREATE TABLE outputs(k TEXT PRIMARY KEY, digest TEXT NOT NULL)")
        conn.execute("INSERT INTO outputs VALUES (NULL, 'a') ON CONFLICT(k) DO NOTHING")
        conn.execute("INSERT INTO outputs VALUES (NULL, 'b') ON CONFLICT(k) DO NOTHING")
        conn.execute("INSERT INTO outputs VALUES ('valid-k1', 'd1')")
        conn.commit()
        null_rows_in_flawed = conn.execute("SELECT COUNT(*) FROM outputs WHERE k IS NULL").fetchone()[0]
        conn.close()
        mig = migrate_flawed_outputs_table(dbp)
        statuses = [hardened_publish(dbp, "close-v1", x) for x in ("doc-A", "doc-A", "doc-B")]
    return {
        "chapter": 10,
        "cases": ledger["total_cases"],
        "submissions": ledger["total_submissions"],
        "null_rows_created_by_flawed_ddl": null_rows_in_flawed,
        "migration_report": mig,
        "hardened_statuses": statuses,
    }

if __name__ == "__main__":
    print(main())
