# Pops

A **pop** is a group of similar people, or of similar machines, in one region. Starting values are in `data/pops.yaml` and on the [regions reference page](../reference/regions.md). The dashboard and the API (`/api/state/pops`) show humans and machines in **one record format**, so agent pops can later get the same kinds of decisions as human pops.

## The pops at a glance

<div class="pop-grid">
  <div class="pop-card" style="--c:#5fd08a">
    <img class="pop-card-img" src="../../assets/generated/pops/capitalists.webp" alt="Owners">
    <div class="pop-card-body">
      <div class="pop-card-title">Owners (<code>capitalists</code>)</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#5fd08a"></span>human</span><span class="pill">~1% of people</span></div>
      <p class="pop-card-desc">Own buildings, agents, and robots. Earn production profits, machine earnings, and logistics income.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#6fb3ff">
    <img class="pop-card-img" src="../../assets/generated/pops/knowledge_workers.webp" alt="Knowledge workers">
    <div class="pop-card-body">
      <div class="pop-card-title">Knowledge workers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#6fb3ff"></span>human</span><span class="pill">💼 mental</span></div>
      <p class="pop-card-desc">Sell <code>knowledge_work</code>. Earn wages if employed, unemployment benefit if not, plus basic income.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#3f7fd0">
    <img class="pop-card-img" src="../../assets/generated/pops/manual_workers.webp" alt="Manual workers">
    <div class="pop-card-body">
      <div class="pop-card-title">Manual workers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#3f7fd0"></span>human</span><span class="pill">🔧 physical</span></div>
      <p class="pop-card-desc">Sell <code>manual_work</code>. Sets each region's reference living standard; easiest work to retrain into.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#4fd1c5">
    <img class="pop-card-img" src="../../assets/generated/pops/researchers.webp" alt="Researchers">
    <div class="pop-card-body">
      <div class="pop-card-title">Researchers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#4fd1c5"></span>human</span><span class="pill">🔬 mental</span></div>
      <p class="pop-card-desc">Sell <code>research_work</code>. ~1% of workers in rich regions, far fewer elsewhere; hardest work to enter.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#e083c6">
    <img class="pop-card-img" src="../../assets/generated/pops/service_workers.webp" alt="Service workers">
    <div class="pop-card-body">
      <div class="pop-card-title">Service workers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#e083c6"></span>human</span><span class="pill">🤝 physical</span></div>
      <p class="pop-card-desc">Sell <code>service_work</code> in health care and services. Robots can do at most 80% of it; 20% stays human.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#ff9f4d">
    <img class="pop-card-img" src="../../assets/generated/pops/artisans.webp" alt="Artisans">
    <div class="pop-card-body">
      <div class="pop-card-title">Artisans</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#ff9f4d"></span>human</span><span class="pill">🪡 physical</span></div>
      <p class="pop-card-desc">Sell <code>artisan_work</code> for luxury goods. Purely human craft work, never done by machines.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#b98cff">
    <img class="pop-card-img" src="../../assets/generated/pops/agentic_knowledge_workers.webp" alt="Agentic knowledge workers">
    <div class="pop-card-body">
      <div class="pop-card-title">Agentic knowledge workers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#b98cff"></span>machine · agents</span><span class="pill">💼 mental</span></div>
      <p class="pop-card-desc">AI agent instances doing office work worldwide. Cost compute &amp; energy; earnings go to owners.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#dcc6ff">
    <img class="pop-card-img" src="../../assets/generated/pops/agentic_researchers.webp" alt="Agentic researchers">
    <div class="pop-card-body">
      <div class="pop-card-title">Agentic researchers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#dcc6ff"></span>machine · agents</span><span class="pill">🔬 mental</span></div>
      <p class="pop-card-desc">AI agent instances doing R&amp;D work (difficulty 0.45), feeding back into faster tech progress.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#ffc14d">
    <img class="pop-card-img" src="../../assets/generated/pops/robotic_manual_workers.webp" alt="Robotic manual workers">
    <div class="pop-card-body">
      <div class="pop-card-title">Robotic manual workers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#ffc14d"></span>machine · robots</span><span class="pill">🔧 physical</span></div>
      <p class="pop-card-desc">Built from 🦾 <code>robot_bodies</code>. Work in their owners' region; idle bodies sit in commercial storage.</p>
    </div>
  </div>
  <div class="pop-card" style="--c:#ffe09e">
    <img class="pop-card-img" src="../../assets/generated/pops/robotic_service_workers.webp" alt="Robotic service workers">
    <div class="pop-card-body">
      <div class="pop-card-title">Robotic service workers</div>
      <div class="pop-card-meta"><span class="pill"><span class="pill-dot" style="--c:#ffe09e"></span>machine · robots</span><span class="pill">🤝 physical</span></div>
      <p class="pop-card-desc">Robots deployed to health care and services, capped at 80% of service work so human roles remain.</p>
    </div>
  </div>
</div>

| Pop | Sells | Income | Notes |
|---|---|---|---|
| <span class="pop-inline" style="--c:#5fd08a"><img src="../../assets/generated/pops/capitalists.webp" alt="Owners">**capitalists** ("owners")</span> | — | production profits, agents' and robots' earnings, logistics income | about 1% of people; grows with its own births |
| <span class="pop-inline" style="--c:#6fb3ff"><img src="../../assets/generated/pops/knowledge_workers.webp" alt="Knowledge workers">**knowledge_workers**</span> | 💼 knowledge work (mental) | wages if employed, unemployment benefit if not, basic income | has an **employment rate** |
| <span class="pop-inline" style="--c:#3f7fd0"><img src="../../assets/generated/pops/manual_workers.webp" alt="Manual workers">**manual_workers**</span> | 🔧 manual work (physical) | same as knowledge workers | has an **employment rate** |
| <span class="pop-inline" style="--c:#4fd1c5"><img src="../../assets/generated/pops/researchers.webp" alt="Researchers">**researchers**</span> | 🔬 research work (mental) | same as knowledge workers | about 1% of workers in rich regions, far fewer elsewhere ([feature research](../features/research.md)) |
| <span class="pop-inline" style="--c:#e083c6"><img src="../../assets/generated/pops/service_workers.webp" alt="Service workers">**service_workers**</span> | 🤝 service work (physical) | same as knowledge workers | everyone serving customers in health care and services; robots can do at most 80% of it ([feature human-only-work](../features/human-only-work.md)) |
| <span class="pop-inline" style="--c:#ff9f4d"><img src="../../assets/generated/pops/artisans.webp" alt="Artisans">**artisans**</span> | 🪡 artisan work (physical) | same as knowledge workers | craft work in luxury goods; never done by machines ([feature human-only-work](../features/human-only-work.md)) |
| <span class="pop-inline" style="--c:#b98cff"><img src="../../assets/generated/pops/agentic_knowledge_workers.webp" alt="Agents">**agents**</span> | 💼 🔬 mental work × q | earnings go to their owners | one unit = one running AI agent instance |
| <span class="pop-inline" style="--c:#ffc14d"><img src="../../assets/generated/pops/robotic_manual_workers.webp" alt="Robots">**robots**</span> | 🔧 physical work × q | earnings go to their owners | built from 🦾 `robot_bodies` |

## Worker pops are a list
The worker pops are listed in `data/pops.yaml` under `workers` ([feature worker-pops](../features/worker-pops.md)), and the code loops over that list, so a new pop is mostly data. Each worker pop sells **one kind of work**, which no other pop sells, and has:

- `kind`: **mental** work can be done by local humans or by agents from any region; **physical** work by local humans or by robots in the region. This one attribute decides which machines can do the work.
- `share` of the non-owner population and `output_per_worker` (the 2026 weekly wage) per region;
- `difficulty`: how hard the work is for machines (it shifts their capability curve, see [Technology](technology.md#capability)); a ceiling per machine pop, `phi_max_by_pop` in `data/tech.yaml`, caps the share machines can ever do (0 = human-only work);
- `retrain_in`: how easily people of other pops looking for work can move into it ([Labor](labor.md#rosters-quitting-and-retraining)).

Owners stay a separate pop in code: they sell no work, aren't hired and don't retrain.

| Worker pop | Work | Kind | Difficulty | `retrain_in` (a week) |
|---|---|---|---|---|
| knowledge_workers | knowledge work (office work) | mental | 1 | 0.3% |
| manual_workers | manual work | physical | 1 | 2% |
| researchers | research work | mental | 0.45 | 0.05% |
| service_workers | service work | physical (robots at most 80%) | 1 | 0.3% |
| artisans | artisan work | physical (never machines) | 1 | 0.3% |

**Researchers** ([feature research](../features/research.md)) were carved out of the knowledge workers in 2026. Their shares come from UNESCO / OECD researchers per 1,000 employed (North America 1%, Europe 0.9%, East Asia 0.4%, the Middle East & North Africa 0.15%, Latin America 0.08%, South Asia 0.03%, Africa 0.02%): about 9 million researchers. They earn 1.3 times what knowledge workers earn. Research is easier for agents than office work (difficulty 0.45, see [Technology](technology.md#capability)) and the hardest work for people to move into.

**Service workers and artisans** ([feature human-only-work](../features/human-only-work.md)) were carved out of knowledge and manual workers in 2026, with the work that moved (`tools/derive_human_only_pops.py`). Service workers are everyone serving customers in medical centres and service hubs (nurses, carers, shop and hospitality staff, and for now doctors, teachers and lawyers): 29–43% of non-owner people, paid the blend of the wages they brought. Medical centres and service hubs keep only a little knowledge work (administration) and manual work (janitors, repairs). Artisans do the craft work in luxury goods: 0.4–4.7% of non-owner people (Europe the most), paid like manual workers in 2026. Robots can do at most 80% of service work and none of artisans' work, so these are the jobs that remain when everything else is automated, and their wages depend on who buys services, health care and luxury goods.

## Human pops
- Each worker pop has `N` (people) and `emp` (people in households whose worker has a job). **Employment rate = emp / N.**
- **There is no separate "unemployed" pop.** Jobless people stay in their pop and get benefits instead of wages, so a pop's needs met and wellbeing reflect the mix of both ([decision 8](../design/decisions.md)).
- **But they are separate households.** A worker pop's budget is split between households with a job (wages after tax) and without (benefit), each tracked with its own smoothed income per person; both get any basic income, and savings are shared per head. Incomes are spread within each group, so the game knows what share of people can't afford their basic needs ([Who goes short](needs.md#who-goes-short), [feature population](../features/population.md)).
- **Age groups:** each pop has children (0–19), working-age people (20–64) and retired people (65+). The population changes with births and deaths ([People](people.md), [feature population](../features/population.md)); people move between the worker pops by [retraining](labor.md#rosters-quitting-and-retraining). There is no migration yet.
- **Workers per person** (per pop) = working-age share × the share of working-age people in the labor force (set so 2026's workforce is as today, the old `participation`). The rest are dependents. Benefits go to jobless workers, `(N − emp) × workers per person`, and to the idle time of the employed ([feature worker-pops](../features/worker-pops.md)).
- Each pop holds **savings**, which it spends down slowly (see [Owners' decisions](owners.md#budgets)).

## Agents and robots
- **Agents** are counted where their owners live, even when they work elsewhere. Each region's agents carry its agent technology and work wherever in the world they earn most. Owners add agents while agents pay off (see [Owners' decisions](owners.md)).
- **Robots** work in their owners' region. They are built from robot bodies bought with investment (one robot per `body_cost` credits of bodies) and 0.2% of them retire each week.
- One agent does `q_agent` of a human knowledge worker's work; one robot does `q_robot` of a manual worker's. Both grow with their owners' region's [technology](technology.md).
- Their earnings (minus the automation tax and their running costs: compute, energy and, for robots, machines) are income for their owners.
- The dashboard shows machines **by role**: one pop per worker pop they stand in for (*Agentic knowledge workers*, *Agentic researchers*, *Robotic manual workers*, *Robotic service workers*). A role is only this week's placement: agents and robots stay one stock each and switch work freely (indicators `machines.*`).
- **Idle machines.** Agents without work are a reserve their owners keep and pay for in full, ready to work again; while there are idle agents the fleet shrinks by at most 1% a week (`agents.idle_trim_max`). They stay in the role pop they last worked in, which shows the share at work. A robot out of service is a switched-off body: it costs nothing to run and doesn't wear out (`stockpiling.idle_robot_wear`). Every robot body, in service or idle, is owners' stock of robot bodies and takes commercial storage (the Goods tab); robots without room wear out faster ([feature stockpiling](../features/stockpiling.md), [feature worker-pops](../features/worker-pops.md)).
