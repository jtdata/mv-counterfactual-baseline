# ADR-0002: The treatment year is 2001, and 2000 is excluded as anticipation

- **Status:** Accepted
- **Date:** 2026-09-07
- **Deciders:** JT Moeller

## Context

The study needs a single date at which the intervention begins. The exploratory
notebook that preceded this project used 1999, described in a comment as "first
year after intervention", with no intervention named anywhere in the file.

Checked against EIA SEDS, 1999 is not a break. Washington industrial
electricity consumption (`ESICB`, billion Btu):

| Year | Value | Change |
|---|---|---|
| 1998 | 128,347 | +10.8% |
| 1999 | 134,770 | **+5.0%** |
| 2000 | 120,818 | -10.4% |
| 2001 | 65,984 | **-45.4%** |
| 2002 | 53,881 | -18.3% |

1999 is a 5% increase. The 2001 fall of 45.4% is the largest single-year move
in the entire 1960 to 2022 series; the next largest is 1982 at -18.7%.

The intervention is the curtailment of Pacific Northwest primary aluminum
smelting. Regional smelters drew about 3,150 average megawatts at capacity as
Bonneville Power Administration directly served industrial customers. Western
wholesale prices rose sharply through the second half of 2000. Kaiser announced
in December 2000 that it would idle the Mead smelter near Spokane and resell
its power, expecting about $52 million from BPA, and Mead was down from January
2001. By summer 2001 all ten regional smelters were shut or intermittent and
BPA had cut supply to smelters to roughly 40% of demand, about 1,425 megawatts.

The mechanism is administrative rather than purely a price response: BPA's rate
case reducing the industrial allocation, its buyback of power from smelters,
and the five year contracts effective 1 October 2001.

## Decision

`TREATMENT_YEAR = 2001`. The reporting period runs 2001 to 2010.

`ANTICIPATION_YEARS = (2000,)`. The year 2000 is dropped from the baseline
period rather than treated as either pre or post. Curtailment had already begun
by December 2000 and the series is down 10.4% that year, so 2000 is partially
treated. Fitting the counterfactual through it pulls the baseline down and
understates avoided energy use.

Both dates are asserted in `tests/test_panel.py` so a later edit fails the
suite rather than passing silently.

## Alternatives considered

| Option | Why it was plausible | Why it was rejected |
|---|---|---|
| Treat 2000 as the first treated year | Curtailment genuinely began in December 2000, and the year is already down 10.4% | Only the last few weeks of 2000 are affected in an annual series, so most of that year is untreated. Treating it as fully post attributes untreated months to the intervention |
| Keep 2000 in the baseline period | Simpler, no gap in the pre-period | Biases the counterfactual downward and understates the effect. This is the more dangerous error because it makes the study look conservative while being wrong |
| Use 1999, as the original notebook did | It was the working assumption | The data contradicts it. 1999 is a 5% increase and no intervention occurred |

## Consequences

**Good:** the treatment date is defensible from both the historical record and
the series itself, and the anticipation window is handled explicitly rather
than absorbed into the baseline.

**Bad:** dropping 2000 leaves a one-year hole between the baseline and
reporting periods, which some estimators handle less gracefully than a
contiguous panel. Notebook `05` has to say how each one treats the gap.

**Revisit if:** a monthly or quarterly series becomes available, in which case
the anticipation window can be dated properly instead of dropped whole, and the
treatment can be placed at January 2001.

## Erratum, 2026-12-09

Factual corrections to the context. The decision is unchanged.

- The context said Western wholesale prices "rose roughly eightfold between
  April and December 2000". No primary source for that multiple was found; it
  traces to a secondary summary of California exchange prices, not Northwest
  ones. The figure is removed.
- The rejected-options table says curtailment began in December 2000 and that
  only the last few weeks of 2000 are affected. A 10.4% fall in the annual
  series is larger than a few weeks of the deemed smelter load in notebook `02`
  could produce, and notebooks `02` and `04` treat curtailment as already under
  way during 2000. That strengthens the case for withholding 2000.
- "The entire 1960 to 2022 series" refers to an earlier SEDS vintage. The
  vintage the notebooks read runs to 2024, and the 2001 fall is still the
  largest single-year fall in it (notebook `00`).
