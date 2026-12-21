<div class="wiki-hero" markdown>
<div class="wiki-hero-top">
<img class="wiki-hero-logo" src="assets/generated/favicon.svg" alt="Automation Sim">
<div>
<h1>Automation Sim</h1>
<p class="wiki-hero-sub">Economic simulation of 2026–2050 · 7 regions · weekly ticks · humans, AI agents &amp; robots</p>
</div>
</div>

<p class="wiki-hero-lead">A grand-strategy-style <strong>economic simulation</strong> in which human work is gradually taken over by AI agents and robots. The player is an abstract "spirit of progress" who sets government tax and transfer policy and watches the economy react. There is no win condition: the game reports indicators.</p>

<div class="wiki-portrait-strip" markdown>
<span class="wiki-portrait-chip" style="--c:#5fd08a" markdown><img src="assets/generated/pops/capitalists.webp" alt="Owners"> [Owners](world/pops.md)</span>
<span class="wiki-portrait-chip" style="--c:#6fb3ff" markdown><img src="assets/generated/pops/knowledge_workers.webp" alt="Knowledge workers"> [Knowledge workers](world/pops.md)</span>
<span class="wiki-portrait-chip" style="--c:#3f7fd0" markdown><img src="assets/generated/pops/manual_workers.webp" alt="Manual workers"> [Manual workers](world/pops.md)</span>
<span class="wiki-portrait-chip" style="--c:#4fd1c5" markdown><img src="assets/generated/pops/researchers.webp" alt="Researchers"> [Researchers](world/pops.md)</span>
<span class="wiki-portrait-chip" style="--c:#e083c6" markdown><img src="assets/generated/pops/service_workers.webp" alt="Service workers"> [Service workers](world/pops.md)</span>
<span class="wiki-portrait-chip" style="--c:#ff9f4d" markdown><img src="assets/generated/pops/artisans.webp" alt="Artisans"> [Artisans](world/pops.md)</span>
<span class="wiki-portrait-chip" style="--c:#b98cff" markdown><img src="assets/generated/pops/agentic_knowledge_workers.webp" alt="Agents"> [Agents](world/pops.md#agents-and-robots)</span>
<span class="wiki-portrait-chip" style="--c:#dcc6ff" markdown><img src="assets/generated/pops/agentic_researchers.webp" alt="Agentic researchers"> [Agentic researchers](world/pops.md#agents-and-robots)</span>
<span class="wiki-portrait-chip" style="--c:#ffc14d" markdown><img src="assets/generated/pops/robotic_manual_workers.webp" alt="Robots"> [Robots](world/pops.md#agents-and-robots)</span>
<span class="wiki-portrait-chip" style="--c:#ffe09e" markdown><img src="assets/generated/pops/robotic_service_workers.webp" alt="Robotic service workers"> [Robotic service workers](world/pops.md#agents-and-robots)</span>
</div>
</div>

**Two players use the same game through one API:**

- **A human**, through the browser dashboard at `http://steamdeck.local:8080`, served by the Steam Deck over the local network.
- **An autonomous AI agent** running on the Deck, through an MCP server (planned, see [milestones](design/milestones.md)).

## How to read this wiki

<div class="wiki-grid" markdown>
<div class="wiki-card" markdown>
<div class="wiki-card-head" markdown><span class="wiki-card-icon">🎮</span> [Getting started](playing/getting-started.md)</div>

Open the dashboard, step through time, and explore [the dashboard](playing/dashboard.md) and policy [levers](playing/levers.md).
</div>
<div class="wiki-card" markdown>
<div class="wiki-card-head" markdown><span class="wiki-card-icon">🌍</span> [How the world works](world/units.md)</div>

Start with time, money and units, then trace [pops](world/pops.md), [buildings](world/buildings.md), [goods](world/goods.md), and [the weekly tick](world/tick.md).
</div>
<div class="wiki-card" markdown>
<div class="wiki-card-head" markdown><span class="wiki-card-icon">📊</span> [Indicators and events](indicators.md)</div>

Understand what every chart measures and when milestone or crisis events fire.
</div>
<div class="wiki-card" markdown>
<div class="wiki-card-head" markdown><span class="wiki-card-icon">📚</span> [Reference (generated)](reference/index.md)</div>

Exact numbers, recipes, starting values, and curves rebuilt from `data/` on every deploy.
</div>
<div class="wiki-card" markdown>
<div class="wiki-card-head" markdown><span class="wiki-card-icon">🔌</span> [API &amp; developers](dev/api.md)</div>

Connect a script or autonomous agent, run tests, and see [how the code is structured](dev/architecture.md).
</div>
<div class="wiki-card" markdown>
<div class="wiki-card-head" markdown><span class="wiki-card-icon">📐</span> [Features, vision &amp; design](features/index.md)</div>

Feature documents, [vision notes](vision/index.md), [how to change the game](dev/features-process.md), and the [decision log](design/decisions.md).
</div>
</div>

## Where the truth lives

- **The code and the data files in `data/` are the source of truth.** The *How the world works* pages explain them and the reasons behind them.
- The **Reference** pages are generated from `data/` and the code each time the game is deployed. They can't go out of date.
- The hand-written pages are kept in sync by the change process: every change in behaviour starts as a [feature document](features/index.md), and the same commit updates the code, the tests and this wiki. Tests check that every lever, indicator and API route is documented.

## In the current version

- 7 world regions, aggregated pops, market economy, weekly ticks.
- Agents and robots are **pops** that sell labor and belong to the owners (capitalists) of a region.
- Technology driven by R&D, so automation growth emerges from the economics.
- Tax, transfer and wage levers, globally or per region.
- Indicators recorded every week, events, repeatable runs.

**Not yet in the game:** countries, firms, logistics as a sector, exchange rates and monetary policy, win conditions, limited information, measures to keep the agent and the human on equal footing, migration between regions, factions and pop politics.
