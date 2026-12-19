# Baseline run

What happens if nobody touches a lever (default levers, minimum wage 0.3). These are **napkin numbers, not a forecast**: the starting data are rough estimates. Updated with [feature government](../features/government.md) (levers in real terms, real-terms public spending, and an automation tax that enters machine decisions). Values are at the start of each year; technology is the leading region's level.

| | 2027 | 2031 | 2035 | 2039 | 2043 | 2047 | 2050 |
|---|---|---|---|---|---|---|---|
| Population (millions, world) | 7,265 | 7,489 | 7,661 | 7,812 | 7,904 | 7,946 | 7,939 |
| Life expectancy (world) | 72.6 | 70.0 | 69.9 | 69.1 | 64.1 | 62.5 | 58.7 |
| Deaths from hardship (millions a year) | 0.2 | 6.7 | 7.2 | 10.5 | 28.9 | 35.3 | 48.7 |
| Children and retired per working-age person | 0.73 | 0.77 | 0.80 | 0.83 | 0.84 | 0.85 | 0.86 |
| World unemployment | 8% | 15% | 14% | 20% | 44% | 44% | 43% |
| Agents (millions, world) | 30 | 969 | 730 | 346 | 191 | 136 | 123 |
| Robots (millions, world) | 4 | 3 | 19 | 220 | 811 | 1,023 | 1,130 |
| Robots' share of manual work | 0% | 0% | 2% | 22% | 74% | 79% | 80% |
| GDP (bn credits / week, current prices) | 1,540 | 1,526 | 1,147 | 579 | 314 | 129 | 37 |
| Real GDP (2026 prices) | 1,544 | 1,467 | 1,597 | 1,713 | 2,022 | 2,210 | 2,160 |
| Real household consumption | 937 | 779 | 814 | 852 | 831 | 836 | 812 |
| Consumer prices (2026 = 1) | 1.00 | 1.09 | 0.82 | 0.41 | 0.20 | 0.08 | 0.03 |
| Government debt / GDP | 0.00 | 0.02 | 0.05 | 0.14 | 0.30 | 0.82 | 3.00 |
| Average wellbeing | 0.89 | 0.82 | 0.83 | 0.84 | 0.76 | 0.73 | 0.71 |
| Can't afford all basic needs | 10% | 19% | 22% | 23% | 45% | 52% | 56% |
| Get less than half of basic needs | 0% | 1% | 1% | 1% | 3% | 3% | 5% |
| Needs met by public services | 40% | 37% | 33% | 31% | 28% | 28% | 27% |
| Owners' share of income | 34% | 48% | 48% | 51% | 72% | 75% | 74% |
| Research, share of owners' investment | 6% | 6% | 6% | 6% | 6% | 6% | 6% |
| Agent technology (leader) | 1.3 | 2.9 | 6.7 | 12.1 | 19.8 | 26.0 | 28.3 |

## The story
- **Agents take office work in the early-to-mid 2030s.** Office workers retrain for manual work; unemployment rises to 15% in 2031 and climbs past 40% in the 2040s as robots take manual work too.
- **Research follows the bills:** agent research first, then robots while manual work is the big cost, then production in the 2040s.
- **Robots take manual work from the late 2030s** where wages are high enough: North America and Europe reach 98% of manual work by 2050 and East Asia 87%, while South Asia and Africa stay near zero.
- **Surplus deflation in the untouched baseline:** with `public_spending` held at 2026 real levels while GDP grows, unspent government surpluses drain money out of circulation and pull consumer prices down to 0.03 by 2050 (before the [government](../features/government.md) budget rules; with them the default game ends near 0.6).
- **Many go without, and that costs lives:** about **445 million people die from hardship** from 2026 to 2050 (mostly in Africa, South Asia and East Asia). By contrast, a funded phased policy (`automation_tax` 0.5, `unemployment_benefit` 0.6, and `basic_income` phased in 2035 → 2042) cuts hardship deaths to ~83 million and raises 2050 life expectancy to 73.2.

## The regions in 2050

| | population (change since 2026) | life expectancy | deaths from hardship 2026–2050 | unemployment | wellbeing | can't afford all basic needs | less than half | robots' share of manual work |
|---|---|---|---|---|---|---|---|---|
| North America | 363 M (−5%) | 62.6 | 24 M | 95% | 0.70 | 59% | 6% | 98% |
| Europe | 526 M (−12%) | 69.5 | 28 M | 95% | 0.73 | 57% | 3% | 98% |
| East Asia | 1,489 M (−12%) | 70.2 | 60 M | 78% | 0.75 | 51% | 1% | 87% |
| South Asia | 2,231 M (+9%) | 61.4 | 84 M | 19% | 0.77 | 43% | 3% | 1% |
| Latin America | 684 M (+4%) | 57.0 | 34 M | 22% | 0.64 | 74% | 6% | 36% |
| Africa | 1,926 M (+54%) | 48.6 | 159 M | 26% | 0.70 | 59% | 8% | 0% |
| Middle East & North Africa | 708 M (+26%) | 38.8 | 56 M | 46% | 0.53 | 90% | 19% | 53% |

The poorer regions are two to three years behind the leader in technology through the 2040s (Africa reaches East Asia's 2040 agent level in early 2043).

To reproduce: `.venv/bin/python -m sim.run --out out/baseline` (see [Running](../dev/running.md#batch-runs)).
