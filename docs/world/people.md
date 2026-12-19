# People: births, aging and deaths

Since [feature population](../features/population.md) the population changes: people are born, grow up, retire and die. There is no migration yet.

## Age groups
Every pop (owners, office workers, manual workers) in every region has three age groups:

| Group | Ages | What they do |
|---|---|---|
| **Children** | 0–19 | dependents of their household |
| **Working age** | 20–64 | a share of them work or look for work (the labor force) |
| **Retired** | 65+ | dependents of their household; there are no pensions yet |

The 2026 shares come from `age_shares` in `data/regions.yaml`: half of Africa's people are children, a fifth of Europe's are retired.

**The workforce follows the age groups.** Workers = working-age people × the share of them in the labor force. That share is set so 2026's workforce is as today. An aging region has fewer workers per person, so its households have more mouths per wage.

## Each week
1. **Births:** per working-age person, at a rate set so each region's 2026 births match today's `birth_rate`. Children are born into their parents' pop and household. Birth rates stay at 2026 levels.
2. **Aging:** each year a twentieth of the children reach working age and a forty-fifth of working-age people retire.
    - **New adults look for work.** They join their pop without a job and are hired like other jobless people.
    - **Retirees leave their job**, which becomes an opening.
3. **Deaths:** each age group has a death rate, set from the region's `life_expectancy` and scaled so 2026's deaths match today's `death_rate`. Today's hunger is already in these rates; only hardship beyond today's adds deaths.

## What changes death rates
- **Health care.** Death rates follow the health care people receive per person (bought and public), against 2026: `rate × (health care / 2026 level)^−0.3`, kept between half and double. Doubling health care cuts death rates by about a fifth, about two years of life.
- **Going without** ([Who goes short](needs.md#who-goes-short)):
    - people who can't afford all their basic needs: death rates **× 1.5**, about 4–5 years off life expectancy;
    - people who get less than half of them: a **famine**, **8%** of them die a year on top.

    These fall on the households that go without, so jobless households lose more people than employed ones.
- **Births** fall only in a famine: people getting less than half of their basic needs have half as many children. Hardship in general doesn't change births.

The settings are in the `people` section of `data/params.yaml`.

## Indicators
- `population`, `children`, `working_age`, `retired`; `dependency_ratio` (children and retired per working-age person); `population_vs_peak`.
- `births`, `deaths` and `deaths_from_hardship`, in millions a year at this week's rates. Deaths from hardship are those above what 2026's conditions would give.
- `hardship_deaths_total`: deaths from hardship since the start of 2026, in millions, added up week by week; `hardship_deaths_share`: the same as a share of the region's 2026 population ([feature population](../features/population.md)). Unemployment and the going-without shares count only the living, so after many deaths they look better than the region is doing.
- `life_expectancy`: today's figure plus the change since 2026, worked out from this week's death rates by age group. Three age groups give only a rough figure, so the game reports the change rather than the raw value.

Events fire when a region's population falls to 95%, 90% or 80% of its peak, in a famine (more than 1%, 5% or 20% of people getting less than half of their basic needs), and when deaths from hardship since 2026 pass 0.1%, 1%, 5%, 10% or 20% of the 2026 population.

## Money
People who die leave their savings to their household, so money is conserved. Newborns and new adults share their household's savings like everyone else.
