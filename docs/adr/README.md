# Architecture Decision Records

Decisions that closed off a real alternative, recorded when they were made.

Copy the shape of an existing record to add one. Never edit an accepted ADR's
substance.
Supersede it with a new record and link both ways.

The first four are the study's pre-registration. They fix the treatment date,
the donor pool and the outcome before any estimate exists, and
`mvbaseline.config` plus `tests/` enforce them.

0005 and 0006 were written later and are worth reading together, because they
record the two places the pre-registration proved incomplete. 0005 registers a
predictor set that then failed its own specification test and is kept as a
record of what was tried. 0006 closes a degree of freedom nobody had noticed:
notebook `05` found the choice of test statistic moving the p-value from 0.025
to 0.275, so the statistic for the second case is nominated before that data is
opened.

| # | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted | 2026-09-07 |
| [0002](0002-treatment-year-and-anticipation.md) | Treatment year is 2001; 2000 excluded as anticipation | Accepted | 2026-09-07 |
| [0003](0003-donor-pool-excludes-states-hit-by-the-same-shock.md) | Donor pool excludes states treated by the same shock | Accepted | 2026-09-07 |
| [0004](0004-outcome-series-and-published-totals.md) | Industrial electricity is the outcome; only published SEDS totals | Accepted | 2026-09-07 |
| [0005](0005-predictor-set-for-the-synthetic-control.md) | Predictor set from SEDS only, excluding state GDP | Accepted | 2026-09-08 |
| [0006](0006-test-statistic-registered-before-the-second-case.md) | Test statistic registered before the second case is opened | Accepted | 2026-09-08 |
| [0007](0007-second-case-design-initiative-937.md) | The design for the second case, Initiative 937 | Accepted | 2026-09-08 |
| [0008](0008-validation-standard-mapped-to-a-counterfactual-design.md) | The validation standard, mapped to a one-treated-unit counterfactual design | Accepted | 2026-12-09 |
| [0009](0009-utility-level-design-for-initiative-937.md) | A utility-level design for Initiative 937, registered before the data is fetched | Proposed | 2026-12-09 |
