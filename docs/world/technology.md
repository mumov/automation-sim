# Technology

There are three technology tracks, defined in `data/tech.yaml`. **Each region has its own level T** on each track; all start at 1 in 2026 ([feature research](../features/research.md)). The [technology reference page](../reference/technology.md) has every parameter and a table of the curves.

```
ΔT_r = rate · (RD_r / RD_ref)^α · T_r^β · (1 − T_r / T_max)  +  spill · (T_frontier − T_r)       per week
```

- **RD_r** is the research the region bought this week for the track, in units of work and compute at 2026 prices: research work (from researchers or agents), support work (knowledge work: technicians and staff) and compute, paid by its owners' R&D budget plus its government's [`rd_funding`](../playing/levers.md#rd_funding). How much is spent, and how it is split over the tracks, is decided by the owners ([below](#who-pays-for-research)). When agents make research work cheaper, the same budget buys more units: the `research_units` indicator shows research against the region's own 2026 research ([feature research](../features/research.md)).
- **RD_ref** is the 2026 research of the region that bought the most units (East Asia, where work is cheapest), so the 2026 leader advances at the speed the whole world used to. Others advance more slowly, in proportion to their research (α = 0.5: four times the research, twice the speed).
- **Spillover:** regions behind the leader (`T_frontier`, the highest level) close 20% of the gap a year (`spillover_per_year`).
- `T^β` makes progress build on itself; `(1 − T/T_max)` slows it near the ceiling.
- Agents can do the work research buys, which feeds back into agent technology.

## Who pays for research
Owners spend on research according to the costs it could cut ([decision 25](../design/decisions.md)). Each region tracks three **bills** (smoothed, at planned output):

| Bill | Research it pulls |
|---|---|
| all mental work needed × its wages (whether humans or agents do it) | agent |
| all physical work needed × its wages | robot |
| producers' spending on goods inputs | production |

```
research budget = max( 2026 budget × Σ_track  base share × (bill / 2026 bill),   2026 share × investment )
```

**2026 research** comes from R&D data ([feature research](../features/research.md)): each region spends its R&D share of GDP (`rd_gdp_share`: North America 3.4%, Europe 2.2%, East Asia 2.6%, South Asia 0.65%, Latin America 0.6%, Africa 0.4%, Middle East & North Africa 0.9%). The government's [`rd_funding`](../playing/levers.md#rd_funding) pays part of it (13–20% in rich regions, half to 70% in poorer ones) and owners pay the rest, so the owners' **2026 share** of investment differs by region: 16% in North America, 12% in East Asia, 10% in Europe, 1–3% elsewhere (at least `rd_min`, 1%). Of the 70% that buys work, the researchers and research agents are paid first; the rest buys knowledge work (support staff), in each region's fixed 2026 proportion.

The base shares are 40/30/30, so in 2026 research is split 40/30/30. Afterwards owners always spend at least their 2026 share, so research grows with their profits ([feature research](../features/research.md)); when the bills grow faster than their investment, research grows faster too. It is kept below 30% of investment. Each track gets `base share × bill / 2026 bill`, normalized: when manual work gets expensive, research moves towards robots.

## Machines carry their owners' technology
- A region's **agents** have its agent technology (output per agent, compute per agent, capability) and still work wherever in the world they earn most ([Labor](labor.md#machines)).
- **Robots** and **production recipes** use their own region's levels.

| Track | Drives | Main curves |
|---|---|---|
| **agent** | agents | output per agent `q = q0 · T^q_exp`; compute per agent `compute0 · T^compute_exp`; capability φ |
| **robot** | robots | output per robot `q = q0 · T^q_exp`; compute per robot; body cost `body_cost0 · T^body_cost_exp`; capability φ |
| **production** | all recipes & buildings | every non-labor input × `T^production_input_exp`; building output × `T^production_capacity_exp` |

## Capability φ
φ is the share of a kind of work machines **can** do: agents for mental work (from their agent technology), robots for physical work (from their robot technology):

```
φ[work] = φ_max / (1 + exp(−k · (ln T − ln(T_half · difficulty[work]))))
```

Each kind of work has a `difficulty` in `data/pops.yaml` ([feature worker-pops](../features/worker-pops.md)): 1 is the machine's general curve (`capability.agents`, `capability.robots`), below 1 machines can do the work earlier. Knowledge and manual work both have difficulty 1. **Research has 0.45** ([feature research](../features/research.md)): its clean, checkable, intelligence-only parts (math, code, ML engineering) are being automated first, so agents can do about 26% of research in 2026 and 96% about three years before office work. One difficulty for all research overstates how fast experimental research is automated; the research rework will split it ([open question 18](../design/open-questions.md)).

Both reach **100%**: there is no permanent "humans only" share ([decision 10](../design/decisions.md)).

## When machines catch up (baseline run)
In the leading region (North America since [feature research](../features/research.md)):

- **Agents can do 96% of research in late 2030**, and **96% of office work in late 2033** (East Asia and Europe within a year, the poorer regions in 2036). By 2050 one agent does the work of 7–8 knowledge workers.
- **Research grows:** with agents doing almost all research work by 2031, North America does about 9 times its 2026 research in 2035 and about 100 times in 2050; South Asia and Africa, whose research budgets stay small, only 1–3 times.
- **Robot capability passes 95% in mid-2037** (the poorer regions 2039–2040). By 2050 one robot does about 1.8 manual workers' work.

These dates come from the baseline run and move with policy, because research follows the economy.
