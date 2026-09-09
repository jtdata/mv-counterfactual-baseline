# ADR-0006: The test statistic is registered before the second case is opened

- **Status:** Accepted
- **Date:** 2026-09-08
- **Deciders:** JT Moeller
- **Amends:** the inference rule in `CLAUDE.md`, for notebook `07` onward.
  Does not disturb ADR-0002 through ADR-0005 or any result already reported.

## Context

Notebook `05` ran the permutation inference the repo's rules demand and found
something the pre-registration had not anticipated. The p-value depends on
which test statistic is used, and it depends on it heavily:

| Statistic | One-sided | Washington's rank | p |
|---|---|---|---|
| RMSPE ratio, the registered choice | no | 11 of 40 | 0.275 |
| RMSPE ratio, signed by the direction of the effect | yes | 5 of 40 | 0.125 |
| Avoided energy use, % | yes | 1 of 40 | 0.025 |
| Avoided % divided by baseline-fit % | yes | 4 of 40 | 0.100 |

An order of magnitude, from a choice nobody wrote down. Two causes were
diagnosed and both are properties of the statistic rather than accidents of
this panel.

The RMSPE ratio is **two-sided** while the question is not. It measures how far
the reporting period departs from the baseline fit in either direction, so six
of the ten units ranked above Washington are there because their consumption
*rose*. Massachusetts posts the largest ratio in the panel, 23.2, on avoided
energy use of minus 25%.

The ratio also **divides by baseline fit**, and Washington's fit ranks 26th of
40. A unit the method finds hard to track is penalised in the denominator. The
credibility filter that normally removes badly fitted placebos has no bite for
the same reason: it keeps units within a multiple of the treated unit's error,
and that error is large, so the tightest rung drops two states and the rank
does not move.

Notebook `05` reported the registered statistic as the result and the other
three as diagnosis, which is the only honest handling available after the fact.
Notebook `07` is a different matter. It applies this machinery to Washington's
Initiative 937, where the effect is expected to be small and may be zero, and
the data has not been analysed. Choosing the statistic after seeing those
results would repeat exactly the failure notebook `05` diagnosed, with the
excuse that the failure had been diagnosed.

## Decision

**The primary test statistic for notebook `07` is the signed RMSPE ratio**: the
post-period over pre-period root mean squared prediction error, carrying the
sign of the estimated effect, so that a unit whose consumption rose ranks as
less extreme rather than more.

Four things are registered alongside it.

**The test is one-sided, in the direction of reduced consumption.** This is
defensible in advance here in a way it was not for the smelter case, because
Initiative 937 is a renewable portfolio and conservation mandate whose intended
direction is known before any data is examined. A policy designed to reduce
consumption is tested against the null of no reduction.

**No credibility filter is applied to the primary result.** The multiple is
arbitrary, and every tightening can only remove badly fitted placebos, which
can only help the treated unit's rank. Running unfiltered is the choice least
open to the charge of tuning. The ladder at 20x, 5x and 2x is reported
underneath as sensitivity, and if the ladder disagrees with the unfiltered
result, that disagreement is the finding.

**All four statistics in the table above are reported every time,** with the
primary flagged. Notebook `05`'s problem was not that the registered statistic
was a poor choice. It was that only one had been registered, so the others
could not be shown without looking like shopping. Reporting the whole set
under a nominated primary solves both halves.

**The smallest attainable p-value is reported next to every p-value.** With 39
donors the floor is 0.025, and a reader should never have to work out whether
0.025 is a knife-edge result or the minimum the design can produce.

**The conclusion is stated on the primary statistic, whatever it says.** If the
primary does not reject and a secondary does, the reported conclusion is that
the primary did not reject. `docs/timeline.md` already commits to publishing a
null from notebook `07` if that is what the data gives; this makes the
commitment operational rather than aspirational.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| Keep the unsigned RMSPE ratio | Abadie's original statistic, the literature default, and continuity with notebook `05` | Two-sided against a one-sided question. For a policy with a known intended direction it ranks the treated unit behind units that moved the other way, which is not a comparison anybody wants |
| Avoided energy use, % | The estimand itself, needs no explanation, and one-sided | Ignores baseline fit entirely, so a unit the method cannot track can rank highly on noise alone. That is the failure mode most likely to bite when the true effect is small, which is precisely notebook `07`'s situation |
| Avoided % divided by baseline-fit % | One-sided and fit-normalised, and it was the second-best performer in notebook `05` | Not a statistic with standing in the literature, and it was constructed *after* seeing notebook `05`'s results. Registering something invented during the diagnosis it came from is the appearance of the problem this ADR exists to avoid |
| Register nothing and report all four | Maximum transparency, no choice to defend | Leaves the reader to pick, which is the same degree of freedom moved one step downstream. A pre-registration that nominates nothing has not pre-registered anything |
| Retrospectively restate notebook `05` on the new statistic | It would give p = 0.125 rather than 0.275, which is arguably a better test | Changing the statistic after seeing the answer is the exact error being guarded against. Notebook `05`'s reported result stands at p = 0.275 on the statistic that was registered when it ran |

## Consequences

**Good:** the degree of freedom that moved notebook `05`'s p-value by an order
of magnitude is closed before the second case is opened. The one-sided
direction is justified by the policy's stated intent rather than by its
measured effect. Declining to filter removes the rung-picking that a
credibility ladder otherwise invites.

**Bad:** the signed ratio still divides by baseline fit, so if Washington is
again a unit the method tracks poorly, it will again be penalised in the
denominator. That objection is known and accepted rather than solved, because
the alternative that avoids it, avoided energy use alone, has a worse failure
mode for a small effect. Notebook `07` reports the baseline fit prominently so
a reader can see whether the objection binds.

**Also bad:** one-sidedness is a commitment. If Initiative 937 turns out to be
associated with *higher* consumption, the registered test cannot detect it, and
the honest report is that the test found no reduction rather than that it found
an increase. Any increase gets reported descriptively, flagged as outside what
the registered test can speak to.

**Revisit if:** a third case has an intervention whose intended direction is
genuinely ambiguous, in which case the unsigned ratio is the right primary and
this ADR should be superseded rather than stretched.
