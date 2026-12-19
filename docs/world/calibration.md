# Calibration and settle-in

The 2026 starting point is **solved**, not hand-set, so that the economy starts in balance with the starting values in `data/`:

- Owner income is pinned at 0.6 × the wage bill (`production.owner_income_to_wages`). Without this there is a whole family of solutions, one of them with zero profit ([decision 2](../design/decisions.md)).
- Each region's production of global goods is scaled until its trade roughly balances.
- Labor needs per unit of output are scaled per region, so starting jobs match the starting workforce.
- **Research** ([feature research](../features/research.md)): each region spends its R&D share of GDP (`investment.rd_gdp_share`) on research. 70% buys work: first the research work its researchers and research agents do, then knowledge work for support staff; 30% buys compute. The government pays `rd_funding` × its revenue and owners the rest, which sets each region's 2026 research share of investment (kept between `rd_min` and `rd_max`).
- Building capacities are set so that every line runs at 95% utilization.
- **Births and deaths** ([People](people.md)): birth rates per working-age person and death rates per age group are set at the first played week so that each region's births and deaths match today's `birth_rate` and `death_rate`, with today's hunger included. Health care per person is measured then, as the level death rates are compared with.
- Each region's **income spread** is set so the share of people who can't afford all their basic needs matches today's undernourishment ([Who goes short](needs.md#who-goes-short)).

Then the world runs **156 weeks with technology and automation frozen** (robots only replace retirements), so prices and wages settle before 2026; drift is under about 1% ([decision 3](../design/decisions.md)). The [owners' decisions](owners.md) are measured against the "normal" margins and returns at this point, and the 2026 wages are the reference for the wage indices and the [minimum wage](labor.md#minimum-wage).
