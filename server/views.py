"""Read-only views of a World, shared by the REST API and (later) the MCP server.

Every view returns plain JSON-able data with rounded numbers and a short
`summary` string, so it reads well for humans and agents alike.
"""
from __future__ import annotations

import numpy as np

from sim import fiscal
from sim.config import CAP
from sim.world import World

OVERVIEW_METRICS = [
    ("automated_share", "Agents + robots per human worker"),
    ("agents", "Agents (millions)"),
    ("robots", "Robots (millions)"),
    ("unemployment_rate", "Unemployment rate"),
    ("labor_fill.knowledge_work", "Share of planned knowledge work done"),
    ("labor_fill.manual_work", "Share of planned manual work done"),
    ("gdp", "GDP (bn credits/week)"),
    ("real_gdp", "Real GDP at 2026 prices (bn credits/week)"),
    ("real_consumption", "Real household consumption at 2026 prices (bn credits/week)"),
    ("gdp_per_capita", "GDP per person (credits/week)"),
    ("wage.knowledge_work", "Knowledge-work wage (credits/week)"),
    ("wage.manual_work", "Manual-work wage (credits/week)"),
    ("wage_share", "Wage share of income"),
    ("owner_income_share", "Owners' share of income"),
    ("gini", "Inequality (Gini)"),
    ("wellbeing", "Average wellbeing (0-1)"),
    ("going_without", "Share of people who can't afford all their basic needs"),
    ("going_without_severe", "Share of people with less than half of their basic needs"),
    ("population", "Population (millions)"),
    ("life_expectancy", "Life expectancy (years)"),
    ("births", "Births (millions a year)"),
    ("deaths", "Deaths (millions a year)"),
    ("deaths_from_hardship", "Deaths from hardship (millions a year)"),
    ("hardship_deaths_total", "Deaths from hardship since 2026 (millions)"),
    ("hardship_deaths_share", "Deaths from hardship since 2026, share of the 2026 population"),
    ("population_vs_peak", "Population as a share of its peak"),
    ("dependency_ratio", "Children and retired per working-age person"),
    ("discontent", "Discontent (0-1)"),
    ("gov_balance", "Government balance (bn/week)"),
    ("public_provision_per_person", "Public services per person (credits/week)"),
    ("public_share_of_needs", "Share of needs met by public services"),
    ("debt_to_gdp", "Government debt / annual GDP"),
    ("cpi", "Consumer prices (2026 = 1)"),
    ("inflation", "Inflation (price change over the last year)"),
]


def r(x, n=4):
    """Round to n significant digits."""
    x = float(x)
    if x == 0 or not np.isfinite(x):
        return x if np.isfinite(x) else None
    return float(f"{x:.{n}g}")


def _at(x, ix, wts=None) -> float:
    """A per-region value (feature research: technology is regional) for one region or several.
    Several regions: weighted by wts (e.g. machine counts), or the plain average."""
    x = np.asarray(x, float)
    if x.ndim == 0:
        return float(x)
    ix = np.atleast_1d(ix)
    wt = np.ones(len(ix)) if wts is None else np.asarray(wts, float)[ix]
    if wt.sum() <= 0:
        wt = np.ones(len(ix))
    return float((x[ix] * wt).sum() / wt.sum())


def _idx(w: World, region: str | None) -> int:
    return w.cfg.R if region is None else w.cfg.ri[region]


def clock_info(w: World) -> dict:
    return {"tick": w.tick, "date": w.date.isoformat(), "end_date": w.cfg.end_date.isoformat(),
            "finished": w.finished, "scenario": w.cfg.scenario}


def budget(w: World, region: str | None = None) -> dict:
    i = _idx(w, region)
    names = (*fiscal.METRICS, "gov_revenue", "gov_spending", "gov_balance", "gov_debt", "debt_to_gdp")
    values = {name: float(w.history[name][-1][i]) if w.history.get(name) else None for name in names}
    if not w.history.get("gov_treasury_cash"):
        # Before the first recorded week there are opening stocks but no weekly flows yet.
        annual_gdp = w.annual_gdp()
        headroom = fiscal.credit_available(w, annual_gdp, w.M_cap) if w.fiscal_active else np.zeros(w.cfg.R)
        stocks = dict(treasury_cash=np.maximum(w.M_gov, 0), legacy_debt=w.legacy_debt, debt=fiscal.debt(w),
                      reserve_loans=w.reserve_loans, interest_arrears=w.interest_arrears,
                      annual_gdp=annual_gdp, borrowing_headroom=headroom)
        values.update({f"gov_{name}": float(a.sum() if region is None else a[i]) for name, a in stocks.items()})
        gdp = values["gov_annual_gdp"]
        values["debt_to_gdp"] = values["gov_debt"] / gdp if gdp > 0 else None
    return {**clock_info(w), "region": region, "provisional": w.provisional,
            "itemized_flows_available": bool(w.history.get("gov_worker_tax")),
            "financing_active": w.fiscal_active, "metrics": values}


def overview(w: World, region: str | None = None) -> dict:
    if not w.history["gdp"]:
        return {**clock_info(w), "summary": "The game has not started yet (no week simulated).", "metrics": {}}
    i = _idx(w, region)
    h = w.history
    n = len(h["gdp"])
    year_ago = max(0, n - 1 - 52)
    metrics = {}
    for key, label in OVERVIEW_METRICS:
        cur = h[key][-1][i]
        prev = h[key][year_ago][i]
        metrics[key] = {"label": label, "value": r(cur), "change_1y": r(cur - prev), "start": r(h[key][0][i])}
    world = region is None
    # technology: the region's own level, or the frontier (the highest region) for the world
    tech = {k: r(v.max() if world else v[i]) for k, v in w.T.items()}
    frontier = {k: r(v.max()) for k, v in w.T.items()}
    behind = {k: r(v.max() - v.min()) for k, v in w.T.items()}
    split = w.rd_split.mean(0) if world else w.rd_split[i]
    research = {"split": {k: r(split[j]) for j, k in enumerate(w.T)},
                "share_of_investment": r(h["research_share"][-1][i]) if "research_share" in h else None,
                # feature researchers: research done against 2026, and the share of research work agents do
                "units": r(h["research_units"][-1][i]) if h.get("research_units") else None,
                "by_agents": r(h[f"machine_share.{w.cfg.works[w.cfg.rd_work]}"][-1][i])
                if h.get(f"machine_share.{w.cfg.works[w.cfg.rd_work]}") else None}
    where = "the world" if region is None else w.cfg.region_names[i]
    m = metrics
    summary = (f"{w.date.isoformat()} in {where}: {m['agents']['value']:.4g}M agents and "
               f"{m['robots']['value']:.4g}M robots ({m['automated_share']['value']:.2f} per human worker); "
               f"unemployment {m['unemployment_rate']['value']:.1%}; GDP {m['gdp']['value']:.4g} bn/week; "
               f"wellbeing {m['wellbeing']['value']:.2f}; owners take {m['owner_income_share']['value']:.0%} of income.")
    dead = m.get("hardship_deaths_total", {}).get("value")
    if dead and dead >= 0.1:            # feature population: deaths from hardship stay in the summary
        summary += (f" {dead:.4g}M people have died from hardship since 2026 "
                    f"({m['hardship_deaths_share']['value']:.1%} of the 2026 population).")
    return {**clock_info(w), "region": region, "summary": summary, "metrics": metrics, "tech": tech,
            "capability": {"agents": r(w.phi_a.max() if world else w.phi_a[i]),
                           "robots": r(w.phi_r.max() if world else w.phi_r[i]),
                           "by_work": {work: r(w.phi_w[:, j].max() if world else w.phi_w[i, j])
                                       for j, work in enumerate(w.cfg.works)}},
            "tech_frontier": frontier, "tech_gap": behind, "research": research}


def region_detail(w: World, region: str) -> dict:
    """Everything about one region: pops, automation, labor, industries, prices, levers."""
    c = w.cfg
    i = c.ri[region]
    last = getattr(w, "last", None)
    part = w.part[i]
    pop_total = w.N[i].sum()
    pops = []
    for k, name in enumerate(c.pop_types):
        row = {"pop": name, "people_m": r(w.N[i, k]), "share": r(w.N[i, k] / pop_total),
               "workers_m": r(w.N[i, k] * part[k]) if k != CAP else None,
               "employment_rate": r(w.emp[i, k] / max(w.N[i, k], 1e-12)) if k != CAP else None,
               "unemployed_workers_m": r((w.N[i, k] - w.emp[i, k]) * part[k]) if k != CAP else None,
               "wellbeing": r(w.wellbeing[i, k]),
               "savings_per_person": r(w.M_cap[i] / w.N[i, k] * 1e3 if k == CAP else w.M_pop[i, k] / max(w.N[i, k], 1e-9) * 1e3)}
        if w.history["gdp"]:
            row["income_per_person_week"] = r(w.history[f"income_per_person.{name}"][-1][i])
        pops.append(row)

    automated = {"agents_owned_m": r(w.agents[i]), "robots_m": r(w.robots[i]),
                 "agent_worker_equivalent": r(w.qa[i]), "robot_worker_equivalent": r(w.qr[i]),
                 "agent_capability": r(w.phi_a[i]), "robot_capability": r(w.phi_r[i])}
    labor = {}
    if last:
        lab = last["lab"]
        automated["agents_working_here_m"] = r(lab["agents_dep"][i])
        automated["robots_working_here_m"] = r(lab["robots_dep"][i])
        for j, work in enumerate(c.works):     # one entry per kind of work (feature worker-pops)
            q = c.prod_w[i, j] * 1e-3
            k = c.WI[j]
            labor[work] = {"pop": c.worker_pops[j], "kind": "mental" if c.mental[j] else "physical",
                           "machines": "agents" if c.mental[j] else "robots",
                           "demand_jobs_m": r(lab["D"][i, j] / q), "machines_jobs_m": r(lab["M"][i, j] / q),
                           "humans_employed_m": r(lab["emp"][i, j] / q), "humans_available_m": r(w.N[i, k] * part[k]),
                           "capability": r(w.phi_w[i, j]),
                           "wage_per_week": r(w.preg[i, c.WG[j]] * c.prod_w[i, j]),
                           "wage_index": r(w.preg[i, c.WG[j]] / w.wage0[i, j])}

    A = w._coefs()[i]
    prod = getattr(w, "prod_last", np.ones((c.R, c.L)))[i]
    be = float(w._building_efficiency(frozen=False)[i])
    industries = []
    ps = w._seller_prices()[i]
    for b, bname in enumerate(c.buildings):
        ls = [l for l in range(c.L) if c.line_building[l] == b]
        cap_base = float(w.cap[i, b])
        cap = cap_base * be
        ind = {
            "building": bname,
            "buildings": int(w.buildings[i, b]),
            "under_construction": r(w.build_progress[i, b]),
            "derelicts": int(w.derelicts[i, b]),
            "repair_progress": r(w.repair_progress[i, b]),
            "unit_capacity": r(c.unit_capacity[b]),
            "building_efficiency": r(be),
            "maintenance_fill": r(w.maint_fill[i, b]),
            "capacity": r(cap) if c.has_lines[b] else None,     # warehouses make nothing
            # feature stockpiling: storage each building provides, and in all (houses: households' pantries)
            "storage_per_building": r(c.storage_per_building[b]),
            "storage": r(w.buildings[i, b] * c.storage_per_building[b]),
            "storage_kind": "household" if c.is_house[b] else "commercial",
            "outputs": [],
        }
        out_total = 0.0
        eff_cap = 0.0
        out_value = 0.0
        jobs = np.zeros(c.NW)
        for l in ls:
            p_l = float(prod[l])
            q = float(last["Q"][i, l]) if last else float(cap * w.util[i, l] * w.mix[i, l] * p_l)
            out_total += q
            eff_cap += cap * w.mix[i, l] * p_l
            out_value += q * ps[c.line_output[l]]
            jobs += q * A[l, c.WG] / (c.prod_w[i] * 1e-3)
            o = {"good": c.goods[c.line_output[l]], "output": r(q), "output_value": r(q * ps[c.line_output[l]]),
                 "mix": r(w.mix[i, l]), "throughput": r(p_l)}
            if last is not None and w.mrel0 is not None:
                o["margin"] = r(last["mrel"][i, l])
                o["normal_margin"] = r(w.mrel0[i, l] / (be * p_l))
            ind["outputs"].append(o)
        ind["output"] = r(out_total)
        ind["output_value"] = r(out_value)
        ind["throughput"] = r(eff_cap / cap) if cap > 0 else 1.0
        ind["utilization"] = r(out_total / eff_cap) if eff_cap > 0 else 0.0
        ind["jobs_m"] = {work: r(jobs[j]) for j, work in enumerate(c.works)}
        if w.history.get(f"capacity.{bname}") and len(w.history[f"capacity.{bname}"]) > 52:
            prev_cap = w.history[f"capacity.{bname}"][-53][i]
            if prev_cap > 0:
                ind["capacity_change_1y"] = r(cap / prev_cap - 1)
        industries.append(ind)

    pb = w._buyer_prices()[i]
    prices = {g: r(pb[gi]) for gi, g in enumerate(c.goods) if not c.is_labor[gi]}
    gov = {"balance_cash": r(w.M_gov[i]), "treasury_cash": r(max(w.M_gov[i], 0)),
           "debt": r(fiscal.debt(w)[i]), "revenue_week": r(w.gov_rev_s[i]),
           "transfers_week": r(w.transfers_s[i]),
           "public_services_per_person_week": r(w.latest("public_provision_per_person", region)) if w.history["public_provision_per_person"] else None,
           "public_share_of_needs": r(w.latest("public_share_of_needs", region)) if w.history["public_share_of_needs"] else None}
    overrides = w.levers.overrides.get(region, {})
    out = {
        **clock_info(w), "region": region, "name": c.region_names[i], "population_m": r(pop_total),
        "pops": pops, "automated": automated, "labor": labor, "industries": industries,
        "prices": prices, "government": gov, "trade": region_trade(w, i),
        "storage": storage(w, [i]), "goods_stock": goods_stock(w, [i]),
        "levers": {k: r(v[i]) for k, v in w.levers.resolved().items()},
        "lever_overrides": overrides,
    }
    if w.history["gdp"]:
        ov = overview(w, region)
        out["overview"] = ov["metrics"]
        out["technology"] = {"level": ov["tech"], "frontier": ov["tech_frontier"], "capability": ov["capability"],
                             "research": ov["research"]}
    hh = lambda name: pop_label(name).lower().removesuffix("s").replace(" ", "-")     # knowledge-worker
    groups = [f"{w.N[i, k]:.0f}M in {hh(name)} households "
              f"({w.emp[i, k] / max(w.N[i, k], 1e-12):.0%} with a job)" for k, name in zip(c.WI, c.worker_pops)]
    out["summary"] = (f"{c.region_names[i]}: " + ", ".join(groups) +
                      f"; owners hold {w.agents[i]:.4g}M agents and {w.robots[i]:.4g}M robots.")
    return out


def region_trade(w: World, i: int) -> dict | None:
    """One region's net trade in the goods traded on the world market (feature industry-and-trade-view)."""
    last = getattr(w, "last", None)
    if not last or "trade_q" not in last:
        return None
    c = w.cfg
    gl = np.where(c.is_global)[0]
    tq, tp, sur = last["trade_q"][i], last["trade_p"], last["trade_sur"][i]
    made = last["S"][i, gl]
    used = (last["Din"] * last["Fin"] + (last["D"] - last["Din"]) * last["F"])[i, gl]
    goods = []
    for k, gi in enumerate(gl):
        q = float(tq[k])
        if abs(q) < 1e-9:
            continue
        rec = {"good": c.goods[gi], "kind": c.good_kind[gi], "direction": "export" if q > 0 else "import",
               "quantity": r(abs(q)), "value": r(abs(q) * tp[k])}
        if q > 0:
            rec["share_of_production"] = r(q / made[k]) if made[k] > 0 else None
        else:
            rec["share_of_use"] = r(-q / used[k]) if used[k] > 0 else None
            rec["value_with_surcharge"] = r(-q * tp[k] * (1 + sur[k]))
        goods.append(rec)
    goods.sort(key=lambda g: -g["value"])
    ex = sum(g["value"] for g in goods if g["direction"] == "export")
    im = sum(g["value"] for g in goods if g["direction"] == "import")
    return {"exports": r(ex), "imports": r(im), "balance": r(ex - im), "goods": goods}


def _output_by_good(w: World, i: int) -> list[dict]:
    """What a region makes this week, by industry and good, at this week's prices."""
    c = w.cfg
    Q = w.last["Q"][i]
    ps = w._seller_prices()[i]
    out = []
    for b, bname in enumerate(c.buildings):
        goods = [{"good": c.goods[c.line_output[l]], "output_value": r(Q[l] * ps[c.line_output[l]])}
                 for l in range(c.L) if c.line_building[l] == b and Q[l] > 0]
        if goods:
            out.append({"building": bname, "goods": goods})
    return out


def trade(w: World) -> dict:
    """Every region's net trade, for the world view (feature industry-and-trade-view)."""
    c = w.cfg
    regions = []
    for i, reg in enumerate(c.regions):
        t = region_trade(w, i)
        if t is not None:
            regions.append({"region": reg, "name": c.region_names[i], **t, "output": _output_by_good(w, i)})
    if not regions:
        return {**clock_info(w), "summary": "No week simulated yet.", "regions": []}
    tot = sum(x["exports"] for x in regions)
    big = sorted(regions, key=lambda x: -x["balance"])
    summary = (f"World trade: {tot:.4g} bn credits a week of net exports. Largest surplus: {big[0]['name']} "
               f"({big[0]['balance']:+.3g}); largest deficit: {big[-1]['name']} ({big[-1]['balance']:+.3g}).")
    return {**clock_info(w), "summary": summary, "regions": regions}


MAP_METRICS = ["unemployment_rate", "automated_share", "gdp_per_capita", "wellbeing", "wage_share",
               "owner_income_share", "discontent", "gini", "debt_to_gdp", "agents", "robots", "gdp",
               "hardship_deaths_share", "life_expectancy", "hardship_deaths_total", "population_vs_peak"]


GOOD_GROUPS = {"consumer": "Consumer goods", "input": "Inputs", "capital": "Capital goods"}


def storage(w: World, ix) -> dict:
    """Commercial and household storage of one region or several (feature stockpiling): capacity, use,
    fill, and where commercial storage is (warehouses or on-site at other buildings)."""
    st = w._storage()
    ix = np.atleast_1d(ix)
    cap_c, cap_h = float(st["comm"][ix].sum()), float(st["hh"][ix].sum())
    used_c, used_h = float(w._comm_used()[ix].sum()), float(w.stock_hh[ix].sum())
    wb = w.cfg.warehouse_b
    return {"enabled": w.cfg.stock_on, "unit": "bn units (1 unit of any storable good = 1 unit of storage)",
            "commercial": {"capacity": r(cap_c), "used": r(used_c), "fill": r(used_c / cap_c) if cap_c > 0 else None,
                           "warehouses": r(st["warehouse"][ix].sum()), "on_site": r(st["onsite"][ix].sum()),
                           "warehouse_buildings": int(w.buildings[ix, wb].sum()) if wb is not None else 0},
            "household": {"capacity": r(cap_h), "used": r(used_h), "fill": r(used_h / cap_h) if cap_h > 0 else None}}


def goods_stock(w: World, ix) -> list:
    """Stocks of every storable good in one region or several (feature stockpiling): owners' stock,
    households' pantries (per pop), weeks of cover and this week's flows. robot_bodies: the idle
    bodies owners hold, and the robots at work, in millions."""
    c = w.cfg
    ix = np.atleast_1d(ix)
    last = getattr(w, "last", None) or {}
    fl = last.get("stock_flows") or {}
    h = w.history
    S = lambda a: float(np.asarray(a)[ix].sum())
    out = []
    for g in np.where(c.storable)[0]:
        name = c.goods[g]
        comm = S(w.stock_comm[:, g])
        hh = S(w.stock_hh[:, :, g].sum(1))
        rec = {"good": name, "kind": c.good_kind[g], "group": GOOD_GROUPS.get(c.good_kind[g], c.good_kind[g]),
               "commercial": r(comm), "household": r(hh) if c.pantry[g] else None,
               "target_weeks_commercial": r(c.target_weeks_comm[g]) if c.stock_trade[g] else None,
               "target_weeks_household": r(c.target_weeks_hh[g]) if c.pantry[g] else None,
               "spoilage_per_week": r(c.spoilage[g])}
        key = f"stock_weeks.{name}"
        if h.get(key):
            use = w.use_s[ix, g].sum() if w.use_s is not None and c.stock_trade[g] else None
            held = comm + hh
            col = ix[0] if len(ix) == 1 else c.R if len(ix) == c.R else None
            rec["weeks_of_cover"] = r(held / use) if use else (r(h[key][-1][col]) if col is not None else None)
        if c.pantry[g]:
            rec["household_by_pop"] = {p: r(S(w.stock_hh[:, k, g])) for k, p in enumerate(c.pop_types)}
        if fl:
            f = {k: S(fl[k][:, g]) for k in ("stored", "restocked", "sold", "spoiled", "lost")}
            if c.pantry[g] and "hh_drawn" in fl:
                f.update(household_restocked=S(fl["hh_restocked"][:, :, g].sum(1)), household_drawn=S(fl["hh_drawn"][:, :, g].sum(1)),
                         household_spoiled=S(fl["hh_spoiled"][:, :, g].sum(1)))
            f["net"] = (f["stored"] + f["restocked"] - f["sold"] - f["spoiled"]
                        + f.get("household_restocked", 0) - f.get("household_drawn", 0) - f.get("household_spoiled", 0))
            rec["flows_week"] = {k: r(v) for k, v in f.items()}
        if g == c.rb_good:
            lab = last.get("lab")
            working = S(lab["robots_dep"]) if lab else None
            idle = S(w.robots) - working if working is not None else None
            rec["robots"] = {"unit": "millions of robots", "total_m": r(S(w.robots)),
                             "active_m": r(working) if working is not None else None,
                             "idle_m": r(max(idle, 0.0)) if idle is not None else None,
                             "unhoused_m": r(S(w.rob_unhoused)),
                             "active_wear_per_week": r(c.tech["robots"]["retire_rate"]),
                             "idle_wear_per_week": r(float(c.stock.get("idle_robot_wear", 0.0))) if c.stock_on else r(c.tech["robots"]["retire_rate"]),
                             "unhoused_wear_per_week": r(c.tech["robots"]["unhoused_wear"]),
                             "note": "Every robot body lives in commercial storage, in service or idle. Robots in service are the "
                                     "robotic worker pops and pay running costs; idle bodies are switched off and cost nothing to "
                                     "run. Robots without room wear out faster (feature stockpiling)."}
        out.append(rec)
    return out


def goods(w: World) -> dict:
    """The world's stocks of storable goods (Goods tab, world): totals and weeks of cover per good, and
    each region's reserves and storage fill (feature stockpiling)."""
    c = w.cfg
    allr = np.arange(c.R)
    world = goods_stock(w, allr)
    regions = []
    for i, reg in enumerate(c.regions):
        rec = {"region": reg, "name": c.region_names[i], "storage": storage(w, [i]), "goods": {}}
        for x in goods_stock(w, [i]):
            rec["goods"][x["good"]] = {"commercial": x["commercial"], "household": x["household"],
                                       "weeks_of_cover": x.get("weeks_of_cover")}
        regions.append(rec)
    st = storage(w, allr)
    cover = [x for x in world if x.get("weeks_of_cover") is not None]
    low = min(cover, key=lambda x: x["weeks_of_cover"]) if cover else None
    summary = (f"World stocks: commercial storage {st['commercial']['fill'] or 0:.0%} full, household pantries "
               f"{st['household']['fill'] or 0:.0%} full." + (f" Least cover: {low['good']} ({low['weeks_of_cover']:.3g} weeks)." if low else ""))
    if not c.stock_on:
        summary = "Stockpiling is switched off (stockpiling.enabled): only idle robot bodies are held."
    return {**clock_info(w), "summary": summary, "storage": st, "goods": world, "regions": regions}


def investment(w: World, region: str | None = None) -> dict:
    """Owners' investment plan this week (feature owner-investment). For a region: each option (building
    types and robots) in funding order (best smoothed return first) with its return, hurdle, target,
    stock, gap, wanted and funded spending, and the money for new capital. For the world: the share
    of each region's wanted spending that was funded, per option."""
    c = w.cfg
    plan = getattr(w, "inv_plan", None)
    ids = [*c.buildings, "robots"]
    base = {**clock_info(w), "region": region, "options": ids}
    if plan is None:
        return {**base, "available": False,
                "summary": "No investment plan yet: owners plan from 2026, and after loading a save the plan appears after one simulated week."}

    def option(i, o):
        roi, hurdle = plan["roi"][i, o], plan["hurdle"][i, o]
        return {"id": ids[o], "roi": r(roi) if np.isfinite(roi) else None, "hurdle": r(hurdle) if np.isfinite(hurdle) else None,
                "target": r(plan["target"][i, o]), "stock": r(plan["stock"][i, o]), "gap": r(plan["gap"][i, o]),
                "want": r(plan["want"][i, o]), "funded": r(plan["funded"][i, o]),
                # warehouses are built first, after maintenance, outside the ranking (feature stockpiling)
                "first": bool(c.stock_on and o == c.warehouse_b)}

    if region is None:
        want, funded = plan["want"], plan["funded"]
        share = np.where(want > 1e-12, funded / np.maximum(want, 1e-12), np.nan)
        rows = [{"region": c.regions[i], "name": c.region_names[i],
                 "funded_share": [r(x) if np.isfinite(x) else None for x in share[i]],
                 "budget": r(plan["budget"][i]), "unspent": r(plan["unspent"][i])} for i in range(c.R)]
        tot_b, tot_u = float(plan["budget"].sum()), float(plan["unspent"].sum())
        return {**base, "available": True, "regions": rows,
                "summary": f"Owners worldwide had {r(tot_b)} bn credits a week for new capital and left {r(tot_u)} unspent."}
    i = c.ri[region]
    roi = np.where(np.isfinite(plan["roi"][i]), plan["roi"][i], -np.inf)
    if c.stock_on and c.warehouse_b is not None:
        roi[c.warehouse_b] = np.inf
    order = np.argsort(-roi, kind="stable")
    opts = [option(i, int(o)) for o in order]
    b, u = float(plan["budget"][i]), float(plan["unspent"][i])
    wanted = float(plan["want"][i].sum())
    return {**base, "available": True, "name": c.region_names[i], "funding_order": opts,
            "after_rd": r(plan["rest"][i]), "maintenance": r(plan["maintenance"][i]), "budget": r(b),
            "wanted": r(wanted), "unspent": r(u),
            "summary": (f"Owners had {r(b)} bn credits for new capital after research and maintenance and wanted {r(wanted)}; "
                        + ("money ran out before every gap was funded." if wanted > b * 1.0001 else f"{r(u)} was left unspent and kept as cash."))}


def regions_summary(w: World) -> dict:
    """Key numbers for every region at once (for the map)."""
    c = w.cfg
    rows = []
    be = w._building_efficiency(frozen=False)
    for i, reg in enumerate(c.regions):
        row = {"region": reg, "name": c.region_names[i], "population_m": r(w.N[i].sum()),
               "people": {name: r(w.N[i, k]) for k, name in enumerate(c.pop_types)},
               "employed_m": r(float(w.emp[i, c.WI].sum())),
               "unemployed_m": r(float((w.N[i, c.WI] - w.emp[i, c.WI]).sum())),
               "agents_m": r(w.agents[i]), "robots_m": r(w.robots[i]),
               "capacity": {b: r(w.cap[i, j] * be[i]) for j, b in enumerate(c.buildings) if c.has_lines[j]},
               "buildings": {b: int(w.buildings[i, j]) for j, b in enumerate(c.buildings)},
               "under_construction": {b: r(w.build_progress[i, j]) for j, b in enumerate(c.buildings)},
               "derelicts": {b: int(w.derelicts[i, j]) for j, b in enumerate(c.buildings)},
               "storage": {b: r(w.buildings[i, j] * c.storage_per_building[j]) for j, b in enumerate(c.buildings)}}
        if w.history["gdp"]:
            row["metrics"] = {m: r(w.history[m][-1][i]) for m in MAP_METRICS}
        rows.append(row)
    world = {m: r(w.history[m][-1][-1]) for m in MAP_METRICS} if w.history["gdp"] else {}
    workers = [{"pop": name, "label": pop_label(name), "work": c.works[j], "kind": "mental" if c.mental[j] else "physical"}
               for j, name in enumerate(c.worker_pops)]
    return {**clock_info(w), "regions": rows, "world": world, "map_metrics": MAP_METRICS, "worker_pops": workers,
            "scenarios": [{"id": k, "label": v.get("label", k), "description": v.get("description", "")}
                          for k, v in w.cfg.scenarios.items()],
            "storage_per_building": {b: r(c.storage_per_building[j]) for j, b in enumerate(c.buildings)}}


def history_multi(w: World, metrics: list[str], region: str | None = None, points: int = 200) -> dict:
    out = {}
    dates = []
    for m in metrics:
        h = history(w, m, region, 0, None, points)
        out[m] = h["values"]
        dates = h["dates"]
    return {"region": region, "dates": dates, "series": out}


def markets(w: World) -> dict:
    c = w.cfg
    goods = []
    last = getattr(w, "last", None)
    for gi, g in enumerate(c.goods):
        if c.is_labor[gi]:
            continue
        row = {"good": g, "kind": c.good_kind[gi], "scope": "global" if c.is_global[gi] else "regional"}
        if c.is_global[gi]:
            row["price"] = r(w.pg[gi])
        else:
            row["price_by_region"] = {reg: r(w.preg[j, gi]) for j, reg in enumerate(c.regions)}
        if last:
            row["supply"] = r(last["S"][:, gi].sum())
            row["demand"] = r(last["D"][:, gi].sum())
        row["storable"] = bool(c.storable[gi])
        if c.storable[gi] and w.history.get(f"stock_weeks.{g}"):     # feature stockpiling
            row["stock"] = r(w.stock_comm[:, gi].sum() + w.stock_hh[:, :, gi].sum())
            row["stock_weeks"] = r(w.history[f"stock_weeks.{g}"][-1][-1])
        goods.append(row)
    labor = {reg: {f"wage_index.{work}": r(w.preg[j, c.WG[k]] / w.wage0[j, k]) for k, work in enumerate(c.works)}
             for j, reg in enumerate(c.regions)}
    short = [x["good"] for x in goods if "demand" in x and x["supply"] and x["demand"] > 1.02 * x["supply"]]
    glut = [x["good"] for x in goods if "demand" in x and x["supply"] and x["demand"] < 0.95 * x["supply"]]
    summary = "Markets: " + (f"short of {', '.join(short)}; " if short else "no shortages; ") + \
              (f"oversupply of {', '.join(glut)}." if glut else "no large oversupply.")
    return {**clock_info(w), "summary": summary, "goods": goods, "labor": labor}


def history(w: World, metric: str, region: str | None = None, start: int = 0, end: int | None = None,
            points: int = 200) -> dict:
    if metric not in w.history:
        raise KeyError(metric)
    i = _idx(w, region)
    arr = np.array([row[i] for row in w.history[metric]])
    end = len(arr) if end is None else min(end, len(arr))
    start = max(0, start)
    seg = arr[start:end]
    ticks = np.arange(start, end)
    if len(seg) > points:  # downsample: average over equal chunks, label each by its last week
        chunks = np.array_split(np.arange(len(seg)), points)
        seg = np.array([seg[ch].mean() for ch in chunks])
        ticks = np.array([ticks[ch[-1]] for ch in chunks])
    return {"metric": metric, "region": region, "ticks": ticks.tolist(),
            "dates": [w.cfg.date_of(int(t)).isoformat() for t in ticks], "values": [r(v) for v in seg]}


def metric_list(w: World) -> list[str]:
    return sorted(w.history)


def events(w: World, since: int = 0, limit: int = 100) -> list[dict]:
    ev = [e for e in w.events if e["tick"] >= since]
    return ev[-limit:]


def briefing(w: World, since_tick: int | None = None) -> dict:
    """What changed since a given week: for an agent that wakes up with no memory."""
    if not w.history["gdp"]:
        return {**clock_info(w), "summary": "No week simulated yet."}
    n = len(w.history["gdp"])
    since = 0 if since_tick is None else max(0, min(since_tick, n - 1))
    changes = {}
    for key, label in OVERVIEW_METRICS:
        a, b = w.history[key][since][-1], w.history[key][-1][-1]
        changes[key] = {"label": label, "then": r(a), "now": r(b)}
    ev = events(w, since)
    lines = [f"Week {since} ({w.cfg.date_of(since).isoformat()}) -> week {w.tick - 1} ({w.cfg.date_of(n - 1).isoformat()}):"]
    for key in ["agents", "robots", "unemployment_rate", "gdp", "wellbeing", "owner_income_share"]:
        ch = changes[key]
        lines.append(f"- {ch['label']}: {ch['then']} -> {ch['now']}")
    lines.append(f"- {len(ev)} events" + (": " + "; ".join(e["message"] for e in ev[-5:]) if ev else ""))
    return {**clock_info(w), "since_tick": since, "summary": "\n".join(lines), "changes": changes, "events": ev}


def tick_report(w: World) -> dict:
    """Compact per-tick push for the WebSocket."""
    ov = overview(w)
    return {"type": "tick", **clock_info(w),
            "metrics": {k: v["value"] for k, v in ov.get("metrics", {}).items()},
            "new_events": [e for e in w.events if e["tick"] == w.tick - 1]}


# ---------------------------------------------------------------------- pops
POP_LABELS = {"capitalists": "Owners", "knowledge_workers": "Knowledge workers", "manual_workers": "Manual workers",
              "agents": "Agents", "robots": "Robots"}


def pop_label(name: str) -> str:
    return POP_LABELS.get(name) or name.replace("_", " ").capitalize()


def _pp(total_bn, people_m):
    """bn credits / millions of people -> credits per person."""
    return r(total_bn / people_m * 1e3) if people_m > 1e-12 else None


def pops(w: World, region: str | None = None) -> dict:
    """All pops of a region (or the world) in one record format: humans, agents and robots alike.
    Machines come as one pop per role (the agents or robots doing each kind of work) plus the idle ones.

    Money: per person (or per machine) in credits per week. Quantities: units per person per week
    (one unit = 1 credit at 2026 prices). Fields that do not apply to a pop type are null.
    """
    c = w.cfg
    ix = np.arange(c.R) if region is None else np.array([c.ri[region]])
    last = getattr(w, "last", None) or {}
    has = "qc" in last
    S = lambda a: float(np.asarray(a)[ix].sum())
    N = w.N[ix].sum(0)
    agents, robots = S(w.agents), S(w.robots)
    # idle robot bodies are capital, not a pop (feature worker-pops): only robots at work count
    hist = w.history
    by_role = all(hist.get(k) for k in [f"machines.{n}" for n in c.machine_pops] + ["robots_idle"])
    idle_bodies = float(np.asarray(hist["robots_idle"][-1], float)[ix].sum()) if by_role else 0.0
    total = float(N.sum()) + agents + robots - idle_bodies
    nonlab = [g for g in range(c.G) if not c.is_labor[g]]
    tier_of = {g: ("basic" if c.need_basic[g] else "everyday" if c.need_everyday[g] else "luxury") for g in nonlab}
    out = []

    for k, name in enumerate(c.pop_types):
        n = float(N[k])
        rec = {"pop": name, "label": pop_label(name), "kind": "human", "people_m": r(n), "share": r(n / total),
               "wellbeing": r(float((w.wellbeing[ix, k] * w.N[ix, k]).sum() / max(n, 1e-12))),
               "savings_per_person": _pp(S(w.M_cap) if k == CAP else S(w.M_pop[:, k]), n)}
        ag = w.age[ix, k].sum(0)        # feature population
        rec["age_groups"] = {"children_m": r(float(ag[0])), "working_age_m": r(float(ag[1])), "retired_m": r(float(ag[2]))}
        if k != CAP:
            rec["headcount_metric"] = f"workers.{name}"
            rec["of_working_age_m"] = r(float((w.N[ix, k] * w.part[ix, k]).sum()))
            rec["employment_rate"] = r(S(w.emp[:, k]) / max(n, 1e-12))
            rec["with_job_m"] = r(S(w.emp[:, k] * w.part[:, k]))
            rec["without_job_m"] = r(S((w.N[:, k] - w.emp[:, k]) * w.part[:, k]))
        if has:
            L = last
            if k == CAP:
                inc = [("Production profits", L["line_rev"] - L["line_inputs"] - L["line_labor"]),
                       ("Agents' earnings", L["agent_rev"]), ("Robots' earnings", L["robot_rev"]),
                       ("Trade (logistics)", L["logistics"]), ("Machine running costs", -L["upkeep"]),
                       ("Automation tax", -L["tax_auto"]), ("Income tax", -L["tax_cap"])]
            else:
                j = k - 1                   # worker pop k sells work j (feature worker-pops)
                inc = [("Wages", L["gross"][:, j]), ("Unemployment benefit", L["ben_p"][:, k]), ("Basic income", L["ubi"][:, j]),
                       ("Philanthropy (owners' gifts)", L["gift"][:, j] if "gift" in L else 0.0),
                       ("Income tax", -L["tax_w"][:, j])]
            in_kind = (L["qprov"][ix, k] * L["pb"][ix]).sum(1) if "qprov" in L else np.zeros(len(ix))
            rec["income"] = [{"source": s, "per_person_week": _pp(S(v), n)} for s, v in inc if abs(S(v)) > 1e-12]
            if in_kind.sum() > 1e-12:     # public services received, not money (feature government)
                rec["income"].append({"source": "Public services (in kind)", "per_person_week": _pp(float(in_kind.sum()), n), "in_kind": True})
            rec["income_per_person_week"] = _pp(S(L["net"][:, k]), n)
            got = L["qc"][ix, k] * L["F"][ix]                       # (r, G) units actually received
            spend = got * L["pb"][ix]
            need = (c.need_basic + c.need_everyday)[None, :] * c.living_standard[ix, None] * c.class_mult[k] * w.N[ix, k][:, None] * 1e-3
            wanted = L["qc"][ix, k]
            prov = L["qprov"][ix, k] if "qprov" in L else np.zeros_like(wanted)
            goods = []
            for g in nonlab:
                if wanted[:, g].sum() <= 0 and need[:, g].sum() <= 0:
                    continue
                goods.append({"good": c.goods[g], "tier": tier_of[g],
                              "bought_per_person": _pp(got[:, g].sum(), n),
                              "provided_per_person": _pp(prov[:, g].sum(), n),
                              "need_per_person": _pp(need[:, g].sum(), n),
                              "spend_per_person": _pp(spend[:, g].sum(), n),
                              "price": r(float((L["pb"][ix, g] * got[:, g]).sum() / max(got[:, g].sum(), 1e-12))),
                              "shortage": r(1 - float(got[:, g].sum() / wanted[:, g].sum())) if wanted[:, g].sum() > 1e-12 else 0.0})
            rec["goods"] = sorted(goods, key=lambda x: -(x["spend_per_person"] or 0))
            rec["spending_per_person_week"] = _pp(spend.sum(), n)
            if k == CAP:
                rec["investment_per_person_week"] = _pp(S(last["invest"]), n)
            wts = w.N[ix, k] / max(n, 1e-12)
            t = L["tiers"][ix, k]
            rec["needs"] = {"basic": r(float((t[:, 0] * L["fill_basic"][ix] * wts).sum())),
                            "everyday": r(float((t[:, 1] * L["fill_every"][ix] * wts).sum())),
                            "luxury": r(float((t[:, 2] * wts).sum()))}
            if "hh_groups" in L:            # households with and without a job (feature going-without)
                ppl = L["hh_groups"]["people"][ix, k]                 # (r, [employed, jobless])
                wo, sv = L["hh_without"][ix, k], L["hh_severe"][ix, k]
                rec["going_without"] = r(float((ppl * wo).sum() / max(ppl.sum(), 1e-12)))
                rec["going_without_severe"] = r(float((ppl * sv).sum() / max(ppl.sum(), 1e-12)))
                if k != CAP:
                    rec["households"] = {}
                    for gi, gname in enumerate(("employed", "jobless")):
                        pg = float(ppl[:, gi].sum())
                        rec["households"][gname] = {
                            "people_m": r(pg),
                            "income_per_person_week": _pp(S(L["net_hh"][:, k, gi]), pg),
                            "going_without": r(float((ppl[:, gi] * wo[:, gi]).sum() / pg)) if pg > 1e-12 else None,
                            "going_without_severe": r(float((ppl[:, gi] * sv[:, gi]).sum() / pg)) if pg > 1e-12 else None}
        out.append(rec)

    # machines: same record, with running costs in place of needs, one pop per role (counted where
    # their owners live): robots at work on each physical work, and agents on each mental work with
    # their idle ones (a reserve, in the role they last had) and the share at work.
    Mi, Pi = np.where(c.mental)[0], np.where(~c.mental)[0]
    if has:
        lab = last["lab"]
        r_tax = (last["tax_auto"] - lab["agent_tax_work"]) / np.maximum(last["robot_rev"], 1e-12)   # robot tax rate, by region
        earn_w = np.zeros((c.R, c.NW))
        tax_w = np.zeros((c.R, c.NW))
        earn_w[:, Mi], tax_w[:, Mi] = lab["agent_earn_ow"], lab["agent_tax_ow"]
        earn_w[:, Pi] = lab["robot_earn_w"]
        tax_w[:, Pi] = lab["robot_earn_w"] * r_tax[:, None]
        pbx = last["pb"][ix].mean(0)
        Fx = last["Fin"][ix].mean(0) if "Fin" in last else last["F"][ix].mean(0)   # upkeep is served with producers

    def machine(name, label, kind, count, works, earn=None, tax=None, working=None):
        agent = kind == "agent"
        stock = w.agents if agent else w.robots
        rec = {"pop": name, "label": label, "kind": kind, "role": c.works[works[0]] if len(works) == 1 else None,
               "people_m": r(count), "share": r(count / total), "wellbeing": None, "savings_per_person": None,
               "headcount_metric": f"machines.{name}" if by_role else name}
        rec["machine"] = {"worker_equivalent": r(_at(w.qa if agent else w.qr, ix, stock)),
                          "capability": r(_at(w.phi_a if agent else w.phi_r, ix, stock)),
                          "capability_by_work": {c.works[j]: r(_at(w.phi_w[:, j], ix, stock)) for j in works},
                          "note": ("Agents carry their owners' technology and do mental work wherever in the world it pays best; "
                                   "they are counted where their owners live." if agent else
                                   "Robots do physical work in the region where they are built, with its robot technology.")}
        if working is not None:         # agents: the role's members at work, the rest idle (feature worker-pops)
            rec["machine"]["working_m"] = r(working)
            rec["machine"]["working_share"] = r(working / count) if count > 1e-12 else None
        if not has:
            return rec
        ups = [("compute", _at(w.ca, ix, w.agents)), ("energy", w.ea)] if agent else \
              [("compute", _at(w.cr, ix, w.robots)), ("energy", w.er), ("machines", w.mr)]
        cost = sum(q * pbx[c.gi[g]] for g, q in ups)
        earn = earn or 0.0
        tax = tax or 0.0
        rec["income"] = [{"source": "Earnings for its owner", "per_person_week": _pp(earn, count)},
                         {"source": "Automation tax", "per_person_week": _pp(-tax, count)}] if earn > 1e-12 else []
        rec["income_per_person_week"] = _pp(earn - tax, count) if count > 1e-12 else None
        rec["goods"] = [{"good": g, "tier": "upkeep", "bought_per_person": r(q * Fx[c.gi[g]]), "need_per_person": r(q),
                         "spend_per_person": r(q * Fx[c.gi[g]] * pbx[c.gi[g]]), "price": r(pbx[c.gi[g]]),
                         "shortage": r(1 - Fx[c.gi[g]])} for g, q in ups]
        rec["spending_per_person_week"] = r(cost)
        rec["needs"] = {"running": r(float(w.compute_fill))}
        return rec

    if by_role:                         # otherwise (no machine-pop history yet) one record per kind
        last_of = lambda k: np.asarray(hist[k][-1], float)[: c.R][ix]
        for j, name in enumerate(c.machine_pops):
            if c.phi_cap[j] == 0:       # human-only work has no machine pop (feature human-only-work)
                continue
            label = ("Agentic " if c.mental[j] else "Robotic ") + pop_label(c.worker_pops[j]).lower()
            size = last_of(f"machines.{name}")
            share = hist.get(f"machine_working_share.{name}")
            working = float((size * np.asarray(share[-1], float)[: c.R][ix]).sum()) if c.mental[j] and share else None
            out.append(machine(name, label, "agent" if c.mental[j] else "robot", float(size.sum()), [j],
                               S(earn_w[:, j]) if has else None, S(tax_w[:, j]) if has else None, working))
    else:
        for name, count, works in (("agents", agents, Mi), ("robots", robots, Pi)):
            out.append(machine(name, pop_label(name), name[:-1], count, list(works),
                               S(earn_w[:, works]) if has else None, S(tax_w[:, works]) if has else None))

    return {**clock_info(w), "region": region, "name": "World" if region is None else c.region_names[ix[0]],
            "population_m": r(total), "humans_m": r(float(N.sum())), "pops": out,
            "idle_robot_bodies_m": r(idle_bodies) if by_role else None,
            "units": "money per person (or machine) in credits/week; goods in units per person per week (1 unit = 1 credit at 2026 prices)",
            "details_available": has}
