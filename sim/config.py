"""Loads the YAML data files into numpy-friendly structures."""
from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path

import numpy as np
import yaml

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Human pops: owners first (column 0 of the pop arrays), then the worker pops in the order of
# `workers` in data/pops.yaml (feature worker-pops). Owners sell no work and stay special.
CAP = 0

# Millions (people / robots / agents) x credits per unit -> billions of credits.
K = 1e-3


def _load(path: Path):
    with open(path) as f:
        return yaml.safe_load(f)


class Config:
    """Static model definition: regions, goods, recipes, parameters."""

    FILES = ["regions", "goods", "buildings", "pops", "needs", "tech", "levers", "params", "events"]

    def __init__(self, data_dir: Path | str = DATA_DIR, scenario: str | None = None):
        data_dir = Path(data_dir)
        raw = {name: _load(data_dir / f"{name}.yaml") for name in self.FILES}
        self.raw = raw
        h = hashlib.sha256()
        for name in self.FILES:
            h.update((data_dir / f"{name}.yaml").read_bytes())
        # start-of-game scenarios (feature owner-spending): named overrides of params, fixed for the game
        self.scenarios = raw["params"].get("scenarios") or {}
        self.scenario = scenario or None
        if self.scenario:
            assert self.scenario in self.scenarios, f"unknown scenario {self.scenario}; known: {sorted(self.scenarios)}"
            for section, vals in self.scenarios[self.scenario]["params"].items():
                raw["params"][section].update(vals)
            h.update(self.scenario.encode())
        self.data_hash = h.hexdigest()[:16]

        # Regions
        self.regions = [r["id"] for r in raw["regions"]["regions"]]
        self.region_names = [r["name"] for r in raw["regions"]["regions"]]
        self.R = len(self.regions)
        self.ri = {r: i for i, r in enumerate(self.regions)}
        self.population = np.array([r["population"] for r in raw["regions"]["regions"]], float)
        rr = raw["regions"]["regions"]
        self.age_shares = np.array([r["age_shares"] for r in rr], float)        # 0-19 / 20-64 / 65+ (feature population)
        self.birth_rate = np.array([r["birth_rate"] for r in rr], float) / 1000  # per person a year
        self.death_rate = np.array([r["death_rate"] for r in rr], float) / 1000
        self.life_expectancy = np.array([r["life_expectancy"] for r in rr], float)
        self.dist = np.array(raw["regions"]["distance"], float)
        assert self.dist.shape == (self.R, self.R)

        # Goods
        goods = raw["goods"]["goods"]
        self.goods = [g["id"] for g in goods]
        self.G = len(self.goods)
        self.gi = {g: i for i, g in enumerate(self.goods)}
        self.is_global = np.array([g["scope"] == "global" for g in goods])
        self.freight = self.is_global & ~np.array([g.get("digital", False) for g in goods], dtype=bool)
        self.good_kind = [g["kind"] for g in goods]
        # feature stockpiling: physical goods that can be held in stock, and their weekly spoilage
        self.storable = np.array([bool(g.get("storable", False)) for g in goods])
        self.spoilage = np.array([float(g.get("spoilage", 0.0)) if g.get("storable") else 0.0 for g in goods])
        # storable consumer goods: the ones households keep in their pantries
        self.pantry = self.storable & np.array([k == "consumer" for k in self.good_kind])
        self.prod_share = np.zeros((self.G, self.R))
        for i, g in enumerate(goods):
            if g["scope"] == "global":
                s = np.array(g["initial_production_share"], float)
                self.prod_share[i] = s / s.sum()
        self._load_workers(raw)

        # Buildings and production lines (building, output good)
        b = raw["buildings"]["buildings"]
        self.buildings = list(b.keys())
        self.B = len(self.buildings)
        self.build_cost = np.array([b[x]["build_cost"] for x in self.buildings], float)
        self.unit_capacity = np.array([b[x]["unit_capacity"] for x in self.buildings], float)
        self.unit_build_cost = self.unit_capacity * self.build_cost
        self.depreciation = np.array([b[x]["depreciation"] for x in self.buildings], float)
        # feature stockpiling: storage each operational building provides; houses hold households' pantries
        self.storage_per_building = np.array([float(b[x].get("storage_per_building", 0.0)) for x in self.buildings])
        self.house_b = self.buildings.index("house") if "house" in self.buildings else None
        self.warehouse_b = self.buildings.index("warehouse") if "warehouse" in self.buildings else None
        self.is_house = np.array([x == "house" for x in self.buildings])
        self.lines: list[tuple[str, str]] = []
        rows = []
        tmax_rows = []
        mmax_rows = []
        for bname in self.buildings:
            tmax_cfg = b[bname].get("throughput_max", 1.0)
            mmax_cfg = b[bname].get("mechanization_max", 0.0)
            for out, recipe in b[bname]["outputs"].items():
                self.lines.append((bname, out))
                row = np.zeros(self.G)
                for g, v in recipe.items():
                    row[self.gi[g]] = v
                rows.append(row)
                tmax = float(tmax_cfg.get(out, 1.0)) if isinstance(tmax_cfg, dict) else float(tmax_cfg)
                tmax_rows.append(tmax)
                mmax = float(mmax_cfg.get(out, 0.0)) if isinstance(mmax_cfg, dict) else float(mmax_cfg)
                mmax_rows.append(mmax)
        self.L = len(self.lines)
        self.A0 = np.array(rows)  # (L, G) inputs per unit output
        self.line_throughput_max = np.array(tmax_rows, float)
        self.line_mechanization_max = np.array(mmax_rows, float)
        self.line_building = np.array([self.buildings.index(bn) for bn, _ in self.lines])
        self.line_output = np.array([self.gi[g] for _, g in self.lines])
        self.multi_output = np.array([len(b[bn]["outputs"]) > 1 for bn, _ in self.lines])
        self.has_lines = np.array([len(b[x]["outputs"]) > 0 for x in self.buildings])   # warehouses make nothing
        # Which lines produce each good
        self.producers = {g: [l for l in range(self.L) if self.line_output[l] == g] for g in range(self.G)}

        # Pops
        p = raw["pops"]["pops"]
        arr = lambda k: np.array(p[k], float)
        self.capitalist_share = arr("capitalist_share")
        self.unemployed_share = arr("unemployed_share")
        self.undernourished = arr("undernourished")   # 2026 share going without basic needs (feature going-without)
        self.participation = arr("participation")
        self.agents0 = arr("agents")
        self.robots0 = arr("robots")
        ls = self.worker_pops.index(raw["pops"]["living_standard_pop"])
        self.living_standard = self.prod_w[:, ls] / 850.0

        # Needs
        n = raw["needs"]
        self.need_basic = np.zeros(self.G)
        self.need_everyday = np.zeros(self.G)
        self.luxury = np.zeros(self.G)
        for g, v in n["tiers"]["basic"].items():
            self.need_basic[self.gi[g]] = v
        for g, v in n["tiers"]["everyday"].items():
            self.need_everyday[self.gi[g]] = v
        for g, v in n["luxury"].items():
            self.luxury[self.gi[g]] = v
        self.luxury /= self.luxury.sum()
        # comfort (feature consumer-goods): the first `multiple` x the needs basket above needs buys
        # more of ordinary goods; only spending beyond it buys the luxury mix
        cf = n.get("comfort") or {"multiple": 0.0, "weights": {}}
        self.comfort_multiple = float(cf["multiple"])
        self.comfort = np.zeros(self.G)
        for g, v in cf["weights"].items():
            self.comfort[self.gi[g]] = v
        if self.comfort.sum() > 0:
            self.comfort /= self.comfort.sum()
        assert self.comfort_multiple == 0 or self.comfort.sum() > 0, "comfort needs weights"
        self.class_mult = np.array([n["class_multiplier"][t] for t in self.pop_types], float)
        self.wb_weights = n["wellbeing_weights"]

        # Tech, levers, params, events
        self.tech = raw["tech"]
        self.lever_defs = raw["levers"]["levers"]
        self.params = raw["params"]
        self.events = raw["events"]["events"]
        self.start_date = dt.date.fromisoformat(str(self.params["start_date"]))
        self.end_date = dt.date.fromisoformat(str(self.params["end_date"]))
        self.warmup = int(self.params["warmup_weeks"])
        self.end_tick = (self.end_date - self.start_date).days // 7
        sav = self.params["households"]["savings"]
        self.savings = np.array([0.0] + [sav[p] for p in self.worker_pops], float)
        inv = self.params["investment"]
        self.rd_work = self.works.index(inv["rd_work"])          # the work research buys
        self.rd_support = self.works.index(inv["rd_support_work"])   # the support work it buys (feature researchers)
        self.rd_gdp_share = np.array(inv["rd_gdp_share"], float)   # 2026 R&D spending / GDP, per region
        self._check_pop_keys(n)
        self._load_stockpiling()

    def _load_stockpiling(self):
        """Stock parameters (feature stockpiling): per-good weeks become arrays over goods (0 elsewhere)."""
        sp = dict(self.params.get("stockpiling") or {})
        self.stock_on = bool(sp.get("enabled", False))
        self.stock = sp

        def weeks(key, mask):
            v = sp.get(key, 0.0)
            out = np.zeros(self.G)
            if isinstance(v, dict):
                for g, x in v.items():
                    assert mask[self.gi[g]], f"stockpiling.{key}: {g} can't be held there"
                    out[self.gi[g]] = float(x)
            else:
                out[mask] = float(v)
            return out
        self.comm_goods = self.storable.copy()            # owners hold every storable good
        self.rb_good = self.gi.get("robot_bodies")
        # storage one robot takes, units (a humanoid: about a hundredth of its 2026 body cost)
        self.robot_space = float(self.tech["robots"].get("storage_per_robot", 1000.0))
        trade = self.storable.copy()                      # goods owners restock and sell from stock
        if self.rb_good is not None:
            trade[self.rb_good] = False                   # idle robot bodies are the robot fleet's reserve
        self.stock_trade = trade
        self.target_weeks_comm = weeks("target_weeks_comm", trade)
        self.init_weeks_comm = weeks("init_weeks_comm", trade)
        self.target_weeks_hh = weeks("target_weeks_hh", self.pantry)
        self.init_weeks_hh = weeks("init_weeks_hh", self.pantry)

    def _load_workers(self, raw):
        """Worker pops, each selling one kind of work (feature worker-pops)."""
        wk = raw["pops"]["workers"]
        self.worker_pops = list(wk)
        self.NW = len(self.worker_pops)
        self.NP = 1 + self.NW
        self.pop_types = ["capitalists"] + self.worker_pops
        self.WI = np.arange(1, self.NP)                         # pop index of each worker pop
        self.works = [wk[p]["work"] for p in self.worker_pops]
        assert len(set(self.works)) == self.NW, "each kind of work is sold by one pop"
        for g in self.works:
            assert self.good_kind[self.gi[g]] == "labor", f"{g} must be a labor good"
        self.WG = np.array([self.gi[g] for g in self.works])   # good index of each work
        kinds = [wk[p]["kind"] for p in self.worker_pops]
        assert set(kinds) <= {"mental", "physical"}, kinds
        self.mental = np.array([k == "mental" for k in kinds])
        # machine pops by role: the agents or robots doing each kind of work (view only)
        self.machine_pops = [("agentic_" if m else "robotic_") + p for m, p in zip(self.mental, self.worker_pops)]
        self.is_labor = np.zeros(self.G, bool)
        self.is_labor[self.WG] = True
        assert self.is_labor.sum() == sum(k == "labor" for k in self.good_kind), "every labor good has a pop"
        self.prod_w = np.stack([np.array(wk[p]["output_per_worker"], float) for p in self.worker_pops], 1)   # (R, NW)
        share = np.zeros((self.R, self.NW))
        rest = [j for j, p in enumerate(self.worker_pops) if wk[p]["share"] == "rest"]
        assert len(rest) <= 1, "at most one worker pop takes the rest"
        for j, p in enumerate(self.worker_pops):
            if j not in rest:
                share[:, j] = wk[p]["share"]
        if rest:
            share[:, rest[0]] = 1.0 - share.sum(1)
        assert np.allclose(share.sum(1), 1.0) and (share >= 0).all(), "worker shares add up to 1"
        self.worker_share = share
        self.difficulty = np.array([float(wk[p].get("difficulty", 1.0)) for p in self.worker_pops])
        # ceiling of machine capability per machine pop (feature human-only-work): tech.<machine>.phi_max_by_pop
        # names worker pops whose work machines can do only up to that share (0 = human-only work)
        self.phi_cap = np.ones(self.NW)
        for m, mach in ((True, "agents"), (False, "robots")):
            d = raw["tech"][mach]
            for pop, v in (d.get("phi_max_by_pop") or {}).items():
                assert pop in self.worker_pops, f"tech.{mach}.phi_max_by_pop: unknown pop {pop}"
                j = self.worker_pops.index(pop)
                assert self.mental[j] == m, f"tech.{mach}.phi_max_by_pop: {pop} is not done by {mach}"
                self.phi_cap[j] = float(v) / d["phi_max"]
        self.retrain_in = np.array([float(wk[p]["retrain_in"]) for p in self.worker_pops])

    def _check_pop_keys(self, needs):
        """Every setting keyed by pop names every human pop (feature worker-pops)."""
        want = set(self.pop_types)
        tax = self.lever_defs["income_tax"]
        checks = {"levers income_tax keys": set(tax["keys"]), "levers income_tax default": set(tax["default"]),
                  "needs class_multiplier": set(needs["class_multiplier"]),
                  "households.savings": set(self.params["households"]["savings"]) | {"capitalists"}}
        for where, got in checks.items():
            assert got == want, f"{where}: expected {sorted(want)}, got {sorted(got)}"

    def date_of(self, tick: int) -> dt.date:
        return self.start_date + dt.timedelta(weeks=tick)

    def rules_text(self) -> str:
        """Human/agent readable description of the model, generated from the data."""
        lines = ["# Model rules (generated from data files)", ""]
        lines.append("Regions: " + ", ".join(self.region_names))
        lines.append("")
        lines.append("## Production recipes (inputs per 1 unit of output; labor is rescaled per region)")
        for (bn, out), row in zip(self.lines, self.A0):
            ins = ", ".join(f"{self.goods[g]} {row[g]:.2f}" for g in np.nonzero(row)[0])
            lines.append(f"- {bn} -> {out}: {ins}")
        lines.append("")
        lines.append("## Needs per person per week (reference living standard)")
        lines.append("basic: " + ", ".join(f"{self.goods[g]} {v:g}" for g, v in enumerate(self.need_basic) if v))
        lines.append("everyday: " + ", ".join(f"{self.goods[g]} {v:g}" for g, v in enumerate(self.need_everyday) if v))
        lines.append("")
        lines.append("## Technology: dT = rate * (RD/RD0)^alpha * T^beta * (1 - T/t_max)")
        for k, t in self.tech["tracks"].items():
            lines.append(f"- {k}: " + ", ".join(f"{a}={b}" for a, b in t.items()))
        lines.append("- agents: " + ", ".join(f"{a}={b}" for a, b in self.tech["agents"].items()))
        lines.append("- robots: " + ", ".join(f"{a}={b}" for a, b in self.tech["robots"].items()))
        lines.append("")
        lines.append("## Levers")
        for k, d in self.lever_defs.items():
            lines.append(f"- {k} ({d['unit']}, {d['min']}..{d['max']}): {d['description']}")
        return "\n".join(lines)
