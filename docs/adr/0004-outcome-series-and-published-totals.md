# ADR-0004: Industrial electricity is the outcome, and only published SEDS totals are used

- **Status:** Accepted
- **Date:** 2026-09-07
- **Deciders:** JT Moeller

## Context

Two separate choices about the dependent variable, settled together because
both concern how SEDS is read.

**Which series.** Primary aluminum smelting is an electrolytic process, so the
load that disappeared was electricity. Washington industrial electricity
(`ESICB`) falls 45.4% in 2001. Total industrial energy across all fuels
(`TEICB`) falls 22.5% over the same year, because the non-electric fuels were
largely unaffected and dilute the signal.

**How to aggregate.** SEDS MSN codes mix published totals with their own
components. Fifty-four codes end in `ICB`, of which `TEICB` is the published
industrial total and the other 53 are its parts. Summing every code ending in
`ICB` therefore adds the total to its own components. Verified against the
current EIA release for Washington in 2000:

| Quantity | Billion Btu |
|---|---|
| `TEICB`, the published total | 546,496 |
| Sum of all 54 codes ending in `ICB` | 2,276,201 |
| Inflation factor | **4.17x** |

The exploratory notebook this project replaces did exactly that, then ran a
synthetic control on the result.

## Decision

The primary outcome is `ESICB`, industrial sector electricity consumption in
billion Btu. The secondary outcome is `TEICB`, total industrial energy, carried
through every notebook so the headline is visibly not an artefact of one series
choice. Both are named in `mvbaseline.config`.

Series are selected by explicit MSN code through
`mvbaseline.seds.select_series`, which takes one code and never aggregates
across codes. Summing components is not reachable through the module's public
interface. `tests/test_seds.py` carries a regression test that reproduces the
double-counting arithmetic on a fixture and shows `select_series` avoiding it.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| Total industrial energy (`TEICB`) as the primary outcome | Broader, and closer to how an energy manager thinks about a site's total consumption | Dilutes the signal by including fuels the intervention did not touch. The estimand is the avoided electricity of an electrolytic process |
| Sum the electricity-related component codes | Would let the analysis reason about specific fuels | This is the double-counting trap in a more careful disguise. The published totals already exist and are the authoritative figure |
| Electricity across all sectors (`TETCB` less other sectors) | Captures any load that moved between sectors | The smelters are unambiguously industrial. Widening the outcome adds residential and commercial variation that is pure noise for this question |

## Consequences

**Good:** the outcome matches the physical mechanism, the effect is large and
clearly identified, and the aggregation error that invalidated the prior
attempt is unreachable rather than merely documented.

**Bad:** reporting two outcomes means every results table has two rows where
one would read more cleanly, and the two disagree in magnitude by roughly a
factor of two. That difference has to be explained rather than hidden, in
notebook `01`.

**Revisit if:** a fuel-switching story emerges, where the smelters' load moved
to another fuel or another sector rather than disappearing, in which case the
outcome needs to widen and the ADR is superseded.
