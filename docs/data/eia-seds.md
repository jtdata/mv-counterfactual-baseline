# Dataset card: EIA State Energy Data System

The only dataset this project uses. Required by
[`docs/standards/coding.md`](../standards/coding.md), which asks every dataset
for its source, licence, retrieval date, row count and known quirks.

## Source

| Field | Value |
|---|---|
| Publisher | US Energy Information Administration |
| Product | State Energy Data System (SEDS), consumption estimates |
| File | `use_all_btu.csv`, consumption by state, sector and source |
| URL | <https://www.eia.gov/state/seds/sep_use/total/csv/use_all_btu.csv> |
| Retrieved | 2026-09-07 |
| Vintage | `Data_Status` column reads `2024F`, meaning the 2024 estimates are final |
| Fetched by | `uv run mvbaseline fetch seds` |
| Stored at | `data/raw/seds/use_all_btu.csv`, gitignored and never committed |

## Licence and redistribution

Work of the US federal government, not subject to domestic copyright, and EIA
places no restriction on reuse. It is **not redistributed in this repository**
regardless, per the repo's rule that raw data is fetched by script and never
committed. The fetch command downloads it from the URL above.

Cite as: U.S. Energy Information Administration, State Energy Data System.

## Shape

| Field | Value |
|---|---|
| Raw CSV | 16,700 rows by 68 columns |
| Column layout | `Data_Status`, `State`, `MSN`, then one column per year 1960 to 2024 |
| Long form after melting | 825,134 rows of `(state, msn, year, value)` |
| Units reported | 52: the 50 states, the District of Columbia, and a `US` aggregate |
| MSN codes | 329 |
| Years | 1960 to 2024 |
| Value units | Billion Btu |
| Blank cells dropped in melting | 260,366 |

The blanks are not missing data in the usual sense. Most state and MSN
combinations simply do not exist in every year, because a fuel or sector was
not reported for that state. `load_seds` drops non-numeric values and logs the
count rather than filling them.

## Series this project uses

| MSN | Meaning | Role |
|---|---|---|
| `ESICB` | Electricity consumed by the industrial sector | Primary outcome, ADR-0004 |
| `TEICB` | Total industrial energy, all fuels | Secondary outcome, carried everywhere |
| `TETCB` | Total energy, all sectors | Predictor denominator |
| `ESCCB` | Commercial sector electricity | Activity proxy and predictor |
| `NGICB`, `PAICB`, `CLICB` | Industrial natural gas, petroleum, coal | Fuel-mix predictors |
| `TPOPP` | Population | Predictor |

`ESICB` is complete: 52 units, 1960 to 2024, no missing values.

## Known quirks

**Summing component codes double counts by 4.17x.** This is the trap the
project's data module exists to prevent. SEDS mixes published totals with their
own components under one naming convention. Fifty-four codes end in `ICB`:
`TEICB` is the published industrial total and the other 53 are its parts.
Summing everything ending in `ICB` gives Washington 2,276,201 billion Btu for
2000 against a published total of 546,496, a factor of 4.17. The factor differs
by state, so the error is not even a constant rescaling. `select_series` takes
a single MSN and cannot aggregate, so the mistake is unavailable rather than
merely discouraged. Notebook `01` demonstrates it.

**The two industrial series disagree by roughly a factor of two, and by design.**
`ESICB` counts electricity as delivered; `TEICB` counts all fuels. Aluminium
smelting is electrolytic, so a shock to electricity is diluted in the total.
Every notebook reports both, because reporting only the larger would be
choosing the flattering series. ADR-0004 records the choice of primary.

**Real state GDP starts in 1997.** SEDS carries `GDPRX` and `GDPRV`, which look
like the obvious economic control until you check the coverage: 1997 to 2024,
which is two years of this project's thirty-year baseline. They are excluded
for that reason, recorded in ADR-0005, rather than silently truncating the
baseline.

**Carried-forward values appear in some series.** Nevada's `ESICB` is identical
in 2000 and 2001 at 38,347 billion Btu, which reads as a 0.0% change and is
almost certainly an EIA estimation artefact rather than a genuinely flat year.
It is left as published. Nothing in the analysis depends on it, but a reader
computing year-on-year changes should not treat every exact zero as a
measurement.

**Vintages are revised.** SEDS is restated as underlying surveys are revised,
so the same MSN and year can differ between downloads. An earlier vintage used
during this project's development had 52 codes ending in `ICB` and a
double-counting factor of 4.10x, against 54 and 4.17x in the release recorded
here. Any number quoted from SEDS is a number from a vintage, and the
retrieval date above is what makes the figures in this repo reproducible.

## Processing

`mvbaseline.seds.load_seds` melts the wide CSV to long form once and caches to
`data/interim/seds_long.parquet`. `select_series` pivots one MSN to a year by
state matrix. Neither writes back to `data/raw/`, which is immutable once
fetched.
