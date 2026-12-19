# The dashboard

The dashboard (`web/`) is a single page that uses only the public [API](../dev/api.md), the same one the agent uses.

## Top bar
The code version under the logo (git commit and date; hover for when the server started), date, play/pause (**space**), 5 speeds, **+1 week**, **+1 year**, world headline numbers, and the **☰ Menu**.

## World map
A relief map of the world (Natural Earth coastlines and shaded relief, grouped into the game's regions). It opens on **Terrain**, which shows only the landscape and the region names. Picking another view tints each region by that indicator, over the terrain, and shows its value.

Scroll (or pinch, or the **+** / **−** buttons) to zoom up to 4×; drag to pan. The flat map uses the Mercator projection; zooming out past the whole map curls it into a **globe**, which you drag to spin. The buttons in the corner jump to the globe or back to the whole flat map.

The map is drawn with WebGL2 (`web/worldmap.js`). Its textures (`web/map/`) are built by the scripts in `tools/worldmap/`.

The views include **Deaths** (the share of the 2026 population who died from hardship since 2026) and **Life exp.** (life expectancy). The unemployment view counts only the living: after a famine it can look calm while the deaths view shows what happened ([feature population](../features/population.md)).

Hover for details (including the population against its peak, deaths from hardship since 2026 and life expectancy), click to select. Selecting a region switches the side panel to that region.

## Side panel tabs
The tabs show the world, or the selected region.

| Tab | Shows |
|---|---|
| **Overview** | headline numbers (including real GDP and inflation), how the work is split between machines and humans, wages, government; a **"work not done"** warning when a labor shortage leaves more than 5% of the planned work undone; **going without basics**: the share of people who can't afford all their basic needs, and how many get less than half, with a warning when that is more than a point above 2026, which becomes a **famine** warning (with deaths from hardship) when more than 1% get less than half; **population** (with its change over a year), **life expectancy**, **deaths from hardship** a year and **died from hardship since 2026** (with the share of the 2026 population), plus a standing warning once those deaths pass 0.5% of the 2026 population, which stays after a famine ends; technology levels (a region's own against the leader; for the world, the leader and how far the furthest region is behind), how research is split, and **research done** against 2026 with the share of research work done by agents ([feature research](../features/research.md)) |
| **Pops** | a treemap of every pop, humans and machines, grouped into *Humans* and *Machines*, each tile sized by its true share (pops under 0.5% of the population are left out of the map, but stay in the list); machines are split by role: *Agentic knowledge workers*, *Agentic researchers*, *Robotic manual workers* (idle robot bodies are capital and listed as a line under the machines); a clickable list with shares; and a page per pop |
| **Buildings** | **what the region makes**: a treemap of output by value at this week's prices, a block per building with a tile per good (click a tile for that building); operational building complexes, under-construction progress bars, derelicts and repair progress, maintenance warnings, effective capacity, tech efficiency and automation throughput, utilization, jobs, margins, factory output mix, and the storage each building gives; warehouses show storage instead of output (for the world: regional breakdown across all regions, including housing) |
| **Goods** | stocks of the eight storable goods ([feature stockpiling](../features/stockpiling.md)): commercial and household storage bars (warehouses vs. on-site storage), then a list of the goods, grouped into consumer goods, inputs and capital goods, with owners' stock, households' pantries, weeks of cover against target and this week's net change (for the world also each region's reserves and storage fill). Click a good for its page: stocks, spoilage, this week's flows (stored, bought, sold, drawn, spoiled), pantries per pop, robots at work and idle for robot bodies, each region's share (world), and charts of stocks, weeks of cover and price |
| **Investment** | how owners invest ([feature owner-investment](../features/owner-investment.md)): for a region, the **funding ladder** of this week (every building type and robots in order of return, with its return and hurdle, and a bar of wanted spending, solid where funded and hatched where not, placed after the options above it, against a line for the money for new capital); for the world, a **heatmap** of the share of each region's gaps funded (click a region for its ladder); then **target vs. stock** over time for every option (stock solid, target dashed, gap shaded) and **investment money by use** (research, maintenance, new buildings, robots, unspent). Hover for numbers |
| **Industry** | **trade**: exports and imports treemaps, a tile per good colored by kind (consumer goods, inputs, capital goods), with totals and the balance. For the world: who exports what and who imports what (a block per region, its goods inside), each region's trade balance, and where things are made |
| **Charts** | people and machines, employment rate, wages, GDP with real GDP and real consumption, income shares, wellbeing, who can't afford all basic needs (everyone, households with and without a job, less than half), income per person with and without a job, population by age group, births and deaths (and deaths from hardship), life expectancy, deaths from hardship since 2026, the share of work done by machines, prices per good (log scale), inflation |
| **Markets** | price, supply and demand per good, and weeks of stock held for storable goods |
| **Budget** | weekly tax receipts, requested and actual outlays, borrowing and lending, treasury cash, debt and interest arrears. The funding notice shows cuts to planned spending. Market shortages can also reduce what a region receives. |
| **Policy** | the [levers](levers.md), with per-region overrides |
| **Events** | the event log (see [Indicators and events](../indicators.md#events)) |

### A pop's page
Click a pop in the Pops tab to open its page:

- size, employment rate, people with and without a job, children / working age / retired, and the share going without basic needs;
- for each worker pop, **households with and without a job** side by side: people (with dependents), income per person, the share who can't afford all their basic needs, and the share who get less than half;
- **income sources** per person: wages, unemployment benefit, basic income, minus income tax (owners: their profit sources and investment), and the public services they receive (in kind);
- **needs met**: basic, everyday and luxury (see [Needs and wellbeing](../world/needs.md));
- **goods bought** per person against what they need, with price and shortage; public services received show as a lighter part of the bar;
- charts of the pop's income and wellbeing.

Machine pops (one per role) have the same kind of page: their earnings from that work, the share at work (agents; idle agents stay in the role they last had, as a reserve), running costs, and whether their running needs (compute, energy, machines) are met. Machines switch work freely, so a role pop is this week's snapshot of who is doing what.

## Menu
- **New game** with a seed (restart).
- **Server:** the code version, when the server started, and **Restart server**, which loads the code now on disk and starts a new game from 2026 (the current game is lost; games can't be saved). Every open dashboard reloads once the server is back.
- Links to this **wiki**, the API documentation (`/docs`), the model rules text (`/api/rules`) and the briefing (`/api/briefing`).
- **Run report:** download everything about the game so far in one file, at any time: the levers and every change to them, the game's automatic checks, the events, every indicator for every region year by year, and the model rules. **Download report** gives Markdown (about 300 KB for a full game, small enough for a chatbot), **Download data** the same as JSON, and a quarterly version is there for more detail. See [feature run-report](../features/run-report.md); the API routes are `/api/report` and `/api/report.json`.
