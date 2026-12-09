# mv-counterfactual-baseline

## What this project is

A counterfactual baseline study at state-economy scale that borrows the
measurement and verification frame: estimate avoided industrial electricity use
in Washington after the 2001 Pacific Northwest aluminum smelter curtailment,
against a baseline built from a comparison group of other states. Track A of
the portfolio.

It is **not** building-scale M&V, and the prose must never imply it is. The
unit is a state, the data is annual, the intervention is a curtailment rather
than an efficiency measure, there is no weather model, and the counterfactual
comes from donor states rather than the unit's own history. The README section
"How this fits M&V, and where it does not" is the canonical statement of that;
keep every other description consistent with it. Call the result avoided energy
use, never savings in the efficiency sense.

The deliverable is a defensible number with its uncertainty, and a comparison
that tests the registered hypothesis that **the donor pool decision matters more
than the estimator choice**. Notebook `06` refuted it by median shift: the donor pool rule is
the smallest design lever measured, though it moves matrix completion by 12.8
points, and three other design decisions move the answer more than the
estimator does. Report it as refuted, never as shown.
Everything else exists to make the number and that comparison credible.

Read `docs/timeline.md` for the notebook sequence and `docs/adr/README.md` for
decisions already settled.

## Standards

@docs/standards/coding.md
@docs/standards/notebooks.md
@docs/standards/validation.md

## The rules that govern this repo

**The design is pre-registered.** The treatment year, the donor pool and the
outcome series are fixed in `mvbaseline.config`, recorded in ADR-0002, 0003 and
0004, and asserted in `tests/`. They were set before any estimate existed.
Changing one is a superseding ADR, never an edit to a number. If an analysis
would look better with a different donor pool, that is a finding to report, not
a parameter to adjust.

**No estimate without inference.** One treated unit means conventional standard
errors do not apply. Every point estimate ships with placebo inference:
permutation across donors, a test statistic, and its p-value alongside the
smallest p-value the donor count can produce. A bare average treatment effect
with a standard error next to it is the exact mistake the prior attempt made.

The statistic is **not** a free choice. Notebook `05` found it moving the
p-value from 0.025 to 0.275 across four defensible options, which is a
researcher degree of freedom nobody had registered. For notebooks `00` through
`06` the statistic is the unsigned RMSPE ratio and those results stand as
reported. From notebook `07` onward it is the **signed** RMSPE ratio, one-sided
in the direction the intervention intends, unfiltered, with all four statistics
reported and the primary flagged. See ADR-0006. Choosing a statistic after
seeing the answers it produces is the failure this rule now exists to prevent.

**Both outcomes, always.** `ESICB` and `TEICB` are carried through every
notebook. They disagree by roughly a factor of two. Reporting only the larger
one would be choosing the flattering series.

**Never sum SEDS component codes.** `TEICB` is the published industrial total
and the other 53 codes ending in `ICB` are its parts. Summing them all
double counts by 4.17x. Go through `mvbaseline.seds.select_series`, which takes
one MSN and cannot aggregate.

## Layout

```
src/mvbaseline/    importable logic: config, seds, panel, plotting, cli
notebooks/         numbered narrative, jupytext-paired
docs/adr/          decision records, including the pre-registration
docs/standards/    the rules this repo follows (published with the repo)
data/              gitignored; fetched by `mvbaseline fetch`
reports/figures/   exported charts referenced by the notebooks
scripts/           build_site.py renders executed notebooks to HTML
```

## Commands

```powershell
uv sync                      # create/refresh the environment
uv run mvbaseline fetch seds # download EIA SEDS into data/raw
uv run pytest                # tests
uv run ruff check --fix .    # lint
uv run ruff format .         # format
uv run jupytext --sync notebooks/*.ipynb
.\make.ps1 nb                # execute all notebooks into reports/executed
.\make.ps1 site              # render executed notebooks to reports/_site
.\make.ps1 publish           # push the site to gh-pages
```

## Working notes for Claude

- Do not add a dependency without saying what it replaces and why the stdlib or
  an existing dep will not do. Prefer implementing the simpler estimators
  directly so the notebook shows the mechanism rather than hiding it in a call.
- Do not put modelling logic in a notebook. Put it in `src/mvbaseline/` and
  import it.
- Treat `data/` as read-only once fetched. Derived artefacts go to
  `data/interim/` and `data/processed/`, never over the raw files.
- No results are ever hardcoded into prose. If prose needs a number, the
  notebook computes it and the prose copies the output.
- Use M&V vocabulary correctly and define it once on first use. The audience
  includes energy engineers who will notice if "avoided energy use" and
  "normalised savings" are used interchangeably, and data scientists who have
  never met either term.
- No em-dash characters anywhere, per the workspace standing order.

## Restart the kernel after `src/` changes

Python caches imported modules, so a running Jupyter kernel keeps serving the
copy of `mvbaseline` it first imported. Adding a constant or a function to
`src/` and re-running the cell gives `ImportError: cannot import name ...`
from the correct file path, which reads like a missing definition and is not
one.

Kernel, then Restart Kernel and Run All Cells. To confirm the package itself is
fine rather than the kernel, run the notebook headlessly, which always uses a
fresh kernel:

```powershell
uv run papermill notebooks\01_data_and_traps.ipynb reports\executed\check.ipynb
```

The notebooks deliberately do not carry `%autoreload`. They are published
artefacts and `docs/standards/notebooks.md` requires them to run top to bottom
in a fresh kernel, which is the state papermill and the site build use.
