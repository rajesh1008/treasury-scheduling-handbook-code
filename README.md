# The Treasury Scheduling and Self-Service Automation Handbook — Companion Code

Chapter-wise runnable Python laboratories (`ch01/`–`ch30/`), core scheduling package (`src/treasury_sched/`), SQLite schemas (`sql/`), and automated verification suite (`tests/`) for **The Treasury Scheduling and Self-Service Automation Handbook** by **Rajesh Ranjan Mahapatra**.

## Quick Start (Offline Standard-Library Core)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e . pytest
python3 starter.py
pytest -v
```

## Repository Layout

- `starter.py` — Opening Chapter 1 eligibility (`08:12`) and single-process deduplication baseline.
- `src/treasury_sched/` — Reusable domain library covering clocks, half-open intervals, DAGs, versioned catalogues, SQLite state machines, data readiness, canonical idempotency & schema migration, queueing policies, fencing leases, retry storms, atomic commit & outbox, backfills, authorisation, censored SLAs, agent triage, adapters, and operational recovery.
- `sql/` — Authoritative SQLite DDL (`ch08_state.sql`, `ch15_outbox_commit.sql`) with `NOT NULL` trimmed key checks and transition triggers.
- `ch01/`–`ch30/` — Chapter-wise runnable verification labs (`python3 chXX/lab_chXX.py`).
- `tests/test_all_chapters.py` — 49 deterministic automated tests covering all 30 chapters, editorial verification cases, SQLite NULL-key defect reproduction and migration, and Part II Examination 2.

## Chapter Index

| Part | Chapters | Directory Links |
|---|---|---|
| Part I · Jobs, Requests and Clocks | Ch 01–05 | [ch01](ch01/) · [ch02](ch02/) · [ch03](ch03/) · [ch04](ch04/) · [ch05](ch05/) |
| Part II · Describing Eligible Work | Ch 06–10 | [ch06](ch06/) · [ch07](ch07/) · [ch08](ch08/) · [ch09](ch09/) · [ch10](ch10/) |
| Part III · Execution and Business Effects | Ch 11–15 | [ch11](ch11/) · [ch12](ch12/) · [ch13](ch13/) · [ch14](ch14/) · [ch15](ch15/) |
| Part IV · Self-Service and Capacity | Ch 16–20 | [ch16](ch16/) · [ch17](ch17/) · [ch18](ch18/) · [ch19](ch19/) · [ch20](ch20/) |
| Part V · Controlled Operations | Ch 21–25 | [ch21](ch21/) · [ch22](ch22/) · [ch23](ch23/) · [ch24](ch24/) · [ch25](ch25/) |
| Part VI · Recovery Under Disruption | Ch 26–30 | [ch26](ch26/) · [ch27](ch27/) · [ch28](ch28/) · [ch29](ch29/) · [ch30](ch30/) |
