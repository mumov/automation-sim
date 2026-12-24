# Research

**Status:** live
**Date:** 2026-12-08

## Why
Technology drives automation and productivity, so research needs to respond to economic incentives, differ by region, and treat research work separately from general office work. Expensive mental work pulls research toward agents, expensive physical work toward robots, and expensive inputs toward production; regions that invest advance first and spill over to others. Separating researchers into their own worker pop lets agents automate research earlier than general office work and makes the resulting research boom visible.

## How it works

### Model
1. **Researchers and research work.** `researchers` is a mental worker pop ([worker pops](worker-pops.md)) selling `research_work`. Research has a lower machine `difficulty` (`0.45`) than office work (`1.0`), so agents reach high capability in research earlier than in office work. It has the lowest retraining entry rate (`retrain_in: 0.0005`/week); researchers with unsold hours retrain into other pops at those pops' rates.
2. **What research buys.** `rd_work_share` (0.7) of research spending buys labor and the rest buys `compute`. In 2026, each region's total R&D spending equals its `rd_gdp_share` of GDP: the labor share pays `research_work` (researchers and research agents) first, and the remainder buys `knowledge_work` (support staff) in that region's fixed 2026 proportion. Government R&D ([`rd_funding`](../playing/levers.md#rd_funding)) pays its share of revenue and owners pay the rest.
3. **Cost signals.** Each region tracks three smoothed weekly bills at planned output:
   - **mental work:** all mental work needed × its wage (office and research, human or agent);
   - **physical work:** all physical work needed × its wage;
   - **goods inputs:** producer spending on non-labor inputs.
4. **Owners' research budget and split.**
   ```
   research budget = max( 2026 budget × Σ_track base_share × (bill / 2026 bill),  region_2026_share × investment )
   ```
   clamped between `rd_min` (1%) and `rd_max` (30%) of owners' investment. Each region's floor is its own 2026 research share of investment (derived from `rd_gdp_share`). Each track (agent, robot, production) receives `base_share × (bill / 2026 bill)`, normalized, with 40/30/30 base shares. Government `rd_funding` is added to its region's research and split the same way.
5. **Regional technology and spillover.** Each region has its own level `T` per track (starting at 1 in 2026):
   ```
   ΔT_r = rate · (RD_r / RD_ref)^α · T_r^β · (1 − T_r / T_max) + spill · (T_frontier − T_r)
   ```
   - `RD_ref` is the 2026 research units of the region that buys the most in 2026.
   - `T_frontier` is the highest level across regions on that track; `spill` closes 20% of the gap per year.
6. **Who uses which technology.** Agents carry their **owner region's** agent technology (output, compute per agent, capability) wherever they work; when agents from multiple owners work on the same kind of work in a region, the most capable sets `φ`. Robots and production use their own region's technology.

### Data / parameters
- `data/pops.yaml`: `researchers` entry (`work: research_work`, `kind: mental`, regional shares from UNESCO/OECD data, `output_per_worker` 1.3× knowledge workers, `difficulty: 0.45`, `retrain_in: 0.0005`).
- `data/goods.yaml`: `research_work` as a labor good.
- `data/tech.yaml`: track curves, `rd_share` base shares, `spillover_per_year: 0.2`.
- `data/params.yaml`: `investment.rd_work`, `rd_support_work`, `rd_work_share`, `rd_gdp_share`, `rd_min`, `rd_max`, `rd_bill_smoothing`; `households.savings.researchers`, `income_tax.researchers`, needs class multiplier `1.0`.

### Indicators / API / dashboard
- Per-region tech & research: `tech.*`, `capability.agents`, `capability.robots`, `research_share`, `research_split.*`, `research_bill.*`, `research_units` (2026 = 1).
- Standard per-pop indicators from [worker pops](worker-pops.md): `workers.researchers`, `employment_rate.researchers`, `wage.research_work`, `wage_index.research_work`, `capability.research_work`, `machine_share.research_work`, `labor_fill.research_work`.
- **Overview → Technology:** regional tech levels vs. frontier, research split, `research.units` and `research.by_agents` (`/api/state/overview`). World view shows the frontier and furthest lagging gap.

## Invariants
- **Cost responsiveness:** raising a region's `minimum_wage` raises its robot track research share (`tests/test_sim.py`).
- **Spillover:** a region doing no research closes ~20% of its gap to the frontier per year.
- **Budget bounds:** owners' research stays between each region's 2026 floor (clamped to `[rd_min, rd_max]`) and `rd_max`.
- **Research automates first:** at the same agent tech level, `φ` for `research_work` exceeds `knowledge_work`; in the baseline, research passes 96% capability before office work in every region (`tests/test_researchers.py`).
- **Retraining:** people with unsold hours move into `researchers` when research pays more, at `retrain_in`.

## Open questions
- **Research rework (planned):** split research inputs into intelligence and capital (labs), and let owners allocate R&D across fields by extrapolated returns instead of the 2026 floor and bill-driven split.
- **Jagged capability curves:** a single logistic curve with `difficulty: 0.45` limits how far research can lead office work without implying implausibly high 2026 automation ([open question 13](../design/open-questions.md)).
