# Architecture Decision Records

Decisions that closed off a real alternative, recorded when they were made.

Use the `adr` skill to add one. Never edit an accepted ADR's substance.
Supersede it with a new record and link both ways.

The first four are the study's pre-registration. They fix the treatment date,
the donor pool and the outcome before any estimate exists, and
`mvbaseline.config` plus `tests/` enforce them.

| # | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted | 2026-09-07 |
| [0002](0002-treatment-year-and-anticipation.md) | Treatment year is 2001; 2000 excluded as anticipation | Accepted | 2026-09-07 |
| [0003](0003-donor-pool-excludes-states-hit-by-the-same-shock.md) | Donor pool excludes states treated by the same shock | Accepted | 2026-09-07 |
| [0004](0004-outcome-series-and-published-totals.md) | Industrial electricity is the outcome; only published SEDS totals | Accepted | 2026-09-07 |
| [0005](0005-predictor-set-for-the-synthetic-control.md) | Predictor set from SEDS only, excluding state GDP | Accepted | 2026-09-08 |
