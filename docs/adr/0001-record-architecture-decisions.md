# ADR-0001: Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-09-07
- **Deciders:** JT Moeller

## Context

This project estimates a causal quantity from observational data. Almost every
number it produces depends on a choice that could have gone another way: which
year counts as treated, which states are allowed into the donor pool, which
series is the outcome. Those choices are exactly the ones a reader should be
able to interrogate, and exactly the ones that are easiest to quietly revise
until the answer looks better.

A study that reports only its final specification is indistinguishable from a
study that tried forty and reported the best.

## Decision

Every choice that closes off a real alternative gets an ADR in `docs/adr/`,
recorded when it is made rather than reconstructed afterwards. Design decisions
that determine the estimate, in particular the treatment date, the donor pool
and the outcome variable, are recorded **before** the corresponding notebook
runs, and the constants live in `mvbaseline.config` where a test can assert
them.

An accepted ADR is never edited in substance. It is superseded by a new record,
and the two link to each other.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| Document decisions in the notebooks only | Fewer files, and the reasoning sits next to the code | A notebook is rewritten every time it is re-run. The record of why a donor was excluded must outlive the cell that excluded it |
| Write the ADRs at the end, once the analysis settles | Faster while exploring, and the final story is cleaner | Removes the whole point. A pre-registration written after the result is not a pre-registration |

## Consequences

**Good:** a reader can check the specification against the record and see that
the donor pool was fixed before the estimate existed. The constants being in
`config.py` with tests means a silent change breaks the suite.

**Bad:** more friction. Changing the treatment date during exploration means
writing a superseding ADR rather than editing a number.

**Revisit if:** the ADR count grows past roughly twenty and an index by theme
becomes more useful than the flat chronological list.
