# Needs and wellbeing

Needs are defined in `data/needs.yaml`; the numbers are on the [needs reference page](../reference/needs.md).

Each person has weekly needs for the reference living standard (North America), scaled per region by manual workers' output per worker / 850. Owners need 3× the basket.

1. **Basic:** 🍞 food, 🏠 housing, 🏥 health_care, ⚡ energy, 👕 clothing.
2. **Everyday:** 🧺 household_goods (electronics included), 🏬 services, 🖥️ compute.
3. **Comfort, then luxury** ([feature consumer-goods](../features/consumer-goods.md)): the first 2× the needs basket above needs buys more and better ordinary things (mostly 🏬 services, 🧺 household goods and 🏠 housing); whatever is left after that buys 💎 luxury_goods, 🏬 services and 🏠 housing. Ordinary goods are bought only up to needs plus comfort, so a rich household doesn't buy mountains of clothing.

**Public services** (health care and services bought by the [government](government.md#public-services-reach-people)) count first: each person's share is taken off their needs before they shop.

Households then buy **tier by tier** until their budget runs out: first the rest of the basic tier, then the everyday tier, then luxury. **All basic needs have the same priority:** a household that can't afford them all cuts food, housing, energy and health care by the same share (with food first, people in a famine would give up housing and energy instead, which so far costs them nothing).

## Who goes short
A pop is not one household ([feature population](../features/population.md)):

- **Households with and without a job.** Each worker pop's budget is split between its employed households (wages after tax, plus the benefit for idle time) and its jobless ones (unemployment benefit); both get any basic income, and savings are shared per head. People count with their dependents. Owners are one group. See [Pops](pops.md#human-pops).
- **Incomes are spread within each group.** Budgets follow a log-normal distribution around the group's average, with one **spread** per region. The game works with the formula, not with individual households, so it costs nothing extra.
- **The spread is set from today's hunger:** in 2026 the share of people who can't afford all their basic needs equals today's undernourishment, `undernourished` in `data/pops.yaml` (2% in rich regions, 15% in South Asia, 20% in Africa). Without the spread almost nobody would go short in 2026, because basic needs are scaled to each region's 2026 income. The spreads come out at 0.34–0.58, an income inequality within a group (Gini) of 0.19–0.31.

Two indicators follow from this:

- **`going_without`:** the share of people who can't afford all their basic needs after public services. Per group: `going_without.employed` and `going_without.jobless`.
- **`going_without_severe`:** the share who get less than half of them. A shortage in the shops (usually a few percent) cuts everyone's basic needs by that share; it counts here, not in `going_without`, so a 3% shortage doesn't count everyone as going without.

**Going without costs lives** ([feature population](../features/population.md)): people who can't afford all their basic needs die at 1.5× the usual rates, and in a famine (less than half of basic needs) 8% of them die a year on top. See [People](people.md#what-changes-death-rates).

## Wellbeing

```
wellbeing = 0.6 × basic met + 0.3 × everyday met + 0.1 × luxury
```

"Met" counts what people actually got, so shortages lower it even when people could pay. It is the average over the spread of incomes, so a group where some people go without scores lower than one where everyone manages; that puts 2026 wellbeing at 0.84–0.95 (poorer regions lower). Wellbeing is smoothed over time (`households.wellbeing_smoothing`), so it reacts over weeks rather than at once. The weights are in `data/needs.yaml`.

## Discontent
**Discontent** is derived from low wellbeing and from a recent *fall* in wellbeing (people compare with how they lived a while ago). It is an indicator only; it doesn't change behaviour yet. Factions and pop politics are not modelled.
