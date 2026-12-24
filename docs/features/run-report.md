# Run report

**Status:** live
**Date:** 2026-12-08

## Why
Reviewing a full run—by a human or an LLM—shouldn't require piecing together dashboard tabs and API calls. The run report exports a complete snapshot of a game at any point into a single self-contained file (Markdown for reading/LLMs, JSON for scripts), including automated sanity checks.

## How it works

### Report structure (`sim/report.py`)
Generated from the current game state at any tick (including week 0) in two equivalent formats: Markdown and JSON. Sections in order:
1. **About this file:** date reached, weeks played, seed, `data_hash`, git commit (or `"unknown"`), and units.
2. **Known issues:** pulled directly from `docs/design/known-issues.md` so reviewers can distinguish known behaviour from new bugs.
3. **Policy:** current lever values (with regional overrides), regional income tax mode (`auto` or `manual`), and the full action log (lever changes and tax-mode switches) with dates.
4. **Automatic checks:** each with pass/fail and measured values:
   - money conservation (max drift);
   - no invalid values (NaN, negative people, prices, or capacity);
   - largest week-to-week jumps in main indicators;
   - hidden labor shortages (`labor_fill < 0.5` for > 26 consecutive weeks on planned demand);
   - wellbeing swings (largest 1-year change per region after 2040; information, not a pass/fail check);
   - research within `[rd_min, rd_max]` ([research](research.md)).
5. **Events:** every triggered event with date and region.
6. **Indicator descriptions:** description, unit, and world aggregation rule from `data/metrics.yaml`.
7. **History:** every recorded indicator grouped as in [Indicators](../indicators.md), sampled by `resolution` (`year` default, `quarter`, `month`, or `week`, always including the last week reached). Tables with identical values across all cells collapse to a single line to keep size down.
8. **How the model works:** the same rules text returned by `GET /api/rules`.

JSON contains the same sections structured as data (`series` keyed by `{indicator: {region: [...], "world": [...]}}` with week dates).

### Indicators / API / dashboard
- **API:** `GET /api/report` (Markdown, `automation-sim-<date>.md`) and `GET /api/report.json` (JSON, `automation-sim-<date>.json`), both accepting `resolution=year|quarter|month|week`.
- **Dashboard:** **Run report** menu box with downloads for yearly Markdown, JSON, and quarterly Markdown without pausing the game.
- **Batch CLI:** `python -m sim.run --report` (with optional `--resolution`) writes `report.md` and `report.json` to the output directory.

## Invariants
- **Always buildable:** builds cleanly at week 0, after 1 week, and after a full run (`tests/test_report.py`).
- **Complete coverage:** every recorded indicator appears in both Markdown and JSON with every requested period.
- **Checks detect faults:** automatic checks pass on the baseline and fail when money conservation is broken.
- **Size bound:** the default yearly Markdown report for a full baseline run stays under 330 KB so it fits comfortably in an LLM context window.
