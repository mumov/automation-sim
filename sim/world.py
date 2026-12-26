"""The simulation core: world state and the weekly tick.

Units
-----
* pops, agents, robots: millions
* goods and money: billions of credits (bn) per week; 1 unit of a good
  costs 1 credit at the 2026 calibration prices
* per-person / per-agent values: credits; multiply by K (1e-3) with millions
  to get bn

Tick phases (see docs/world/tick.md):
  1 actions  2 tech  3 owner decisions  4 labor  5 goods + production
  6 (surcharge)  7 income, taxes, government  8 pops adapt
  9 construction / robots / depreciation  10 indicators + events
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from . import fiscal, negotiation
from .config import CAP, K, Config
from .levers import LeverChange, Levers


def _Phi(x):
    """Standard normal distribution function (Abramowitz & Stegun 7.1.26, error < 2e-7)."""
    x = np.asarray(x, float)
    z = np.abs(x) / np.sqrt(2.0)
    t = 1.0 / (1.0 + 0.3275911 * z)
    y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-z * z)
    return 0.5 * (1.0 + np.sign(x) * y)


def _share_below(m, d, sig):
    """Share of households whose budget is below d, when budgets are log-normal around the
    mean m with spread sig (feature going-without). m, d, sig broadcast."""
    m, d = np.broadcast_arrays(np.asarray(m, float), np.asarray(d, float))
    out = np.where(d > 0, 1.0, 0.0)
    ok = (m > 0) & (d > 0)
    mu = np.log(np.where(ok, m, 1.0)) - sig * sig / 2
    return np.where(ok, _Phi((np.log(np.where(ok, d, 1.0)) - mu) / sig), out)


def _spent_up_to(m, d, sig):
    """Average of min(budget, d) over households: what they spend on needs costing d (feature going-without)."""
    m, d = np.broadcast_arrays(np.asarray(m, float), np.asarray(d, float))
    ok = (m > 0) & (d > 0)
    mm, dd = np.where(ok, m, 1.0), np.where(ok, d, 1.0)
    a = (np.log(dd) - (np.log(mm) - sig * sig / 2)) / sig
    return np.where(ok, mm * _Phi(a - sig) + dd * (1 - _Phi(a)), 0.0)


def _roles_with_idle(working, total, prev):
    """Spread idle agents over the roles (mental works) they last had (feature worker-pops; view only).
    working (R, m): agents at work per owner region and role; total (R,): all agents; prev (R, m) or
    None: last week's role sizes. Agents a role lost since last week are idle in that role first;
    any other idle agents (new ones, or more than the roles lost) are spread by the working shares."""
    idle = np.maximum(total - working.sum(1), 0.0)
    lost = np.maximum(prev - working, 0.0) if prev is not None else np.zeros_like(working)
    ls = lost.sum(1)
    from_lost = np.where(ls > idle, idle / np.maximum(ls, 1e-300), 1.0)[:, None] * lost
    rest = idle - from_lost.sum(1)
    ws = working.sum(1, keepdims=True)
    share = np.where(ws > 0, working / np.maximum(ws, 1e-300), 1.0 / working.shape[1])
    return working + from_lost + rest[:, None] * share


def _logistic_phi(T, d: dict, difficulty=1.0):
    """Capability: the share of a kind of work machines can do. difficulty scales the midpoint
    of the machine's general curve (feature worker-pops)."""
    return d["phi_max"] / (1.0 + np.exp(-d["phi_k"] * (np.log(T) - np.log(d["phi_half"] * difficulty))))


def switch_share(gain, sensitivity, cap=1.0):
    """The one switching rule (feature worker-pops): the share of a pool that moves in a week is
    min(sensitivity x relative gain, cap), and nothing when the gain is zero or negative. cap
    (switching.max_share, 0.25) is the most that can move in one week; idle agents entering service
    have no cap."""
    return np.minimum(sensitivity * np.maximum(gain, 0.0), cap)


def retraining(looking, income, rate, sensitivity=1.0, boost=1.0, premium=None, cap=1.0):
    """People a week who retrain from each worker pop to each other one, (R, source, destination)
    (feature worker-pops). looking (R, NW): people looking for other work (unsold hours in
    full-time people); income (R, NW): what a person in each pop gets for the hours they offer in a
    week (sold share x wage after tax + unsold share x benefit). From a to b:
    looking[a] x min(sensitivity x gap, cap) x rate[b] x boost, gap = max(income[b] / income[a] / r - 1, 0).
    r stands in for the cost of training until education is priced: premium (R, NW) is each pop's
    2026 full-week wage after tax, and r = max(premium[b] / premium[a], 1), so moving up the pay
    ladder needs more than its 2026 premium and moving down any gain (r = 1 without premium).
    A source never sends more than all its people looking (shares scaled down to 1 if needed)."""
    NW = looking.shape[1]
    off = 1.0 - np.eye(NW)[None, :, :]
    inc = np.maximum(np.asarray(income, float), 0.0)
    ratio = np.where(inc[:, :, None] > 0, inc[:, None, :] / np.maximum(inc[:, :, None], 1e-300),
                     np.where(inc[:, None, :] > 0, np.inf, 1.0))
    if premium is not None:
        p = np.maximum(np.asarray(premium, float), 1e-300)
        ratio = ratio / np.maximum(p[:, None, :] / p[:, :, None], 1.0)
    gap = ratio - 1.0
    share = switch_share(gap, sensitivity, cap) * off
    share = share * np.asarray(rate)[None, None, :] * np.asarray(boost, float).reshape(-1, 1, 1)
    tot = share.sum(2, keepdims=True)
    share = share * np.where(tot > 1, 1 / np.maximum(tot, 1e-300), 1.0)
    return np.maximum(looking, 0)[:, :, None] * share


class World:
    def __init__(self, cfg: Config | None = None, seed: int = 1, warmup: bool = True):
        self.cfg = cfg or Config()
        self.seed = seed
        self.rng = np.random.default_rng(seed)  # reserved; the model is currently deterministic
        self.levers = Levers(self.cfg)
        self.action_log: list[dict] = []
        self.history: dict[str, list] = defaultdict(list)
        self.events: list[dict] = []
        self._fired: set = set()
        self._init_state()
        self._calibrate()
        self.tick = -self.cfg.warmup if warmup else 0
        self.provisional = False
        if warmup:
            while self.tick < 0:
                self.step()
        self._discretize_buildings()
        if self.cfg.stock_on:
            self._fit_pantries(frozen=False)      # houses are whole buildings now
        fiscal.initialize(self)
        self._mark_start()
        if warmup:
            # Record the calibrated start as a provisional week 0, so indicators exist
            # before the first week is played. The first real week replaces it.
            self._record(self._start_locals, provisional=True)
            del self._start_locals

    # ------------------------------------------------------------------ state
    def _init_state(self):
        c = self.cfg
        R, G, L, B = c.R, c.G, c.L, c.B
        NP, NW, WI = c.NP, c.NW, c.WI
        pop = c.population
        # N: people per pop. offered: share of each worker pop's hours it offers (feature
        # negotiated-wages); the rest is time between jobs, today's unemployment.
        self.N = np.zeros((R, NP))
        self.N[:, CAP] = pop * c.capitalist_share
        rest = pop - self.N[:, CAP]
        self.N[:, WI] = rest[:, None] * c.worker_share
        self.offered = np.repeat(1 - c.unemployed_share[:, None], NW, axis=1)
        self.worked = self.offered.copy()   # share of each worker pop's hours worked last week
        # People by age (feature population): (region, pop, [children 0-19, working age 20-64, retired 65+]).
        # Workers per person = working-age share x the share of them in the labor force (lfp),
        # set so 2026 has today's workforce (`participation`).
        self.age = self.N[:, :, None] * c.age_shares[:, None, :]
        self.lfp = c.participation / c.age_shares[:, 1]
        self.part = np.broadcast_to(c.participation[:, None], (R, NP)).copy()
        self.demo = None                # birth and death rates, set from the first played week
        self.pop_peak = self.N.sum(1).copy()
        self.agents = c.agents0.copy()
        self.robots = c.robots0.copy()
        # one technology level per region and track (feature research)
        self.T = {k: np.full(R, float(v["start"])) for k, v in c.tech["tracks"].items()}
        self.pg = np.ones(G)
        self.preg = np.ones((R, G))
        self.sur = np.zeros((R, G))
        self.cap = np.zeros((R, B))
        self.buildings = np.zeros((R, B), dtype=np.int64)
        self.build_progress = np.zeros((R, B), dtype=float)
        self.derelicts = np.zeros((R, B), dtype=np.int64)
        self.wear = np.zeros((R, B), dtype=float)
        self.repair_progress = np.zeros((R, B), dtype=float)
        self.derelict_decay = np.zeros((R, B), dtype=float)
        self.maint_fill = np.ones((R, B), dtype=float)
        self.util = np.ones((R, L))
        self.mix = np.ones((R, L))
        self.sigma = np.ones((R, NW))      # calibration scale of each work's input coefficients
        self.M_pop = np.zeros((R, NP))
        self.M_cap = np.zeros(R)
        self.M_gov = np.zeros(R)
        self.transport_loss = 0.0
        self.inc_s = np.zeros((R, NP))
        self.gov_rev_s = np.zeros(R)
        self.avg_wage = np.ones(R)
        self.sell_last = np.ones((R, G))
        self.fill_last = np.ones((R, G))
        self.fin_last = np.ones((R, G))     # share of producers' input needs met last week
        self.prov_pp = np.zeros((R, G))     # public services per person (units / week), feature government
        self.pub_share0 = None              # 2026 share of revenue for public purchases, set at the start
        self.pub_pp0 = None                 # 2026 real public services & health care per person (feature government)
        self.cpi0 = None                    # 2026 consumer price level per region (feature indexation)
        self.compute_fill = 1.0
        self.agent_marg = 0.0
        self.agent_room = 0.0
        self.agent_best_v = 0.0
        self.rob_marg = np.zeros(R)
        self.wellbeing = np.full((R, NP), 0.8)
        self.wb_slow = np.full(R, 0.8)
        self.rd_units_last = np.zeros((R, len(c.tech["tracks"])))   # research units per region and track
        self.rd0 = None                 # per track: the 2026 research of the region that spent most
        self.rd_split = np.broadcast_to(self._rd_base(), (R, len(c.tech["tracks"]))).copy()
        self.bill_s = None              # smoothed bills research could cut (mental work, physical work, inputs)
        self.bill0 = None               # the same in 2026
        self.dep_prev = None            # last week's agent placement, owner x work region x mental work (agents stay put)
        self.avail_prev = None          # last week's available agents per owner
        self.auto_share_prev = np.zeros((R, NW))  # last week's share of each work done by machines (feature buildings)
        self.prod_last = np.ones((R, L))         # effective throughput per unit of capacity (feature buildings)
        # how spread out budgets are within a pop (feature population)
        self.spread = np.full(R, 0.4)
        self.rd_budget0 = None          # owners' research budget in 2026
        self.rd_share0 = np.zeros(R)          # owners' 2026 research share of investment (set by calibration)
        self.rd_units0 = None           # each region's 2026 research units (feature researchers)
        self.rd_res_share = np.ones(R)  # share of research's work spending that buys research work (set by calibration)
        self.mrel0 = None
        self.mix0 = None
        self.roi0 = None
        self.roi_s = None
        # owner investment by target stock (feature owner-investment)
        self.need_s = None              # smoothed capacity each line's demand needs (R, L), in capacity units
        self.trend_s = None             # smoothed weekly growth of that need (R, L)
        self.normal_use = None          # each building type's need / capacity in 2026 (R, B)
        self.rob_next = None            # what the next robot bought earns after tax, per week (R,)
        self.rob_target = None          # robots that could be deployed profitably at planned work (R,)
        self.alloc_s = None             # owners' split of the money for new capital over the options (R, B+1)
        self.rob_on = None              # robots in service (R,), feature worker-pops; None: all of them
        self.rob_dep_prev = None        # last week's robot placement per physical work (R, n_phys)
        self.rob_unhoused = np.zeros(R)  # robots without commercial storage last week (feature stockpiling)
        # The hours market (feature negotiated-wages): each side's expected wage per unit of work and how far
        # it concedes, set at the 2026 start. Buyers are the production lines and, last, research (R, L+1, NW).
        self.rules = negotiation.Rules(**c.params["negotiation"]["rules"])
        self.pay = np.ones((R, NW))     # last week's agreed wage per unit of work
        self.ask_exp = None
        self.ask_con = np.zeros((R, NW))
        self.bid_exp = None
        self.bid_con = np.zeros((R, L + 1, NW))
        self.ben_scale = np.ones(R)     # share of requested benefits paid last week
        self.premium0 = None            # each pop's 2026 full-week wage after tax (R, NW): stands in for training cost
        self.inv_plan = None            # this week's investment plan, for the dashboard
        self.transfers_s = np.zeros(R)
        # Stocks of storable goods (feature stockpiling): owners' commercial stocks (the robot_bodies
        # column holds idle robot bodies, in units), households' pantries per pop, the region's
        # smoothed use of each good, each pop's normal consumption, and how much each pop drew from
        # its pantry last week (hh_short: how much it wanted to). house_share: each pop's share of household storage.
        self.stock_comm = np.zeros((R, G))
        self.stock_hh = np.zeros((R, NP, G))
        self.use_s = None
        self.cons_s = None
        self.hh_drawn = np.zeros((R, NP, G))
        self.hh_short = np.zeros((R, NP, G))
        self.house_share = None
        self._auto_params()

    def _auto_params(self):
        t = self.cfg.tech
        a, r = t["agents"], t["robots"]
        Ta, Tr = self.T["agent"], self.T["robot"]
        self.qa = a["q0"] * Ta ** a["q_exp"]
        self.ca = a["compute0"] * Ta ** a["compute_exp"]
        self.ea = a["energy"]
        self.phi_a = _logistic_phi(Ta, a)       # general curves (difficulty 1)
        self.qr = r["q0"] * Tr ** r["q_exp"]
        self.cr = r["compute0"] * Tr ** r["compute_exp"]
        self.er = r["energy"]
        self.mr = r["machines"]
        self.body_cost = r["body_cost0"] * Tr ** r["body_cost_exp"]
        self.phi_r = _logistic_phi(Tr, r)
        # capability per owner region and kind of work: mental work by agents, physical by robots
        c = self.cfg
        self.phi_w = np.where(c.mental[None, :], _logistic_phi(Ta[:, None], a, c.difficulty[None, :]),
                              _logistic_phi(Tr[:, None], r, c.difficulty[None, :]))
        if (c.phi_cap != 1).any():          # per machine pop ceiling (feature human-only-work)
            self.phi_w = self.phi_w * c.phi_cap[None, :]

    def _rd_base(self) -> np.ndarray:
        """2026 split of research over the tracks (agent, robot, production)."""
        b = np.array([t["rd_share"] for t in self.cfg.tech["tracks"].values()], float)
        return b / b.sum()

    def _coefs(self) -> np.ndarray:
        """Effective input coefficients (R, L, G)."""
        c = self.cfg
        A = np.broadcast_to(c.A0, (c.R, c.L, c.G)).copy()
        prod_f = self.T["production"] ** c.tech["production_input_exp"]
        nonlab = ~c.is_labor
        A[:, :, nonlab] *= prod_f[:, None, None]
        A[:, :, c.WG] *= self.sigma[:, None, :]
        mech = c.tech.get("mechanization")
        if mech and np.any(c.line_mechanization_max > 0.0):
            g_mw = c.gi.get("manual_work")
            g_mach = c.gi.get("machines")
            g_en = c.gi.get("energy")
            if g_mw is not None:
                t_max = float(c.tech["tracks"]["production"]["t_max"])
                frac = np.clip((self.T["production"] - 1.0) / max(t_max - 1.0, 1e-12), 0.0, 1.0) ** float(mech.get("exp", 1.0))
                m = frac[:, None] * c.line_mechanization_max[None, :]
                saved = m * A[:, :, g_mw]
                A[:, :, g_mw] -= saved
                if g_mach is not None:
                    A[:, :, g_mach] += saved * float(mech.get("machines_ratio", 0.0)) * prod_f[:, None]
                if g_en is not None:
                    A[:, :, g_en] += saved * float(mech.get("energy_ratio", 0.0)) * prod_f[:, None]
        return A

    def _building_efficiency(self, frozen: bool = False) -> np.ndarray:
        """Tech-driven output multiplier per building complex (R,), feature buildings."""
        if frozen:
            return np.ones(self.cfg.R)
        return self.T["production"] ** self.cfg.tech["production_capacity_exp"]

    def _auto_throughput(self, A: np.ndarray, frozen: bool) -> np.ndarray:
        """Automation throughput multiplier per production line (R, L), feature buildings."""
        c = self.cfg
        prod = np.ones((c.R, c.L))
        if frozen or not np.any(c.line_throughput_max > 1.0):
            return prod
        work = A[:, :, c.WG]
        auto = (work * self.auto_share_prev[:, None, :]).sum(2) / np.maximum(work.sum(2), 1e-12)
        prod += (c.line_throughput_max[None, :] - 1.0) * auto
        return prod

    def _productivity(self, A: np.ndarray, frozen: bool) -> np.ndarray:
        """Combined building efficiency x automation throughput (R, L)."""
        return self._building_efficiency(frozen)[:, None] * self._auto_throughput(A, frozen)

    # ------------------------------------------------------------- stockpiling
    def _storage(self, frozen: bool = False) -> dict:
        """Storage per region (feature stockpiling), bn units: commercial (warehouses + on-site storage of
        other operational buildings) and household (houses). During the settle-in, buildings are
        still continuous capacity."""
        c = self.cfg
        n = np.maximum(self.cap, 0.0) / c.unit_capacity[None, :] if frozen else self.buildings.astype(float)
        st = n * c.storage_per_building[None, :]
        wh = st[:, c.warehouse_b] if c.warehouse_b is not None else np.zeros(c.R)
        comm = st[:, ~c.is_house].sum(1)
        hh = st[:, c.is_house].sum(1)
        return dict(comm=comm, warehouse=wh, onsite=comm - wh, hh=hh)

    def _comm_used(self) -> np.ndarray:
        """Commercial storage in use (R,): every storable good owners hold, idle robot bodies included."""
        c = self.cfg
        return self.stock_comm[:, c.storable & c.stock_trade].sum(1) + self._robot_space()

    def _robot_rent(self, pb) -> np.ndarray:
        """Weekly cost of one robot's storage space (R,), credits (feature stockpiling): its space x
        the warehouse cost per unit of space x (depreciation + warehouses' normal return a week)."""
        c = self.cfg
        if not c.stock_on or c.warehouse_b is None or self.roi0 is None:
            return np.zeros(c.R)
        wb = c.warehouse_b
        space = c.unit_build_cost[wb] / c.storage_per_building[wb] * pb[:, c.gi["construction_points"]]
        ret = np.maximum(np.nan_to_num(self.roi0[:, wb]), 0.0) / 52
        return c.robot_space * space * (c.depreciation[wb] + ret)

    def _robot_space(self) -> np.ndarray:
        """Commercial storage the robot fleet takes (R,), bn units: robots.storage_per_robot each."""
        return self.robots * self.cfg.robot_space * K

    def _space_factor(self) -> np.ndarray:
        """Storage per unit of each storable good (R, G): 1, robot bodies their robot's space per body unit."""
        c = self.cfg
        f = np.ones((c.R, c.G))
        if c.rb_good is not None:
            f[:, c.rb_good] = c.robot_space / np.maximum(self.body_cost, 1e-300)
        return f

    def _hh_cap_pop(self, cap_hh) -> np.ndarray:
        """Household storage per pop (R, NP): by each pop's share of the region's housing (feature stockpiling)."""
        share = self.house_share
        if share is None:
            share = self.N / np.maximum(self.N.sum(1, keepdims=True), 1e-300)
        return cap_hh[:, None] * share

    def _restock_gate(self) -> np.ndarray:
        """Restocking slows as last week's fill of a good falls (R, G): stocks aren't rebuilt in a shortage."""
        fl = float(self.cfg.stock.get("restock_fill_floor", 0.95))
        return np.clip((self.fill_last - fl) / max(1 - fl, 1e-9), 0.0, 1.0)

    def _comm_plan(self, frozen: bool, reserved=0.0) -> dict:
        """Owners' target stocks and restocking demand this week (feature stockpiling), (R, G) units.
        reserved (R,): room taken by the robots owners buy this week (robots keep their place first)."""
        c = self.cfg
        sp = c.stock
        cap = self._storage(frozen)["comm"]
        used = self._comm_used()
        if self.use_s is None:
            target = np.zeros((c.R, c.G))
        else:
            target = c.target_weeks_comm[None, :] * self.use_s
            room = np.maximum(cap - self._robot_space(), 0)   # beside the robot fleet
            tt = target.sum(1)
            target *= np.where(tt > room, room / np.maximum(tt, 1e-300), 1.0)[:, None]
        gap = np.maximum(target - self.stock_comm, 0) * c.stock_trade[None, :]
        q = sp["lambda_restock"] * gap * self._restock_gate()
        head = np.maximum(cap - used - reserved, 0)
        tq = q.sum(1)
        q *= np.where(tq > head, head / np.maximum(tq, 1e-300), 1.0)[:, None]
        return dict(target=target, restock=q, cap=cap)

    def _pantry_plan(self, budget, pb, frozen: bool, qc_full) -> dict:
        """Each pop's pantry target and restocking (feature stockpiling): (R, NP, G) units, and its cost
        (R, NP) bn, paid out of the pop's consumption budget. qc_full: what the pop would buy to
        consume this week with its whole budget."""
        c = self.cfg
        sp = c.stock
        cap_pop = self._hh_cap_pop(self._storage(frozen)["hh"])
        z = np.zeros((c.R, c.NP, c.G))
        if self.cons_s is None:
            return dict(target=z, q=z, cost=np.zeros((c.R, c.NP)), cap=cap_pop)
        target = c.target_weeks_hh[None, None, :] * self.cons_s
        tt = target.sum(-1)
        target *= np.where(tt > cap_pop, cap_pop / np.maximum(tt, 1e-300), 1.0)[:, :, None]
        # no restocking while the pop is short of its normal consumption (drawing on its pantry, or
        # wanting to and finding it empty): pantries are rebuilt once budgets and shops are back to normal
        short = np.maximum(self.hh_short, np.maximum(self.cons_s - qc_full, 0))
        drawing = np.clip(1 - short / np.maximum(0.02 * self.cons_s, 1e-300), 0.0, 1.0)
        q = sp["lambda_hh_restock"] * np.maximum(target - self.stock_hh, 0) * c.pantry * drawing
        q *= self._restock_gate()[:, None, :]
        head = np.maximum(cap_pop - self.stock_hh.sum(-1), 0)
        tq = q.sum(-1)
        q *= np.where(tq > head, head / np.maximum(tq, 1e-300), 1.0)[:, :, None]
        cost = (q * pb[:, None, :]).sum(-1)
        lim = 0.2 * np.maximum(budget, 0)                 # at most a fifth of the budget
        q *= np.where(cost > lim, lim / np.maximum(cost, 1e-300), 1.0)[:, :, None]
        cost = (q * pb[:, None, :]).sum(-1)
        return dict(target=target, q=q, cost=cost, cap=cap_pop)

    def _release(self, D, Din, S, stk) -> np.ndarray:
        """Stock owners sell this week (R, G) (feature stockpiling); restocking demand never draws stocks.
        Local first: stock above target covers the region's own imports (no import surcharge).
        Buffers: while the world market is short, each region draws its stock (below target too) to
        cover its own buyers' share of the shortage. Exports: stock still above target is offered to
        the world while it is short, lambda_release of it a week, or all of it when even producers
        are short of the good. Stock on sale at the week's plans stays on sale while lines cut back:
        withdrawing it as they do would leave the shortage open however far they cut."""
        c = self.cfg
        m = (c.stock_trade & c.is_global)[None, :]
        avail = np.where(m, np.maximum(stk["avail"], 0), 0.0)
        want = np.maximum(D - stk["own"], 0)
        excess = np.maximum(avail - stk["target"], 0)
        local = np.minimum(excess, np.maximum(want - S, 0))
        S1 = S + local
        short = np.maximum(want.sum(0) - S1.sum(0), 0)
        unmet = want * (short / np.maximum(want.sum(0), 1e-300))[None, :]
        buffer = np.minimum(avail - local, unmet)
        S2 = S1 + buffer
        short2 = np.maximum(want.sum(0) - S2.sum(0), 0)
        excess2 = np.maximum(avail - local - buffer - stk["target"], 0)
        severe = Din.sum(0) > S2.sum(0)
        offer = excess2 * np.where(severe, 1.0, c.stock["lambda_release"])[None, :]
        tot = offer.sum(0)
        offer *= np.where(tot > short2, short2 / np.maximum(tot, 1e-300), 1.0)[None, :]
        rel = np.where(m, local + buffer + offer, 0.0)
        held = np.maximum(stk.setdefault("on_sale", rel) - rel, 0)
        still = np.maximum(want.sum(0) - (S + rel).sum(0), 0)
        return rel + held * np.minimum(still / np.maximum(held.sum(0), 1e-300), 1.0)[None, :]

    def _update_comm_stocks(self, frozen, S, D, Din, F, Fin, SR, rel, q_restock, q_hh, target, arriving=0.0) -> dict:
        """Owners' stocks after the markets (feature stockpiling): stock sold leaves, restocking arrives,
        unsold output is stored while there is room and the stock is below max_stock_multiple x its
        target (the rest is lost), then spoilage. arriving (R,): room the robots bought this week take
        (feature stockpiling). Returns the week's flows (R, G) units."""
        c = self.cfg
        trade = c.stock_trade[None, :]
        sold = rel * SR
        got = q_restock * F
        self.stock_comm = np.where(trade, np.maximum(self.stock_comm - sold + got, 0), self.stock_comm)
        unsold = np.maximum(S - rel, 0) * (1 - SR) * c.storable[None, :]
        keep = np.maximum(float(c.stock.get("max_stock_multiple", 2.0)) * target - self.stock_comm, 0)
        unsold = np.where(trade, np.minimum(unsold, keep), unsold)
        if frozen and c.rb_good is not None:      # the robot fleet stays fixed in the settle-in
            unsold[:, c.rb_good] = 0.0
        head = np.maximum(self._storage(frozen)["comm"] - self._comm_used() - arriving, 0)
        tu = (unsold * self._space_factor()).sum(1)
        stored = unsold * np.where(tu > head, head / np.maximum(tu, 1e-300), 1.0)[:, None]
        self.stock_comm = np.where(trade, self.stock_comm + stored, self.stock_comm)
        spoiled = np.where(trade, self.stock_comm * c.spoilage[None, :], 0.0)
        self.stock_comm = self.stock_comm - spoiled
        use = np.where(trade, np.maximum(Din * Fin + (D - Din) * F - got - q_hh.sum(1) * F, 0), 0.0)
        a = float(c.stock.get("use_smoothing", 0.05))
        self.use_s = use if self.use_s is None else self.use_s + a * (use - self.use_s)
        lost = np.maximum(S - rel, 0) * (1 - SR) * c.storable[None, :] - stored
        return dict(sold=sold, restocked=got, stored=stored, lost=lost, spoiled=spoiled, use=use)

    def _update_pantries(self, qc_eat, qc_full, hhp, F, pb, flows):
        """Pantries after the markets (feature stockpiling). Pops draw on them to cover what the shops
        couldn't deliver and any fall of their budget below normal consumption; restocking arrives; then
        spoilage. Returns the fill of each good counting pantry draws (R, G) and the value of what pops
        drew beyond the shops' shortfall (R, NP), which eases their budgets."""
        c = self.cfg
        pan = c.pantry[None, None, :]
        short_mkt = np.where(pan, qc_eat * (1 - F)[:, None, :], 0.0)
        short_inc = np.where(pan, np.maximum(self.cons_s - qc_full, 0), 0.0) if self.cons_s is not None else 0.0
        self.hh_short = short_mkt + short_inc
        drawn = np.minimum(self.stock_hh, self.hh_short)
        drawn_mkt = np.minimum(drawn, short_mkt)
        got = hhp["q"] * F[:, None, :]
        self.stock_hh = np.maximum(self.stock_hh - drawn + got, 0)
        spoiled = self.stock_hh * c.spoilage[None, None, :]
        self.stock_hh = self.stock_hh - spoiled
        consumed = np.where(pan, qc_eat * F[:, None, :] + drawn, 0.0)
        a = float(c.stock.get("consumption_smoothing", 0.02))
        self.cons_s = consumed if self.cons_s is None else self.cons_s + a * (consumed - self.cons_s)
        self.hh_drawn = drawn
        gh = c.gi["housing"]
        hs = qc_eat[:, :, gh]
        self.house_share = np.where(hs.sum(1, keepdims=True) > 0, hs / np.maximum(hs.sum(1, keepdims=True), 1e-300),
                                    self.N / np.maximum(self.N.sum(1, keepdims=True), 1e-300))
        bought = qc_eat.sum(1)
        Fw = np.where(c.pantry[None, :], np.minimum(1.0, F + drawn_mkt.sum(1) / np.maximum(bought, 1e-300)), F)
        boost = ((drawn - drawn_mkt) * pb[:, None, :]).sum(-1)
        if flows is not None:
            flows.update(hh_drawn=drawn, hh_restocked=got, hh_spoiled=spoiled, hh_consumed=consumed,
                         hh_bought=np.where(pan, qc_eat * F[:, None, :], 0.0))
        return Fw, boost

    def _buyer_prices(self) -> np.ndarray:
        c = self.cfg
        pb = self.preg.copy()
        pb[:, c.is_global] = self.pg[c.is_global] * (1 + self.sur[:, c.is_global])
        return pb

    def _seller_prices(self) -> np.ndarray:
        c = self.cfg
        ps = self.preg.copy()
        ps[:, c.is_global] = self.pg[c.is_global]
        return ps

    def _cpi(self, pb: np.ndarray) -> np.ndarray:
        """Consumer price level per region (basic + everyday needs basket, 2026 ≈ 1)."""
        basket = self.cfg.need_basic + self.cfg.need_everyday
        return (pb * basket).sum(1) / basket.sum()

    def _owner_cpi(self, pb: np.ndarray) -> np.ndarray:
        """Price index of owners' luxury-tier basket (2026 ≈ 1; feature owner-spending)."""
        return (pb * self.cfg.luxury).sum(1)

    def capacity(self):
        """Work each worker pop could do in a week (R, NW), units (bn): every participating worker full time."""
        WI = self.cfg.WI
        return self.N[:, WI] * self.part[:, WI] * self.cfg.prod_w * K

    # ----------------------------------------------------- the hours market
    def _reserve_weeks(self, pb):
        """How many weeks of basic needs each worker pop's savings and pantry would cover (R, NW)."""
        WI = self.cfg.WI
        need = (self._needs_pp(pb, self.prov_pp)["d1"] * self.N * K)[:, WI]
        held = np.maximum(self.M_pop[:, WI], 0) + (self.stock_hh * pb[:, None, :]).sum(-1)[:, WI]
        return negotiation.weeks_covered(held, need)

    def _stock_weeks(self, planned):
        """How many weeks each line's customers could be served from its region's stock if it stood still
        (R, L + 1). Goods that can't be stored cover none. Research, last, sells nothing, so it can wait."""
        c = self.cfg
        out = c.line_output
        held = np.where(c.stock_trade[None, :], self.stock_comm, 0.0)[:, out]
        made = np.stack([planned[:, out == g].sum(1) for g in out], 1)      # lines making the same good share its stock
        return np.concatenate([negotiation.weeks_covered(held, made), np.full((c.R, 1), np.inf)], 1)

    def _negotiate(self, want, ceiling, planned, pb, pol, ref_wage):
        """One week's round for every kind of work in every region (feature negotiated-wages).
        want (R, L+1, NW): hours each line, and research last, bids for (work units); ceiling: the most each
        could pay per unit; planned (R, L): the output lines plan. Returns the average wage agreed for each work, and the round, for learning
        once the week's work is known."""
        c = self.cfg
        R, NW, B = c.R, c.NW, c.L + 1
        p = c.params["negotiation"]
        rules = self.rules
        t_w = np.stack([pol[f"income_tax.{q}"] for q in c.worker_pops], 1)
        # sellers accept nothing below the benefit an hour of work costs them, or the minimum wage
        minimum = pol["minimum_wage"] * ref_wage if self.cpi0 is not None else np.zeros(R)
        floor = negotiation.least_accepted((pol["unemployment_benefit"] * ref_wage * self.ben_scale)[:, None] / c.prod_w,
                                           t_w, minimum[:, None] / c.prod_w)
        floor = np.maximum(floor, c.params["prices"]["min_price"])
        # employers know the benefit and the minimum wage (both are public), so they don't expect or try less
        lowest = np.broadcast_to(floor[:, None], self.bid_exp.shape)
        expect = np.maximum(self.bid_exp, lowest)
        cap = np.minimum(ceiling, expect * (1 + p["bid_reach"]))
        hours = self.capacity() * self.offered
        ask, ask_h = negotiation.offers(self.ask_exp.ravel(), floor.ravel(), self.ask_con.ravel(), hours.ravel(),
                                        negotiation.SELL, rules)
        bid, bid_h = negotiation.bids(self.bid_exp, cap, lowest, self.bid_con, want, rules)
        pts = ask.shape[1]
        bid, bid_h = (x.reshape(R, B, NW, pts) for x in (bid, bid_h))
        sold = negotiation.Fills(np.zeros_like(ask), np.zeros_like(ask))
        got = negotiation.Fills(np.zeros_like(bid), np.zeros_like(bid))
        pay = self.preg[:, c.WG].copy()
        for r in range(R):
            for j in range(NW):
                who = np.flatnonzero(want[r, :, j] > 0)
                s = r * NW + j
                if not len(who) or hours[r, j] <= 0:
                    continue
                a, b = negotiation.meet(ask[s: s + 1], ask_h[s: s + 1], bid[r, who, j], bid_h[r, who, j])
                sold.hours[s], sold.value[s] = a.hours[0], a.value[0]
                got.hours[r, who, j], got.value[r, who, j] = b.hours, b.value
                if a.hours.sum() > 0:
                    pay[r, j] = a.value.sum() / a.hours.sum()
        return pay, dict(floor=floor, cap=cap, ask_h=ask_h, bid_h=bid_h, sold=sold, got=got, offered=hours,
                                             hired=sold.hours.sum(1).reshape(R, NW),
                                             urgency=negotiation.urgency(self._reserve_weeks(pb), rules),
                                             buyer_urgency=negotiation.urgency(self._stock_weeks(planned), rules))

    def _learn(self, rnd, worked, dcpi):
        """Both sides revise from the hours they traded. Hours agreed but not needed (goods ran short) count as
        unsold for the pop. Expected wages follow part of consumer price changes, like the wages themselves."""
        c = self.cfg
        used = np.where(rnd["hired"] > 0, np.minimum(worked / np.maximum(rnd["hired"], 1e-300), 1.0), 0.0).ravel()[:, None]
        sold = negotiation.Fills(rnd["sold"].hours * used, rnd["sold"].value * used)
        e, k = negotiation.revise(self.ask_exp.ravel(), rnd["floor"].ravel(), self.ask_con.ravel(), rnd["ask_h"], sold,
                                  rnd["urgency"].ravel(), negotiation.SELL, self.rules)
        pts = rnd["ask_h"].shape[1]
        got = negotiation.Fills(rnd["got"].hours.reshape(-1, pts), rnd["got"].value.reshape(-1, pts))
        be, bk = negotiation.revise(self.bid_exp.ravel(), rnd["cap"].ravel(), self.bid_con.ravel(), rnd["bid_h"].reshape(-1, pts),
                                    got, np.repeat(rnd["buyer_urgency"].ravel(), c.NW), negotiation.BUY, self.rules)
        drift = 1 + c.params["wages"]["price_link"] * dcpi
        self.ask_exp = e.reshape(self.ask_exp.shape) * drift[:, None]
        self.bid_exp = be.reshape(self.bid_exp.shape) * drift[:, None, None]
        self.ask_con = k.reshape(self.ask_con.shape)
        self.bid_con = bk.reshape(self.bid_con.shape)

    # ------------------------------------------------------------ consumption
    def _needs_pp(self, pb, prov):
        """Basic and everyday needs per person (units, R,NP,G), what public services cover of them,
        and the cost per person of the rest. Public services count first (feature government)."""
        c = self.cfg
        per = c.living_standard[:, None, None] * c.class_mult[None, :, None]
        n1 = c.need_basic[None, None, :] * per
        n2 = c.need_everyday[None, None, :] * per
        p = np.broadcast_to(prov[:, None, :] if prov is not None else 0.0, n1.shape)
        p1 = np.minimum(p, n1)
        p2 = np.minimum(p - p1, n2)
        m1, m2 = n1 - p1, n2 - p2
        P = pb[:, None, :]
        return dict(n1=n1, n2=n2, p1=p1, p2=p2, m1=m1, m2=m2, c1=(n1 * P).sum(-1), c2=(n2 * P).sum(-1),
                    d1=(m1 * P).sum(-1), d2=(m2 * P).sum(-1))

    def _consume(self, budget: np.ndarray, pb: np.ndarray, prov: np.ndarray | None = None):
        """Tiered purchases. budget (R,NP) bn. prov (R,G): public services each person receives
        (units per person per week); they count toward needs before people shop (feature government).
        Each pop earns and spends together, with budgets spread (log-normal) around its average
        (feature population). All basic needs have the same
        priority; then everyday needs; whatever is left goes to luxury.
        Returns purchases (R,NP,G), tier fulfilment (R,NP,3), the provision used (R,NP,G),
        and each pop's average budget per person and needs, for indicators."""
        c = self.cfg
        nd = self._needs_pp(pb, prov)
        sig = self.spread[:, None]
        npk = self.N * K
        m = np.where(npk > 0, np.maximum(budget, 0) / np.maximum(npk, 1e-300), 0.0)        # per person
        d1, d2, c1, c2 = nd["d1"], nd["d2"], nd["c1"], nd["c2"]
        s1 = _spent_up_to(m, d1, sig)
        s12 = _spent_up_to(m, d1 + d2, sig)
        # comfort, then luxury (feature consumer-goods): the first comfort_multiple x the needs basket
        # above needs buys more ordinary goods; only what is left buys the luxury mix
        kc = c.comfort_multiple * (c1 + c2)
        s_cf = _spent_up_to(m, d1 + d2 + kc, sig) if c.comfort_multiple > 0 else s12
        s_lux = np.maximum(m - s_cf, 0)
        lux_fill = (_spent_up_to(m, d1 + d2 + c1 + c2, sig) - s12) / np.maximum(c1 + c2, 1e-300)
        f1 = npk * s1 / np.maximum(nd["d1"] * self.N * K, 1e-300)           # share of the rest of basic needs bought
        f2 = npk * (s12 - s1) / np.maximum(nd["d2"] * self.N * K, 1e-300)
        f1 = np.where(nd["d1"] > 0, f1, 1.0)
        f2 = np.where(nd["d2"] > 0, f2, 1.0)
        NK = (self.N * K)[:, :, None]
        q = nd["m1"] * NK * f1[:, :, None] + nd["m2"] * NK * f2[:, :, None]
        q += c.comfort[None, None, :] * (npk * (s_cf - s12))[:, :, None] / pb[:, None, :]
        q += c.luxury[None, None, :] * (npk * s_lux)[:, :, None] / pb[:, None, :]
        used = (nd["p1"] + nd["p2"]) * NK
        cc1, cc2 = np.maximum(nd["c1"], 1e-300), np.maximum(nd["c2"], 1e-300)
        tiers = np.stack([(nd["c1"] - nd["d1"] * (1 - f1)) / cc1,
                          np.where(nd["c2"] > 0, (nd["c2"] - nd["d2"] * (1 - f2)) / cc2, 1.0),
                          lux_fill], -1)
        tiers = np.where(self.N[:, :, None] > 0, tiers, 0.0)
        return q, tiers, used, dict(m=m, d1=d1, c1=c1)

    def _hardship(self, groups, fill_basic):
        """Share of people going without their basic needs, and with less than half of them,
        per pop (R,NP) (feature population). Going without: can't afford all their basic needs.
        A shortage in the shops (fill_basic, usually a few percent) cuts everyone's basic needs
        by that share; it counts towards 'less than half', not towards 'going without'."""
        fb = np.clip(fill_basic, 1e-9, 1.0)[:, None]
        sig = self.spread[:, None]
        m, d1, c1 = groups["m"], groups["d1"], groups["c1"]
        # a household's basic needs met: (c1 - d1 + min(budget, d1)) / c1 * fb
        without = _share_below(m, d1, sig)
        t2 = d1 - c1 * (1 - 0.5 / fb)
        severe = _share_below(m, np.maximum(t2, 0), sig)
        without = np.maximum(without, severe)
        return without, severe

    def _demography(self, without, severe, health_pp):
        """Births, aging and deaths for one week (feature population). without / severe: (R,NP) shares of
        people going without their basic needs / with less than half. health_pp: health care received per person (R,).
        Returns births, deaths, deaths from hardship (millions a year) and life expectancy."""
        c = self.cfg
        pp = c.params["people"]
        wk = 7 / 365.25
        age, N = self.age, self.N
        mild = np.clip(without - severe, 0, 1)
        mult = 1 + (pp["hardship_mortality"] - 1) * mild           # (R,NP)
        fam = pp["famine_deaths_per_year"] * severe
        sev = severe
        if self.demo is None:
            # 2026: death rates by age from life expectancy, scaled so the deaths match today's
            # death rate with today's hardship included; births match today's birth rate.
            sh, le = c.age_shares, c.life_expectancy
            d_old = 1 / np.maximum(0.375 * le - 10.6, 8.0)
            young = np.maximum(c.death_rate - sh[:, 2] * d_old, 2e-4)
            d_work = young / (0.5 * sh[:, 0] + sh[:, 1])
            base = np.stack([0.5 * d_work, d_work, d_old], 1)
            hard = (age * base[:, None, :] * mult[:, :, None]).sum((1, 2))
            famine = (age * fam[:, :, None]).sum((1, 2))
            target = c.death_rate * N.sum(1)
            scale = np.maximum(target - famine, 0.1 * target) / np.maximum(hard, 1e-300)
            rates = base * scale[:, None]
            plain = (age * rates[:, None, :]).sum((1, 2))
            self.demo = dict(rates=rates, hard0=(scale * hard + famine) / np.maximum(plain, 1e-300),
                             births=c.birth_rate * N.sum(1) / np.maximum((age[:, :, 1] * (1 - pp["famine_birth_cut"] * sev)).sum(1), 1e-300),
                             health0=np.maximum(health_pp, 1e-300))
        d = self.demo
        hm = np.clip((np.maximum(health_pp, 1e-300) / d["health0"]) ** -pp["health_care_effect"], 0.5, 2.0)
        rate = d["rates"][:, None, :] * hm[:, None, None] * mult[:, :, None] + fam[:, :, None]   # per year
        dead = age * rate * wk
        expected = (age * d["rates"][:, None, :]).sum((1, 2)) * hm * d["hard0"] * wk          # at 2026's hardship
        hard_deaths = np.maximum(dead.sum((1, 2)) - expected, 0)
        births = d["births"][:, None] * age[:, :, 1] * (1 - pp["famine_birth_cut"] * sev) * wk
        to_w = age[:, :, 0] / pp["years_as_child"] * wk
        to_o = age[:, :, 1] / pp["years_working"] * wk
        self.age = np.maximum(age + np.stack([births - to_w, to_w - to_o, to_o], -1) - dead, 0)
        self.N = self.age.sum(-1)
        W = self.age[:, :, 1]
        self.part = np.where(self.N > 0, self.lfp[:, None] * W / np.maximum(self.N, 1e-300), self.part)
        self.pop_peak = np.maximum(self.pop_peak, self.N.sum(1))
        # life expectancy from this week's death rates by age (region averages)
        ra = (age * rate).sum(1) / np.maximum(age.sum(1), 1e-300)
        dc, dw, do = (np.maximum(ra[:, i], 1e-9) for i in range(3))
        s20 = np.exp(-20 * dc)
        s65 = s20 * np.exp(-45 * dw)
        le = (1 - s20) / dc + s20 * (1 - np.exp(-45 * dw)) / dw + s65 / do
        # three age groups give only a rough life expectancy: report today's figure plus the
        # change since the first week
        if "le0" not in d:
            d["le0"] = le.copy()
        le = c.life_expectancy + le - d["le0"]
        return dict(births=births.sum(1) / wk, deaths=dead.sum((1, 2)) / wk, hardship=hard_deaths / wk, life_expectancy=le)

    def _calibrate_spread(self, budget, pb, prov):
        """Set each region's income spread so the share of people going without their basic needs
        in 2026 matches today's undernourishment (feature going-without)."""
        c = self.cfg
        nd = self._needs_pp(pb, prov)
        m = np.where(self.N > 0, np.maximum(budget, 0) / np.maximum(self.N * K, 1e-300), 0.0)
        d1 = nd["d1"]
        lo, hi = np.full(c.R, 0.02), np.full(c.R, 2.5)
        tot = self.N.sum(1)
        for _ in range(40):
            mid = (lo + hi) / 2
            share = (self.N * _share_below(m, d1, mid[:, None])).sum(1) / np.maximum(tot, 1e-300)
            below = share < c.undernourished
            lo = np.where(below, mid, lo)
            hi = np.where(below, hi, mid)
        self.spread = (lo + hi) / 2

    # ---------------------------------------------------------------- markets
    def _rd_work(self, credits, prices):
        """Work research buys (units, R x NW) with `credits` (R,): research work for the 2026 share
        that paid researchers and research agents, support work for the rest (feature researchers)."""
        c = self.cfg
        s = self.rd_res_share
        rd_w = np.zeros((c.R, c.NW))
        rd_w[:, c.rd_work] = credits * s / prices[:, c.WG[c.rd_work]]
        rd_w[:, c.rd_support] += credits * (1 - s) / prices[:, c.WG[c.rd_support]]
        return rd_w

    def _employment_discount(self):
        """Fraction discounted for decisions only, by supplier region × work region."""
        c = self.cfg
        rates = c.params["economic_friction"]
        foreign = ~np.eye(c.R, dtype=bool)
        return np.asarray(rates["regional"])[:, None] + foreign * rates["home_bias"]

    def _place_machines(self, D, pb, pol, active_agents=None, active_robots=None):
        """Where agents and robots are in service this week (feature worker-pops): decided once per
        week against D (R, NW), the work this week's plans need, from last week's placement and the
        switching rule; every labor pass of the week uses this placement."""
        c = self.cfg
        R = c.R
        wage = self.preg[:, c.WG]
        prod = c.prod_w
        Mi = np.where(c.mental)[0]
        Pi = np.where(~c.mental)[0]
        nm = len(Mi)
        # agents: owned by a region and carrying its agent technology; each owner's agents
        # work wherever in the world, and on whichever mental work, they value most after friction and the
        # work region's tax (features research, government, worker-pops). Arrays: owner x work region x mental work.
        avail = (self.agents if active_agents is None else active_agents) * self.compute_fill
        cost_a = self.ca * self.pg[c.gi["compute"]] + self.ea * pb[:, c.gi["energy"]]   # per owner
        ta = pol["automation_tax.agents"]                                                 # by work region
        v = self.qa[:, None, None] * (prod[:, Mi] * wage[:, Mi])[None, :, :]   # gross value of one agent
        v_net = v * (1.0 - ta[None, :, None])                     # after work-region tax
        # Settlement in _labor uses undiscounted work and wages.
        v_net *= (1.0 - self._employment_discount()[:, :, None])
        per = self.qa[:, None, None] * prod[None, :, Mi] * K      # work units one agent does
        # Machines switch gradually: each week the share that moves is min(s x relative gain, cap).
        # Machines work up to the phi x work limit.
        sens, cap = c.params["switching"]["sensitivity"], c.params["switching"]["max_share"]
        lim = self.phi_w[:, None, Mi] * D[None, :, Mi]           # work an owner's agents may take
        prof = v_net > cost_a[:, None, None]
        mrg = v_net / np.maximum(cost_a, 1e-12)[:, None, None] - 1   # an agent's margin at each placement
        order = np.argsort(-(v_net - cost_a[:, None, None]).ravel(), kind="stable")
        used = np.zeros((R, nm))
        dep_oj = np.zeros((R, R, nm))
        pool = avail.copy()             # agents looking for a placement this week
        moved = np.zeros((R, R, nm))
        if self.dep_prev is not None:
            # in service: where they worked last week (fewer if the fleet shrank)
            prev = self.dep_prev.sum((1, 2))
            stay = self.dep_prev * np.where(prev > avail, avail / np.maximum(prev, 1e-300), 1.0)[:, None, None]
            prev_avail = avail if self.avail_prev is None else self.avail_prev
            new_a = np.maximum(avail - prev_avail, 0.0)
            idle = np.maximum(avail - stay.sum((1, 2)) - new_a, 0.0)
            stay = stay * (1 - switch_share(-mrg, sens, cap))         # unprofitable placements: some leave service
            # agents keep their placement while the work is there, best-earning placements first
            for idx in order:
                o, jm = divmod(int(idx), R * nm)
                j, m = divmod(jm, nm)
                if stay[o, j, m] <= 0:
                    continue
                room = max(lim[o, j, m] - used[j, m], 0.0)
                take = min(stay[o, j, m], room / per[o, j, m])
                dep_oj[o, j, m] = take
                used[j, m] += take * per[o, j, m]
            displaced = (stay - dep_oj).sum((1, 2))          # their work is gone: they look elsewhere
            # moving: the best placement an owner can still get, against each current one
            room_now = np.maximum(lim - used[None, :, :], 0.0)
            better = np.where(prof & (room_now > 1e-12), v_net, 0.0).max((1, 2))
            gain = np.where(v_net > 0, better[:, None, None] / np.maximum(v_net, 1e-300) - 1, 0.0)
            moved = dep_oj * switch_share(gain, sens, cap)
            dep_oj = dep_oj - moved
            used -= (moved * per).sum(0)
            # idle agents enter service at the margin of the best placement they can get, without
            # the weekly cap: otherwise agents at work leave low-paying regions for openings the
            # idle ones could fill. Newly added agents enter the pool directly
            enter = switch_share(better / np.maximum(cost_a, 1e-12) - 1, sens) * idle
            pool = displaced + moved.sum((1, 2)) + enter + new_a
        rem = pool.copy()
        marg = 0.0
        for idx in order:
            o, jm = divmod(int(idx), R * nm)
            j, m = divmod(jm, nm)
            if not prof[o, j, m]:
                break
            if rem[o] <= 0:
                continue
            room = max(lim[o, j, m] - used[j, m], 0.0)
            take = min(room / per[o, j, m], rem[o])
            dep_oj[o, j, m] += take
            used[j, m] += take * per[o, j, m]
            rem[o] -= take
            if rem[o] <= 1e-12 and take * per[o, j, m] < room - 1e-12 and marg == 0.0:
                marg = float(v_net[o, j, m])
        # movers that found no better room go back where they were, while the work is still there
        mv = moved.sum((1, 2))
        back_share = np.where(mv > 0, np.minimum(rem, mv) / np.maximum(mv, 1e-300), 0.0)
        back = moved * back_share[:, None, None]
        for o in np.nonzero(back_share > 0)[0]:
            for j, m in zip(*np.nonzero(back[o] > 0)):
                room = max(lim[o, j, m] - used[j, m], 0.0)
                take = min(back[o, j, m], room / per[o, j, m])
                dep_oj[o, j, m] += take
                used[j, m] += take * per[o, j, m]
        # robots: regional, on the physical work that pays best (owners count automation_tax.robots
        # in deployment and returns, feature government)
        avail_r = (self.robots if active_robots is None else active_robots) * self.compute_fill
        tr = pol["automation_tax.robots"]
        vr = self.qr[:, None] * prod[:, Pi] * wage[:, Pi]
        vr_net = vr * (1.0 - tr[:, None])
        cost_r = self.cr * self.pg[c.gi["compute"]] + self.er * pb[:, c.gi["energy"]] + self.mr * pb[:, c.gi["machines"]]
        capR = self.phi_w[:, Pi] * D[:, Pi] / (self.qr[:, None] * prod[:, Pi] * K)   # robots the work has room for
        mr_ = vr_net / np.maximum(cost_r, 1e-12)[:, None] - 1                       # a robot's margin at each work
        # robots in service stay on their current physical work while room is there, and switch
        # gradually to better-paid physical work (same rule as agents, feature worker-pops)
        rows = np.arange(R)
        porder = np.argsort(-vr_net, axis=1, kind="stable").T
        if self.rob_dep_prev is not None:
            prev_r = self.rob_dep_prev.sum(1)
            stay_r = self.rob_dep_prev * np.where(prev_r > avail_r, avail_r / np.maximum(prev_r, 1e-300), 1.0)[:, None]
            idle_r = np.maximum(avail_r - stay_r.sum(1), 0.0)
            stay_r = stay_r * (1 - switch_share(-mr_, sens, cap))        # unprofitable work: some leave service
            depR = np.minimum(stay_r, capR)
            displaced_r = (stay_r - depR).sum(1)                         # their work is gone: look elsewhere
            room_p = np.maximum(capR - depR, 0.0)
            better_r = np.where((room_p > 1e-12) & (mr_ > 0), vr_net, 0.0).max(1)
            gain_r = np.where(vr_net > 0, better_r[:, None] / np.maximum(vr_net, 1e-300) - 1, 0.0)
            moved_r = depR * switch_share(gain_r, sens, cap)
            depR = depR - moved_r
            room_p = np.maximum(capR - depR, 0.0)
            open_p = (room_p > 1e-12) & (mr_ > 0)
            m_star = np.where(open_p, mr_, 0.0).max(1)
            enter = switch_share(m_star, sens, cap) * idle_r
            rem_r = displaced_r + moved_r.sum(1) + enter
            for p in porder:
                add = np.where(open_p[rows, p], np.minimum(rem_r, room_p[rows, p]), 0.0)
                depR[rows, p] += add
                room_p[rows, p] -= add
                rem_r = rem_r - add
            mv_r = moved_r.sum(1)
            back_s = np.where(mv_r > 0, np.minimum(rem_r, mv_r) / np.maximum(mv_r, 1e-300), 0.0)
            depR += np.minimum(moved_r * back_s[:, None], room_p)
        else:
            on = avail_r.copy() if self.rob_on is None else np.minimum(self.rob_on, avail_r)
            depR = np.zeros_like(capR)
            left = on.copy()
            for p in porder:
                depR[rows, p] = np.minimum(left, capR[rows, p])
                left = left - depR[rows, p]
            room_p = np.maximum(capR - depR, 0.0)
            depR = depR * (1 - switch_share(-mr_, sens, cap))        # unprofitable work: some leave service
            open_p = (room_p > 1e-12) & (mr_ > 0)
            m_star = np.where(open_p, mr_, 0.0).max(1)
            enter = switch_share(m_star, sens, cap) * np.maximum(avail_r - on, 0)
            for p in porder:
                add = np.where(open_p[rows, p], np.minimum(enter, room_p[rows, p]), 0.0)
                depR[rows, p] += add
                enter = enter - add
        return dict(dep_oj=dep_oj, depR=depR, marg=marg, avail=avail, avail_r=avail_r, cost_a=cost_a, ta=ta,
                    v_net=v_net, per=per, prof=prof, order=order, tr=tr, vr_net=vr_net, cost_r=cost_r, mr_=mr_)

    def _labor(self, Q, A, rd_w, pb, pol, pl, H):
        """Who does the work (feature worker-pops) at output Q. rd_w (R, NW): work research buys.
        pl: this week's machine placement (_place_machines). H (R, NW): work humans agreed to do. Mental work: placed agents, then local
        humans; physical work: placed robots, then local humans. Machines do at most phi x the work;
        when the work is less, the extra machines idle in service. Returns arrays per region and kind of work (R, NW)."""
        c = self.cfg
        R = c.R
        wage = self.preg[:, c.WG]                                 # per unit of work (R, NW)
        prod = c.prod_w                                           # output per worker (R, NW)
        D_lines = self._work_demand(Q, A)
        D = D_lines + rd_w
        Mi = np.where(c.mental)[0]
        Pi = np.where(~c.mental)[0]
        nm = len(Mi)
        dep_oj, per, v_net, prof, ta = pl["dep_oj"], pl["per"], pl["v_net"], pl["prof"], pl["ta"]
        # agents: the work they can do at this output, best-earning placements first
        lim = self.phi_w[:, None, Mi] * D[None, :, Mi]
        used = np.zeros((R, nm))
        work_oj = np.zeros((R, R, nm))
        for idx in pl["order"]:
            o, jm = divmod(int(idx), R * nm)
            j, m = divmod(jm, nm)
            if dep_oj[o, j, m] <= 0:
                continue
            take = min(dep_oj[o, j, m] * per[o, j, m], max(lim[o, j, m] - used[j, m], 0.0))
            work_oj[o, j, m] = take
            used[j, m] += take
        placed_a = (dep_oj * per).sum(0)                          # work the placed agents could do (R, nm)
        phi_a = np.where(dep_oj > 0, self.phi_w[:, None, Mi], 0.0).max(0)
        dep = dep_oj.sum((0, 2))
        earn_oj = work_oj * wage[None, :, Mi]
        agent_rev_owner = earn_oj.sum((1, 2))                               # gross earnings of each owner's agents
        agent_rev_net_owner = (earn_oj * (1.0 - ta[None, :, None])).sum((1, 2))   # after work-region tax, paid to owner
        agent_tax_work = earn_oj.sum((0, 2)) * ta                           # tax collected by each work region
        # room for more agents: profitable work nobody does, minus idle agents
        work_avail = np.where(prof, lim, 0.0).max(0)
        unfilled = np.maximum(work_avail - used, 0).sum()
        idle_a = max(pl["avail"].sum() - dep_oj.sum(), 0.0)
        room_ratio = unfilled / max(used.sum(), 1e-12) - idle_a / max(pl["avail"].sum(), 1e-12)
        best_v = np.where(prof, v_net, 0.0).max((1, 2))
        # robots: the placed ones work up to the room at this output
        unit_r = self.qr[:, None] * prod[:, Pi] * K
        capR = self.phi_w[:, Pi] * D[:, Pi] / unit_r
        depR = pl["depR"]
        workR = np.minimum(depR, capR)
        M = np.zeros((R, c.NW))                                   # work done by machines
        M[:, Mi] = used
        M[:, Pi] = workR * unit_r
        Mp = np.zeros((R, c.NW))                                  # work the placed machines could do
        Mp[:, Mi] = placed_a
        Mp[:, Pi] = depR * unit_r
        phi_m = np.zeros((R, c.NW))
        phi_m[:, Mi] = phi_a
        phi_m[:, Pi] = np.where(depR > 0, self.phi_w[:, Pi], 0.0)
        mr_, cost_r, avail_r = pl["mr_"], pl["cost_r"], pl["avail_r"]
        vr_net = pl["vr_net"]
        best_r = np.where(c.phi_cap[Pi] > 0, vr_net, 0.0).max(1)
        # the next robot bought: the best work with room left; with no room it would sit idle and earn nothing
        open_w = (capR - depR > 1e-9) & (mr_ > 0)
        next_r = np.where(open_w, vr_net, 0.0).max(1)
        capR = np.where(mr_ > 0, capR, 0.0)                         # robots that could work profitably
        room_r = np.where(best_r > cost_r, (capR.sum(1) - avail_r) / np.maximum(avail_r, 1e-9), -1.0)
        rob_marg = best_r * np.clip(room_r / 0.10, 0.0, 1.0)
        # humans fill the rest
        emp = np.clip(D - M, 0, H)
        f = np.where(D > 0, (M + emp) / np.maximum(D, 1e-12), 1.0)
        # the most work the placed machines and all humans can do together: machines do at most phi of it
        most = np.minimum(Mp + H, np.where(phi_m < 1 - 1e-9, H / np.maximum(1 - phi_m, 1e-9), np.inf))
        f_lim = np.where(D > 0, np.minimum(most / np.maximum(D, 1e-12), 1.0), 1.0)
        return dict(D=D, D_lines=D_lines, M=M, H=H, emp=emp, f=np.minimum(f, 1), f_lim=f_lim,
                    A_units=M[:, Mi].sum(1), R_units=M[:, Pi].sum(1),
                    agents_dep=dep, robots_dep=depR.sum(1), agent_marg=pl["marg"], cost_a=pl["cost_a"],
                    agent_room=room_ratio, agent_best_v=best_v, agent_rev_owner=agent_rev_owner,
                    agent_rev_net_owner=agent_rev_net_owner, agent_tax_work=agent_tax_work,
                    robot_rev=(M[:, Pi] * wage[:, Pi]).sum(1),
                    rob_marg=rob_marg, rob_best=best_r, rob_next=next_r, rob_target=capR.sum(1), cost_r=cost_r, dep_oj=dep_oj,
                    # by role, counted where the owners live (Pops view): owner x mental / physical work
                    agent_earn_ow=earn_oj.sum(1), agent_tax_ow=(earn_oj * ta[None, :, None]).sum(1),
                    robots_dep_w=depR, robot_earn_w=M[:, Pi] * wage[:, Pi])

    def _track_demand(self, Q, D, S, productivity, mrel, mrel_ref):
        """Smoothed capacity each line's demand needs, and its trend (feature owner-investment).
        Two signals, the larger counts: (1) unmet demand: a line faces its output scaled by demand /
        supply of its good (the region's own market for regional goods, the world market in proportion
        to its output for global goods); (2) demand held back by high prices: the utilization owners
        would choose at this margin (the supply curve, without the 100% ceiling)."""
        c = self.cfg
        ip = c.params["investment"]
        pp = c.params["production"]
        g = c.line_output
        glob = c.is_global[g]
        Dt, St = D.sum(0), S.sum(0)
        ratio_w = np.where(St[g] > 0, Dt[g] / np.maximum(St[g], 1e-12), 1.0)
        ratio_r = np.where(S[:, g] > 0, D[:, g] / np.maximum(S[:, g], 1e-12), 1.0)
        ratio = np.clip(np.where(glob[None, :], ratio_w[None, :], ratio_r), 0.0, ip["demand_ratio_max"])
        need = Q * ratio / np.maximum(productivity, 1e-12)
        u_star = np.clip(pp["calibration_utilization"] + pp["supply_slope"] * (mrel - mrel_ref), 0.0, ip["expand_max"])
        need = np.maximum(need, self.cap[:, c.line_building] * self.mix * u_star)
        if self.need_s is None:
            self.need_s = need.copy()
            self.trend_s = np.zeros_like(need)
            return
        new = self.need_s + ip["demand_smoothing"] * (need - self.need_s)
        growth = np.where(self.need_s > 1e-12, new / np.maximum(self.need_s, 1e-12) - 1.0, 0.0)
        self.trend_s = np.clip(self.trend_s + ip["trend_smoothing"] * (growth - self.trend_s),
                               -ip["trend_max"], ip["trend_max"])
        self.need_s = new

    def _invest_plan(self, rest, maint_val, roi, pb):
        """Owners' investment by target stock (feature owner-investment). rest: money after R&D (R,).
        Maintenance first; then each option's gap to its target, funded best smoothed return
        first while it earns at least its normal return. Returns (cp_val (R, B), rb_val (R,), plan)."""
        c = self.cfg
        ip = c.params["investment"]
        R, B, L = c.R, c.B, c.L
        gcp, grb = c.gi["construction_points"], c.gi["robot_bodies"]
        lb = np.asarray(c.line_building)
        # capacity the demand needs, per building type (with expected growth)
        need_now = np.zeros((R, B))
        need_ahead = np.zeros((R, B))
        if self.need_s is not None:
            grow = np.maximum(1.0 + self.trend_s * ip["planning_horizon"], 0.0)
            for b in range(B):
                ls = lb == b
                need_now[:, b] = self.need_s[:, ls].sum(1)
                need_ahead[:, b] = (self.need_s[:, ls] * grow[:, ls]).sum(1)
        else:
            need_now = self.cap.copy()
            need_ahead = self.cap.copy()
        if self.normal_use is None:     # "full" = as full as in 2026
            self.normal_use = np.where(self.cap > 0, need_now / np.maximum(self.cap, 1e-12), 1.0)
            self.normal_use = np.where(self.normal_use > 1e-9, self.normal_use, 1.0)
        target = np.zeros((R, B + 1))
        stock = np.zeros((R, B + 1))
        target[:, :B] = need_ahead / self.normal_use / c.unit_capacity[None, :]
        stock[:, :B] = self.buildings + self.build_progress
        rob_target = self.rob_target if self.rob_target is not None else self.robots
        target[:, B] = rob_target
        if c.stock_on and c.warehouse_b is not None:
            # warehouses make nothing: enough for commercial storage at its target fill (feature stockpiling)
            wb = c.warehouse_b
            st = self._storage()
            need_cap = self._comm_used() / c.stock["warehouse_target_fill"] - st["onsite"]
            target[:, wb] = np.maximum(need_cap, 0.0) / c.storage_per_building[wb]
        stock[:, B] = self.robots
        gap = np.maximum(target - stock, 0.0)
        close = ip["gap_close_per_week"]
        want = np.zeros((R, B + 1))
        want[:, :B] = close * gap[:, :B] * c.unit_build_cost[None, :] * pb[:, [gcp]]
        bodies = c.tech["robots"]["retire_rate"] * self.robots + close * gap[:, B]
        if c.stock_on:
            # robots live in commercial storage (feature stockpiling): owners buy only what fits in the
            # free room, plus the place of the robots wearing out
            head = np.maximum(self._storage()["comm"] - self._comm_used(), 0.0) / (c.robot_space * K)
            bodies = np.minimum(bodies, head + c.tech["robots"]["retire_rate"] * self.robots)
        want[:, B] = bodies * self.body_cost * K * pb[:, grb]
        # hurdle: full at or above the normal return, fading to nothing hurdle_band below it
        ok = np.isfinite(roi)
        hurdle = self.roi0
        scale = np.where(ok, np.clip((np.nan_to_num(roi) - np.nan_to_num(hurdle)) / ip["hurdle_band"] + 1.0, 0.0, 1.0), 0.0)
        wh = c.warehouse_b if (c.stock_on and c.warehouse_b is not None) else None
        if wh is not None:
            scale[:, wh] = 1.0          # storage is built as needed, whatever other options return
        want = want * scale
        mtot = maint_val.sum(1)
        cp_val = np.zeros((R, B))
        rb_val = np.zeros(R)
        funded = np.zeros((R, B + 1))
        ideal = np.zeros((R, B + 1))
        alloc = np.zeros((R, B + 1)) if self.alloc_s is None else self.alloc_s.copy()
        shift = ip["shift_per_week"]
        money = np.maximum(rest - mtot, 0.0)
        # storage first, like maintenance: the warehouses commercial storage needs, before the ranking
        wh_f = np.zeros(R)
        if wh is not None:
            wh_f = np.where(rest >= mtot, np.minimum(want[:, wh], money), 0.0)
            want_wh = want[:, wh].copy()
            want[:, wh] = 0.0
        avail = money - wh_f
        for r in range(R):
            if rest[r] <= 0:
                continue
            if mtot[r] > 0 and rest[r] < mtot[r]:
                cp_val[r] = maint_val[r] * (rest[r] / mtot[r])
                continue
            order = np.argsort(-np.where(ok[r], roi[r], -np.inf), kind="stable")
            # this week's ideal: best return first until the money runs out
            left = avail[r]
            for o in order:
                if left <= 0:
                    break
                ideal[r, o] = min(want[r, o], left)
                left -= ideal[r, o]
            # inertia: the split of the money moves only part of the way to the ideal each week
            # (projects under way carry on), so a small change in returns can't switch it all at once
            share = ideal[r] / avail[r] if avail[r] > 0 else np.zeros(B + 1)
            if avail[r] > 0:
                alloc[r] = share if self.alloc_s is None else alloc[r] + shift * (share - alloc[r])
            funded[r] = np.minimum(want[r], avail[r] * alloc[r])
            # money an option can't use this week goes to the best returns that still want more
            left = avail[r] - funded[r].sum()
            for o in order:
                if left <= 1e-12:
                    break
                f = min(want[r, o] - funded[r, o], left)
                if f > 0:
                    funded[r, o] += f
                    left -= f
            if wh is not None:
                funded[r, wh] = wh_f[r]
            cp_val[r] = maint_val[r] + funded[r, :B]
            rb_val[r] = funded[r, B]
        self.alloc_s = alloc
        if wh is not None:
            want[:, wh] = want_wh
        plan = dict(rest=rest.copy(), maintenance=np.minimum(mtot, np.maximum(rest, 0)), budget=money,
                    want=want, funded=funded, ideal=ideal, alloc=alloc.copy(), target=target, stock=stock, gap=gap,
                    roi=np.where(ok, roi, np.nan), hurdle=hurdle.copy(),
                    unspent=np.maximum(money - funded.sum(1), 0.0))
        return cp_val, rb_val, plan

    def _upkeep(self, lab, active_agents=None):
        """Machines' running needs (R, G): every agent, idle ones too (owners keep them as a reserve
        and pay for it), and only robots in service. A funding trial may temporarily switch off
        unaffordable machines (feature owner-spending)."""
        c = self.cfg
        a = self.agents if active_agents is None else active_agents
        rb = lab["robots_dep"]
        q = np.zeros((c.R, c.G))
        q[:, c.gi["compute"]] = (a * self.ca + rb * self.cr) * K
        q[:, c.gi["energy"]] = (a * self.ea + rb * self.er) * K
        q[:, c.gi["machines"]] = rb * self.mr * K
        return q

    def _work_demand(self, Q, A):
        """Work each region's lines need (R, NW), summed line by line per work."""
        return np.stack([(Q * A[:, :, g]).sum(1) for g in self.cfg.WG], 1)

    def _clear(self, Q, A, fixed, upkeep, stk=None):
        """Match supply and demand. Producers and machine upkeep get their inputs first (Fin);
        households, government and investment share what is left (F). SR = share sold.
        Din (returned) includes the upkeep. stk: owners' stocks (feature stockpiling); what they sell
        from them (rel, returned) is part of S."""
        c = self.cfg
        Din = (Q[:, :, None] * A).sum(1)
        Din[:, c.is_labor] = 0
        Din = Din + upkeep
        D = fixed + Din
        S = np.zeros_like(D)
        for l in range(c.L):
            S[:, c.line_output[l]] += Q[:, l]
        rel = np.zeros_like(D)
        if stk is not None:
            rel = self._release(D, Din, S, stk)
            S = S + rel
        F = np.ones_like(D)
        Fin = np.ones_like(D)
        SR = np.ones_like(D)
        g = c.is_global
        Dt, St, Dit = D[:, g].sum(0), S[:, g].sum(0), Din[:, g].sum(0)
        Fin[:, g] = np.where(Dit > 0, np.minimum(1, St / np.maximum(Dit, 1e-12)), 1)
        rest = np.maximum(St - Dit, 0)
        Ft = fixed[:, g].sum(0)
        F[:, g] = np.where(Ft > 0, np.minimum(1, rest / np.maximum(Ft, 1e-12)), 1)
        SR[:, g] = np.where(St > 0, np.minimum(1, Dt / np.maximum(St, 1e-12)), 1)
        rg = ~g & ~c.is_labor
        Fin[:, rg] = np.where(Din[:, rg] > 0, np.minimum(1, S[:, rg] / np.maximum(Din[:, rg], 1e-12)), 1)
        rest_r = np.maximum(S[:, rg] - Din[:, rg], 0)
        F[:, rg] = np.where(fixed[:, rg] > 0, np.minimum(1, rest_r / np.maximum(fixed[:, rg], 1e-12)), 1)
        SR[:, rg] = np.where(S[:, rg] > 0, np.minimum(1, D[:, rg] / np.maximum(S[:, rg], 1e-12)), 1)
        return D, Din, S, F, SR, Fin, rel

    # ------------------------------------------------------------ calibration
    def _calibrate(self):
        c = self.cfg
        P = c.params
        R, G, L = c.R, c.G, c.L
        pol = self.levers.resolved()
        NP, NW, WI = c.NP, c.NW, c.WI
        pb = np.ones((R, G))
        H = self.capacity() * self.offered
        W = H / (c.prod_w * K)                 # full-time people at work
        # Machines' work, first guess: agents and robots spread over their kinds of work by the
        # pops' shares. Agents are placed properly from the second pass; robots stay as here.
        Mi, Pi = np.where(c.mental)[0], np.where(~c.mental)[0]
        sh = c.worker_share
        Mw = np.zeros((R, NW))
        shM = sh[:, Mi] * (c.phi_cap[Mi] > 0)[None, :]
        Mw[:, Mi] = (self.agents * self.qa)[:, None] * c.prod_w[:, Mi] * K * shM / np.maximum(shM.sum(1, keepdims=True), 1e-300)
        shP = sh[:, Pi] * (c.phi_cap[Pi] > 0)[None, :]      # never on human-only work (feature human-only-work)
        Mw[:, Pi] = (self.robots * self.qr)[:, None] * c.prod_w[:, Pi] * K * shP / np.maximum(shP.sum(1, keepdims=True), 1e-300)
        hh = P["households"]
        ci = hh["owner_consumption"] + hh["owner_investment"]
        # Owner income is pinned to a share of wages (capital share of value added);
        # without this the calibration has a whole family of solutions.
        profit_target = P["production"]["owner_income_to_wages"] * H.sum(1)
        profit = profit_target.copy()
        gc, ge, gmach = c.gi["compute"], c.gi["energy"], c.gi["machines"]
        gcp, grb = c.gi["construction_points"], c.gi["robot_bodies"]
        x = np.zeros((R, L))
        lam = np.ones(R)
        glob_lines = [l for l in range(L) if c.is_global[c.line_output[l]]]
        for it in range(600):
            share = c.prod_share * lam[None, :]
            share /= np.maximum(share.sum(1, keepdims=True), 1e-12)
            A = self._coefs()
            # incomes
            aw = H.sum(1) / (W.sum(1) * K)
            t_w = np.stack([pol[f"income_tax.{p}"] for p in c.worker_pops], 1)
            t_c = pol["income_tax.capitalists"]
            ben_p = np.zeros((R, NP))
            ben_p[:, WI] = pol["unemployment_benefit"][:, None] * aw[:, None] * (self.capacity() - H) / c.prod_w
            ben = ben_p.sum(1)
            net = np.zeros((R, NP))
            net[:, WI] = H * (1 - t_w) + ben_p[:, WI]
            net[:, CAP] = profit_target * (1 - t_c)
            rev = (H * t_w).sum(1) + t_c * profit_target
            budget = net.copy()
            budget[:, CAP] = np.maximum(net[:, CAP], 0) * hh["owner_consumption"] / ci
            invest = np.maximum(net[:, CAP], 0) * hh["owner_investment"] / ci
            # government (before households: its services are delivered to people)
            rd_g = pol["rd_funding"] * rev
            pub = pol["public_spending"] * np.maximum(rev - ben - rd_g, 0)
            prov = self._provision_pp(0.6 * pub, 0.4 * pub)
            # the income spread (feature population)
            self.inc_s = net.copy()
            self._calibrate_spread(budget, pb, prov)
            q, _, _, _ = self._consume(budget, pb, prov)
            f = q.sum(1)
            f[:, c.gi["services"]] += 0.6 * pub
            f[:, c.gi["health_care"]] += 0.4 * pub
            # 2026 research spending is R&D data as a share of GDP (feature researchers). Its work part
            # pays the research work done by researchers and agents first; the rest buys support
            # work (technicians, staff). Owners pay what the government doesn't.
            kshare = P["investment"]["rd_work_share"]
            gdp = q.sum((1, 2)) + pub + invest + rd_g
            res_work = H[:, c.rd_work] + Mw[:, c.rd_work]
            rd = np.maximum(c.rd_gdp_share * gdp, res_work / kshare)
            ip = P["investment"]
            self.rd_share0 = np.clip((rd - rd_g) / np.maximum(invest, 1e-12), ip["rd_min"], ip["rd_max"])
            rd = rd_g + self.rd_share0 * invest
            self.rd_res_share = np.minimum(res_work / np.maximum(rd * kshare, 1e-12), 1.0)
            rest = invest * (1 - self.rd_share0)
            rob_rep = self.robots * c.tech["robots"]["retire_rate"] * self.body_cost * K
            f[:, grb] += rob_rep
            f[:, gcp] += np.maximum(rest - rob_rep, 0)
            rd_w = self._rd_work(rd * kshare, pb)
            f[:, gc] += rd * (1 - kshare)
            # upkeep of automated pops
            f[:, gc] += (self.agents * self.ca + self.robots * self.cr) * K
            f[:, ge] += (self.agents * self.ea + self.robots * self.er) * K
            f[:, gmach] += self.robots * self.mr * K
            # gross output (one producing line per good)
            for _ in range(100):
                dem = f + np.einsum("rl,rlg->rg", x, A * (~c.is_labor))
                xn = np.zeros_like(x)
                for l in range(L):
                    g = c.line_output[l]
                    if c.is_global[g]:
                        xn[:, l] = dem[:, g].sum() * share[g]
                    else:
                        xn[:, l] = dem[:, g]
                if np.abs(xn - x).max() < 1e-9:
                    x = xn
                    break
                x = xn
            D_lines = self._work_demand(x, A)
            if it > 0:
                # all agents, best-paid work first (2026: wages = output per worker)
                pm = c.prod_w[:, Mi]
                capA = self.phi_w[:, Mi] * (D_lines + rd_w)[:, Mi] / (self.qa[:, None] * pm * K)
                dep = np.zeros_like(capA)
                rem = self.agents.sum()
                for jm in np.argsort(-pm.ravel(), kind="stable"):
                    j, m = divmod(int(jm), len(Mi))
                    dep[j, m] = min(capA[j, m], rem)
                    rem -= dep[j, m]
                Mw[:, Mi] = dep * self.qa[:, None] * pm * K
            # balance trade: regions produce about as much global goods as they buy
            prod_g = x[:, glob_lines].sum(1)
            dem_g = dem[:, c.is_global].sum(1)
            lam = np.clip(lam * np.clip((dem_g / np.maximum(prod_g, 1e-9)) ** 0.3, 0.9, 1.1), 0.05, 20)
            target = np.maximum(H + Mw - rd_w, 1e-6)
            # works no production line uses (research) have nothing to scale
            rw = np.where(D_lines > 0, np.clip(np.sqrt(target / np.maximum(D_lines, 1e-9)), 0.8, 1.25), 1.0)
            self.sigma = np.clip(self.sigma * rw, 0.2, 5)
            nonlab_cost = (x[:, :, None] * A * (~c.is_labor)).sum((1, 2))
            upkeep = (self.agents * (self.ca + self.ea) + self.robots * (self.cr + self.er + self.mr)) * K
            new_profit = x.sum(1) - nonlab_cost - D_lines.sum(1) + Mw.sum(1) - upkeep
            if (abs(rw - 1).max() < 1e-6
                    and np.abs(dem_g / np.maximum(prod_g, 1e-9) - 1).max() < 1e-4):
                profit = new_profit
                break
            profit = new_profit
        self.calibration_iterations = it + 1
        self.trade_lambda = lam
        u0 = P["production"]["calibration_utilization"]
        for b in range(c.B):
            ls = [l for l in range(L) if c.line_building[l] == b]
            tot = x[:, ls].sum(1)
            self.cap[:, b] = tot / u0
            for l in ls:
                self.mix[:, l] = np.where(tot > 0, x[:, l] / np.maximum(tot, 1e-12), 1.0 / len(ls))
        self.util[:] = u0
        # steady-state balances and smoothed incomes
        s = c.savings
        net[:, CAP] = profit - t_c * np.maximum(profit, 0)
        self.inc_s = net.copy()
        self.M_pop = np.where(s[None, :] > 0, s[None, :] * net / hh["dissave_rate"], 0.0)
        self.M_pop[:, CAP] = 0
        self.M_cap = np.maximum(net[:, CAP], 0) * (1 - ci) / hh["owner_balance_draw"]
        # 2026 income per owner, real (feature owner-spending): owners' spending follows it with satiation
        self.own_y0 = np.maximum(net[:, CAP], 1e-12) / np.maximum(self.N[:, CAP] * K, 1e-300) / self._owner_cpi(pb)
        self.gov_rev_s = rev.copy()
        self.transfers_s = ben.copy()
        self.avg_wage = aw.copy()
        self.calib_profit = profit
        self.prov_pp = prov
        self.rob_marg = self.qr * np.where(c.phi_cap[Pi] > 0, c.prod_w[:, Pi], 0.0).max(1)
        if c.stock_on:
            self._calibrate_stocks(dem, q)

    def _calibrate_stocks(self, use, cons):
        """2026 stocks (feature stockpiling): init_weeks_comm weeks of each region's use held by owners,
        init_weeks_hh weeks of each pop's consumption in its pantry, and enough warehouses that
        commercial storage starts init_fill full after the other buildings' on-site storage."""
        c = self.cfg
        sp = c.stock
        self.use_s = np.where(c.stock_trade[None, :], use, 0.0)
        self.cons_s = np.where(c.pantry[None, None, :], cons, 0.0)
        self.house_share = None
        self.stock_comm = c.init_weeks_comm[None, :] * self.use_s
        self.stock_hh = c.init_weeks_hh[None, None, :] * self.cons_s
        if c.rb_good is not None:       # the robot fleet lives in commercial storage (feature stockpiling)
            self.stock_comm[:, c.rb_good] = self.robots * self.body_cost * K
        if c.warehouse_b is not None:
            wb = c.warehouse_b
            self.cap[:, wb] = 0.0
            onsite = self._storage(frozen=True)["comm"]
            need = self._comm_used() / float(sp.get("init_fill", 0.7)) - onsite
            n = np.ceil(np.maximum(need, 0.0) / c.storage_per_building[wb])      # whole warehouses: at most init_fill full
            self.cap[:, wb] = (n + 1e-9) * c.unit_capacity[wb]
        self._fit_pantries(frozen=True)

    def _fit_pantries(self, frozen: bool):
        """Scale pantries down to fit each pop's share of household storage (calibration, and again once
        houses become whole buildings)."""
        cap_pop = self._hh_cap_pop(self._storage(frozen=frozen)["hh"])
        held = self.stock_hh.sum(-1)
        self.stock_hh *= np.where(held > cap_pop, cap_pop / np.maximum(held, 1e-300), 1.0)[:, :, None]

    def _discretize_buildings(self):
        """Convert continuous capacity into discrete operational buildings and fractional build progress (feature buildings)."""
        c = self.cfg
        raw = np.maximum(self.cap, 0.0) / c.unit_capacity[None, :]
        self.buildings = np.floor(raw).astype(np.int64)
        self.build_progress = raw - self.buildings
        self.derelicts = np.zeros((c.R, c.B), dtype=np.int64)
        self.wear = np.zeros((c.R, c.B), dtype=float)
        self.repair_progress = np.zeros((c.R, c.B), dtype=float)
        self.derelict_decay = np.zeros((c.R, c.B), dtype=float)
        self.maint_fill = np.ones((c.R, c.B), dtype=float)
        cap_before = self.cap.copy()
        self.cap = self.buildings * c.unit_capacity[None, :]
        ratio = np.where(self.cap > 0, cap_before / np.maximum(self.cap, 1e-12), 1.0)
        self.util = np.clip(self.util * ratio[:, c.line_building], 0.01, 1.0)

    def _provision_pp(self, services, health_care):
        """Public services and health care delivered (bn units / week, per region) -> units per person."""
        c = self.cfg
        prov = np.zeros((c.R, c.G))
        per = 1 / np.maximum(self.N.sum(1) * K, 1e-12)
        prov[:, c.gi["services"]] = services * per
        prov[:, c.gi["health_care"]] = health_care * per
        return prov

    def _mark_start(self):
        c = self.cfg
        self.pay = self.preg[:, c.WG].copy()
        self.wage0 = self.preg[:, c.WG].copy()      # wage per unit of each work in 2026 (R, NW)
        pol = self.levers.resolved()
        t_w = np.stack([pol[f"income_tax.{p}"] for p in c.worker_pops], 1)
        self.premium0 = self.wage0 * c.prod_w * (1 - t_w)
        # both sides start out expecting the 2026 wage (feature negotiated-wages)
        self.ask_exp = self.wage0.copy()
        self.bid_exp = np.repeat(self.wage0[:, None, :], c.L + 1, axis=1)
        self.avg_wage0 = self.avg_wage.copy()      # credits per worker per week in 2026
        self.money0 = self.total_money()
        self.cpi0 = self._cpi(self._buyer_prices())  # 2026 consumer prices per region (feature indexation)
        self.pub_pp0 = self.prov_pp.copy()           # 2026 real services & health care per person (feature government)
        # Kept for compatibility; post-2026 public spending uses real units per person (pub_pp0)
        rd = self.levers.resolved()["rd_funding"] * self.gov_rev_s
        self.pub_share0 = np.maximum(self.gov_rev_s - self.transfers_s - rd, 0) / np.maximum(self.gov_rev_s, 1e-12)

    def total_money(self) -> float:
        legacy_cash = self.legacy_debt.sum() if hasattr(self, "legacy_debt") else 0.0
        return float(self.M_pop.sum() + self.M_cap.sum() + self.M_gov.sum() + self.transport_loss - legacy_cash)

    def annual_gdp(self):
        rows = self.history.get("gdp", [])[-52:]
        return np.mean(rows, axis=0)[:self.cfg.R] * 52 if rows else np.zeros(self.cfg.R)

    # ------------------------------------------------------------------- tick
    def set_tax_auto(self, auto: bool, region: str | None = None):
        """Explicitly switch regional or global income taxation between automatic
        (laissez-faire balanced budget) and manual mode (feature government)."""
        if region is not None:
            if region not in self.cfg.ri:
                raise LeverError(f"unknown region '{region}'")
            i = self.cfg.ri[region]
            self.tax_auto[i] = bool(auto)
            if not auto:
                self.tax_scale[i] = 1.0
        else:
            self.tax_auto[:] = bool(auto)
            if not auto:
                self.tax_scale[:] = 1.0
        self.action_log.append({
            "tick": self.tick,
            "action": "tax_mode",
            "mode": "auto" if auto else "manual",
            "auto": bool(auto),
            "region": region,
        })

    def describe_levers(self) -> list[dict]:
        """Lever definitions with effective income-tax rates and automatic-taxation state."""
        items = self.levers.describe()
        eff = self.levers.resolved()
        fiscal.apply_tax_scale(self, eff)
        for item in items:
            if item["lever"] == "income_tax":
                item["tax_auto"] = {r: bool(self.tax_auto[i]) for i, r in enumerate(self.cfg.regions)}
                item["tax_scale"] = {r: round(float(self.tax_scale[i]), 4) for i, r in enumerate(self.cfg.regions)}
                item["effective"] = {
                    r: {k: round(float(eff[f"income_tax.{k}"][i]), 4) for k in item["keys"]}
                    for i, r in enumerate(self.cfg.regions)
                }
        return items

    def apply_changes(self, changes):
        for ch in changes:
            if isinstance(ch, dict):
                ch = LeverChange.from_dict(ch)
            self.levers.apply(ch)
            self.action_log.append({"tick": self.tick, **ch.to_dict()})

    def step(self, changes=()):
        c = self.cfg
        P = c.params
        R, G, L = c.R, c.G, c.L
        NP, NW, WI = c.NP, c.NW, c.WI
        frozen = self.tick < 0
        # 1 actions
        if changes:
            self.apply_changes(changes)
        pol = self.levers.resolved()
        if not frozen:
            fiscal.apply_tax_scale(self, pol)
        # 2 technology
        if not frozen and self.rd_units_last.sum() > 0:
            if self.rd0 is None:        # the 2026 leader advances at the old world speed
                lead = int(np.argmax(self.rd_units_last.sum(1)))
                self.rd0 = self.rd_units_last[lead].copy()
                self.rd_units0 = self.rd_units_last.sum(1).copy()
            spill = 1 - (1 - c.tech["spillover_per_year"]) ** (1 / 52)
            for j, (k, t) in enumerate(c.tech["tracks"].items()):
                T = self.T[k]
                ratio = np.maximum(self.rd_units_last[:, j], 0) / max(self.rd0[j], 1e-12)
                dT = t["rate"] * ratio ** t["alpha"] * T ** t["beta"] * np.maximum(0.0, 1 - T / t["t_max"])
                self.T[k] = T + dT + spill * (T.max() - T)
        self._auto_params()
        A = self._coefs()
        pb = self._buyer_prices()
        ps = self._seller_prices()
        # 3 owner decisions -------------------------------------------------
        building_eff = self._building_efficiency(frozen)
        auto_throughput = self._auto_throughput(A, frozen)
        productivity = building_eff[:, None] * auto_throughput
        unit_cost = (A * pb[:, None, :]).sum(-1)
        out_price = ps[:, c.line_output]
        margin = out_price - unit_cost
        mrel = margin / np.maximum(out_price, 1e-12)
        sell_out = self.sell_last[:, c.line_output]
        pp = P["production"]
        if self.mrel0 is None:          # "normal" margin of each line = margin at calibration
            self.mrel0 = mrel.copy()
            self.mix0 = self.mix.copy()
        # supply curve: produce more when the margin is above normal, less when below.
        # Scale normal per-unit margin by 1 / productivity (feature buildings) so higher throughput
        # per unit of capacity does not falsely throttle utilization or factory mix.
        mrel_ref = self.mrel0 / productivity
        u0 = pp["calibration_utilization"]
        # A line that loses money on what it actually sells cuts back, even if its list price looks
        # profitable; unsold output alone doesn't throttle a line that still earns.
        if not frozen:
            realized_mrel = (out_price * sell_out - unit_cost) / np.maximum(out_price, 1e-12)
            eff_mrel = np.where(realized_mrel < 0, realized_mrel, mrel)
        else:
            eff_mrel = mrel
        target = np.clip(u0 + pp["supply_slope"] * (eff_mrel - mrel_ref), 0.02, 1.0)
        self.util = np.clip(self.util + pp["util_lambda"] * (target - self.util), 0.01, 1.0)
        for b in range(c.B):
            ls = [l for l in range(L) if c.line_building[l] == b]
            if len(ls) < 2:
                continue
            # Margin above / below normal, plus a pull towards outputs that other
            # producers are short of (e.g. machines), before their price catches up.
            short = 1 - self.fin_last[:, c.line_output[ls]]
            score = np.clip((mrel[:, ls] - mrel_ref[:, ls]) / pp["mix_sigma"] + pp["shortage_weight"] * short, -5, 5)
            tgt = np.maximum(self.mix0[:, ls], 0.01) * np.exp(score)
            tgt /= tgt.sum(1, keepdims=True)
            self.mix[:, ls] += pp["mix_lambda"] * (tgt - self.mix[:, ls])
        if not frozen:
            # Owners add agents while there is profitable work for them, slowing
            # down as the agent count approaches the work available.
            ga = c.tech["agents"]["growth_max"]
            cost_a = self.ca * self.pg[c.gi["compute"]] + self.ea * pb[:, c.gi["energy"]]
            m = np.clip((self.agent_best_v - cost_a) / np.maximum(cost_a, 1e-12), 0.0, 1.0)
            room = float(self.agent_room)       # unfilled profitable work vs work done, minus idle agents
            if room > 0:
                g = ga * m * min(1.0, room / 0.005)
            else:       # idle agents: owners trim their reserve slowly
                g = np.full(R, max(-c.tech["agents"]["idle_trim_max"], 0.1 * room))
            self.agents = np.maximum(self.agents * (1 + g), 1e-3)
        # budgets
        hh = P["households"]
        s = c.savings
        budget = (1 - s[None, :]) * self.inc_s + hh["dissave_rate"] * np.maximum(self.M_pop, 0)
        inc_cap = np.maximum(self.inc_s[:, CAP], 0)
        ci = hh["owner_consumption"] + hh["owner_investment"]
        # Owners' spending follows their real income per owner with satiation (feature owner-spending):
        # c = c0 · (y / y0)^eta, c0 their 2026 spending (the old steady state, income plus the cash draw's
        # consumption share). Deflated by owners' luxury-tier price index; never more than income.
        own_p = self._owner_cpi(pb)
        n_own = np.maximum(self.N[:, CAP] * K, 1e-300)
        ratio = inc_cap / n_own / own_p / self.own_y0
        own_c = hh["owner_consumption"] / ci * self.own_y0 * ratio ** hh["owner_luxury_eta"] * own_p * n_own
        budget[:, CAP] = np.minimum(own_c, inc_cap)
        # Investment and R&D come from income (matching 2026 steady state); idle cash is not pushed into
        # investment or R&D, and only backstops building maintenance (above the liquidity buffer) in a slump.
        if frozen:
            draw = hh["owner_balance_draw"] * np.maximum(self.M_cap, 0)
            invest = hh["owner_investment"] * inc_cap + draw * hh["owner_investment"] / ci
        else:
            invest = np.minimum(hh["owner_investment"] / ci * inc_cap,
                                np.maximum(inc_cap - budget[:, CAP], 0))
        # investment plan
        ip = P["investment"]
        # Research follows the bills it could cut (feature research): mental work -> agent research,
        # physical work -> robot research, goods inputs -> production research.
        base = self._rd_base()
        if self.pub_share0 is not None and self.bill_s is not None:
            if self.rd_budget0 is None:         # 2026 frame: today's budget and split
                self.rd_budget0 = invest * self.rd_share0
                self.bill0 = self.bill_s.copy()
            pull = base[None, :] * self.bill_s / np.maximum(self.bill0, 1e-12)
            # ... and at least the 2026 share of investment, so it also grows with profits (feature research)
            rd_cap = np.maximum(self.rd_budget0 * pull.sum(1), self.rd_share0 * invest)
            rd_cap = np.clip(rd_cap, ip["rd_min"] * invest, ip["rd_max"] * invest)
            self.rd_split = pull / np.maximum(pull.sum(1, keepdims=True), 1e-12)
        else:
            rd_cap = invest * self.rd_share0
        rd_share_plan = np.where(invest > 1e-12, rd_cap / np.maximum(invest, 1e-12), self.rd_share0)
        rest = invest - rd_cap
        cp_val = np.zeros((R, c.B))
        rb_val = np.zeros(R)
        gcp, grb = c.gi["construction_points"], c.gi["robot_bodies"]
        # Investment goes to each option in proportion to its existing capital,
        # tilted towards options with a better annual return than average.
        roi = np.full((R, c.B + 1), np.nan)
        kval = np.zeros((R, c.B + 1))
        for b in range(c.B):
            kval[:, b] = (self.cap[:, b] * c.build_cost[b]) if frozen else (self.buildings[:, b] * c.unit_build_cost[b])
            if not c.has_lines[b]:          # warehouses: no output margin, see below
                continue
            ls = [l for l in range(L) if c.line_building[l] == b]
            best = (margin[:, ls] * sell_out[:, ls] ** 2 * productivity[:, ls]).max(1)
            roi[:, b] = best * 52 / (c.build_cost[b] * pb[:, gcp])
        cost_r = self.cr * self.pg[c.gi["compute"]] + self.er * pb[:, c.gi["energy"]] + self.mr * pb[:, c.gi["machines"]]
        if not frozen:
            # the next robot bought earns what its work pays after tax, over running cost and rent
            # (feature owner-investment): at the best work with room left; with no room it idles (no running cost)
            rob_next = self.rob_next if self.rob_next is not None else self.rob_marg
            run = np.where(rob_next > 0, cost_r, 0.0)
            roi[:, c.B] = (rob_next - run - self._robot_rent(pb)) * 52 / (self.body_cost * pb[:, grb])
        bl = c.has_lines
        if c.stock_on and c.warehouse_b is not None:
            # Warehouses (feature stockpiling): owners build the storage they need first, after maintenance,
            # outside the ranking. Their normal return (the region's average building return at calibration)
            # only prices the space robots take (rent); in the settle-in it keeps their share of investment.
            wb = c.warehouse_b
            if self.roi0 is None:
                bk = np.where(bl, kval[:, : c.B], 0.0)
                base = (np.where(bl, roi[:, : c.B], 0.0) * bk).sum(1) / np.maximum(bk.sum(1), 1e-12)
            else:
                base = self.roi0[:, wb]
            roi[:, wb] = base
        if self.roi0 is None:           # "normal" return of each option = return at calibration
            self.roi0 = roi.copy()
            # (summed over the same array shapes as before warehouses, so the result is bit-identical)
            bk = np.where(bl, kval[:, : c.B], 0.0) if c.stock_on else kval[:, : c.B]
            self.roi0[:, c.B] = (np.where(bl, roi[:, : c.B], 0.0) * bk).sum(1) / np.maximum(bk.sum(1), 1e-12)
            if c.stock_on and c.warehouse_b is not None:
                self.roi0[:, c.warehouse_b] = base
        if self.roi_s is None:
            self.roi_s = roi.copy()
        self.roi_s = np.where(np.isfinite(roi) & np.isfinite(self.roi_s), self.roi_s + ip["roi_smoothing"] * (roi - self.roi_s), roi)
        roi = self.roi_s
        self.roi = roi
        # Maintenance first (feature buildings): reserve construction spending to keep operational buildings
        # maintained before allocating remaining investment.
        maint_val = self.buildings * c.unit_build_cost[None, :] * c.depreciation[None, :] * pb[:, [gcp]]
        if frozen:
            # settle-in: investment in proportion to capital, tilted by returns; robots only replaced
            for r in range(R):
                ok = np.isfinite(roi[r]) & (kval[r] > 0)
                tilt = np.clip((roi[r] - self.roi0[r]) / ip["roi_sigma"], -ip["max_tilt"], ip["max_tilt"])
                w = np.where(ok, kval[r] * np.exp(np.nan_to_num(tilt)), 0.0)
                spend = rest[r]
                rb_val[r] = min(spend, self.robots[r] * c.tech["robots"]["retire_rate"] * self.body_cost[r] * K * pb[r, grb])
                cp_val[r] = (spend - rb_val[r]) * w[: c.B] / max(w[: c.B].sum(), 1e-12)
            self.inv_plan = None
        else:
            # Cash above the liquidity buffer backstops maintenance in a slump, and up to
            # owner_invest_draw of remaining spare cash can fund profitable projects (not R&D).
            maint_short = np.maximum(maint_val.sum(1) - rest, 0.0)
            avail_cash = np.maximum(self.M_cap - inc_cap * P["fiscal"]["owner_buffer_weeks"], 0.0)
            maint_draw = np.minimum(maint_short, avail_cash)
            spare_cash = np.maximum(avail_cash - maint_draw, 0.0)
            inv_draw = hh.get("owner_invest_draw", 0.0) * spare_cash
            rest = rest + maint_draw + inv_draw
            opening_alloc = None if self.alloc_s is None else self.alloc_s.copy()
            cp_val, rb_val, self.inv_plan = self._invest_plan(rest, maint_val, roi, pb)
        # Government's requested primary spending at this week's prices.
        rd_requested = pol["rd_funding"] * np.maximum(self.gov_rev_s, 0)
        kshare = ip["rd_work_share"]
        gs, gh = c.gi["services"], c.gi["health_care"]
        gc, ge, gm = c.gi["compute"], c.gi["energy"], c.gi["machines"]
        q_pub_requested = np.zeros((R, G))
        if self.pub_pp0 is None:        # settle-in: balanced budget after transfers
            pub = pol["public_spending"] * np.maximum(self.gov_rev_s - self.transfers_s - rd_requested, 0)
            q_pub_requested[:, gs] = 0.6 * pub / pb[:, gs]
            q_pub_requested[:, gh] = 0.4 * pub / pb[:, gh]
        else:
            q_pub_requested = pol["public_spending"][:, None] * self.pub_pp0 * (self.N.sum(1) * K)[:, None]
        cpi_now = self._cpi(pb)
        ref_wage = self.avg_wage0 * (cpi_now / self.cpi0) if self.cpi0 is not None else self.avg_wage
        part = self.part
        cap_units = self.capacity()             # work each pop could do; benefits pay for what it doesn't
        ubi_requested = (pol["basic_income"] * ref_wage * K)[:, None] * part[:, WI] * self.N[:, WI]
        requested = dict(zip(fiscal.SPENDING, ((q_pub_requested * pb).sum(1), rd_requested,
                                               np.zeros(R), ubi_requested.sum(1))))
        q_inv = np.zeros((R, G))
        q_inv[:, gcp] = cp_val.sum(1) / pb[:, gcp]
        q_inv[:, grb] = rb_val / pb[:, grb]
        scale = np.ones(R)
        annual_gdp = self.annual_gdp()
        financed = not frozen and self.fiscal_active
        if financed:
            opening_credit = fiscal.credit_available(self, annual_gdp, self.M_cap)
            interest_due = self.bonds * fiscal.weekly_rate(P["fiscal"]["bond_rate"])

        # Clear trial orders before committing any payments. Tax receipts and
        # actual fills from a trial can fund only that same trial's outlays.
        line_scale = np.ones((R, L))
        mach_scale = np.ones(R)
        operating_scale = np.ones(R)
        owner_cut = np.ones(R)
        restock_scale = np.ones(R)
        rnd = None                              # this week's round of offers, settled once
        H = cap_units * self.offered
        pay = self.preg[:, c.WG].copy()         # what an agreed human hour pays, per unit of work
        max_trials = 64
        # Reserve enough final passes for a funding failure to propagate through
        # all regions: suspend unfunded orders/operations rather than overdrawing.
        fallback_trial = max_trials - 2 * R - 4
        for attempt in range(max_trials):
            stk = q_restock = hhp = None
            if c.stock_on:
                # Stocks (feature stockpiling): pops fill their pantries out of their budgets, owners
                # restock towards their targets; both buy on the markets like everyone else.
                qc_full = self._consume(budget, pb, self.prov_pp)[0]     # what pops would buy to consume
                hhp = self._pantry_plan(budget, pb, frozen, qc_full)
                qc_eat, tiers, qprov, hh_groups = self._consume(budget - hhp["cost"], pb, self.prov_pp)
                qc = qc_eat + hhp["q"]
                cplan = self._comm_plan(frozen, rb_val / pb[:, grb] * self._space_factor()[:, grb])
                q_restock = cplan["restock"] * restock_scale[:, None]
                stk = dict(avail=self.stock_comm.copy(), target=cplan["target"], own=q_restock + hhp["q"].sum(1))
            else:
                qc, tiers, qprov, hh_groups = self._consume(budget, pb, self.prov_pp)
                qc_eat = qc
            private_demand = qc.sum(1)
            rd_gov = rd_requested * scale
            rd_val = rd_cap + rd_gov
            rd_w = self._rd_work(rd_val * kshare, self.preg)   # work research buys (units)
            q_rd = np.zeros((R, G))
            q_rd[:, gc] = rd_val * (1 - kshare) / pb[:, gc]
            q_pub = q_pub_requested * scale[:, None]
            fixed = private_demand + q_pub + q_inv + q_rd
            if q_restock is not None:
                fixed = fixed + q_restock
            # 4/5 labor, goods, production: tighten output monotonically until every active line
            # gets all of its material inputs and labor (no line produces beyond delivered inputs).
            Q_plan = self.cap[:, c.line_building] * self.util * self.mix * productivity
            Q0 = Q_plan * line_scale
            active_agents = self.agents * mach_scale
            need = A > 0
            # machines are placed against the work this week's plans need, before any shortage: placing them
            # against work a shortage had cut would take them out of service and make the shortage permanent
            D_ref = self._work_demand(Q_plan, A) + rd_w
            pl = self._place_machines(D_ref, pb, pol, active_agents, self.robots * mach_scale)
            if not frozen and rnd is None:
                # hours are negotiated once a week (feature negotiated-wages): lines and research bid for the
                # work machines leave, at the output they plan
                first = self._labor(Q0, A, rd_w, pb, pol, pl, H)
                human = np.where(first["D"] > 0, 1 - first["M"] / np.maximum(first["D"], 1e-300), 0.0)
                want = np.concatenate([Q0[:, :, None] * A[:, :, c.WG], rd_w[:, None, :]], 1) * human[:, None, :]
                # the most a line could pay: the wage at which its owners would stop it (supply curve)
                stop = mrel_ref - u0 / pp["supply_slope"]
                lab_unit = (A[:, :, c.WG] * pb[:, None, c.WG]).sum(-1)
                worth = np.maximum(out_price * (1 - stop) - (unit_cost - lab_unit), 0) / np.maximum(lab_unit, 1e-300)
                ceiling = np.full((R, L + 1, NW), np.inf)
                ceiling[:, :L] = worth[:, :, None] * pb[:, None, c.WG]
                pay, rnd = self._negotiate(want, ceiling, Q0, pb, pol, ref_wage)
                # a region's owners put the hours they bought to work on whichever of their lines can use them
                H = rnd["hired"]
            goods_lim = np.ones_like(Q0)
            lab_lim = np.ones_like(Q0)
            q_scale = np.ones_like(Q0)
            Q = Q0
            # Prioritize cutting lines that do not produce a currently-short good so upstream
            # producers (e.g. machines, energy, chips) keep supplying net inputs while downstream
            # consumers absorb the shortage; fall back to cutting all lines if still short.
            for _pass in range(60):
                lab = self._labor(Q, A, rd_w, pb, pol, pl, H)
                q_up = self._upkeep(lab, active_agents)
                D, Din, S, F, SR, Fin, rel = self._clear(Q, A, fixed, q_up, stk)
                Fg = np.where(c.is_labor[None, :], 1.0, Fin)
                Fl = np.ones_like(F)
                Fl[:, c.WG] = lab["f_lim"]
                fg_all = np.where(need, Fg[:, None, :], 1.0).min(-1)
                fl = np.where(need, Fl[:, None, :], 1.0).min(-1)
                if ((Q <= 1e-12) | ((fg_all >= 1 - 1e-6) & (fl >= 1 - 1e-6))).all():
                    break
                if _pass < 40:
                    short_good = (Fg < 1 - 1e-6)
                    produces_short = short_good[:, c.line_output]
                    fg = np.where(produces_short, 1.0, fg_all)
                    if _pass >= 15:
                        fg = np.where(fg < 1 - 1e-6, np.minimum(fg, 0.99), fg)
                else:
                    fg = np.where(fg_all < 1 - 1e-6, np.minimum(fg_all, 0.99), fg_all)
                fg_cut = np.where(fg < 1 - 1e-9, fg, 1.0)
                fl_cut = np.where(fl < 1 - 1e-9, fl, 1.0)
                goods_lim = goods_lim * fg_cut
                lab_lim = lab_lim * fl_cut
                q_scale = q_scale * np.minimum(fg_cut, fl_cut)
                Q_next = Q0 * q_scale
                if np.abs(Q_next - Q).max() <= 1e-12:
                    if _pass < 40:
                        fg2 = np.where(fg_all < 1 - 1e-6, np.minimum(fg_all, 0.99), fg_all)
                        fg2_cut = np.where(fg2 < 1 - 1e-9, fg2, 1.0)
                        goods_lim = goods_lim * fg2_cut
                        q_scale = q_scale * fg2_cut
                        Q_next = Q0 * q_scale
                        if np.abs(Q_next - Q).max() > 1e-12:
                            Q = Q_next
                            continue
                    # If proportional cuts stall, drop the remaining infeasible lines.
                    Q_next = np.where((fg_all < 1 - 1e-6) | (fl < 1 - 1e-6), 0.0, Q_next)
                q_scale = np.where(Q_next == 0, 0.0, q_scale)
                goods_lim = np.where((Q_next == 0) & (fg_all < 1 - 1e-6), 0, goods_lim)
                lab_lim = np.where((Q_next == 0) & (fl < 1 - 1e-6), 0, lab_lim)
                Q = Q_next
            else:
                # A cut to an upstream line can starve another line. Each pass removes
                # at least one active line, so even cyclic recipes terminate.
                while True:
                    lab = self._labor(Q, A, rd_w, pb, pol, pl, H)
                    q_up = self._upkeep(lab, active_agents)
                    D, Din, S, F, SR, Fin, rel = self._clear(Q, A, fixed, q_up, stk)
                    material_short = (need & (Fin[:, None, :] < 1 - 1e-6)).any(-1)
                    labor_short = (need[:, :, c.WG] & (lab["f_lim"][:, None, :] < 1 - 1e-6)).any(-1)
                    blocked = (Q > 0) & (material_short | labor_short)
                    if not blocked.any():
                        break
                    goods_lim[blocked & material_short] = 0.0
                    lab_lim[blocked & labor_short] = 0.0
                    Q[blocked] = 0.0
            # labor wanted if only goods (not workers) limited output: sets vacancies
            lab_plan = self._labor(Q0 * goods_lim, A, rd_w, pb, pol, pl, H)
            # planned producer input fill (at labor-limited output Q0 * lab_lim vs actual supply S):
            # signals material bottlenecks to factory mix, prices, and producer_fill.* even after Q is cut
            Din_plan = ((Q0 * lab_lim)[:, :, None] * A).sum(1)
            Din_plan[:, c.is_labor] = 0
            Din_plan = Din_plan + q_up
            Fin_plan = np.ones_like(Fin)
            g_mask = c.is_global
            Dit_p, St_g = Din_plan[:, g_mask].sum(0), S[:, g_mask].sum(0)
            Fin_plan[:, g_mask] = np.where(Dit_p > 0, np.minimum(1.0, St_g / np.maximum(Dit_p, 1e-12)), 1.0)
            rg_mask = ~g_mask & ~c.is_labor
            Fin_plan[:, rg_mask] = np.where(Din_plan[:, rg_mask] > 0,
                                            np.minimum(1.0, S[:, rg_mask] / np.maximum(Din_plan[:, rg_mask], 1e-12)), 1.0)
            fw = lab["f"]
            # machine work is paid the going rate; humans what they agreed. Buyers pay the average of the two
            wage = self.preg[:, c.WG]
            done_all = lab["M"] + lab["emp"]
            wage_paid = np.where(done_all > 0, (lab["M"] * wage + lab["emp"] * pay) / np.maximum(done_all, 1e-300), wage)
            # 7 money flows ---------------------------------------------------
            nonlab = ~c.is_labor
            spend_goods = lambda q: (q * F * pb)[:, nonlab].sum(1)
            line_rev = (S * SR * ps)[:, nonlab].sum(1)
            line_inputs = ((Din - q_up) * Fin * pb)[:, nonlab].sum(1)
            line_labor = (lab["D_lines"] * fw * wage_paid).sum(1)
            agent_rev = lab["agent_rev_owner"]
            robot_rev = lab["robot_rev"]
            tax_robots = pol["automation_tax.robots"] * robot_rev
            tax_auto = lab["agent_tax_work"] + tax_robots
            upkeep = (q_up * Fin * pb)[:, nonlab].sum(1)
            # import surcharges are earned by the importing region's owners (logistics)
            gl = c.is_global
            logistics = ((Din * Fin + (D - Din) * F)[:, gl] * self.pg[gl] * self.sur[:, gl]).sum(1)
            # net trade per traded good (feature industry-and-trade-view): sold to the world market minus received from it
            trade_q = (S * SR - (Din * Fin + (D - Din) * F))[:, gl]
            trade_p = self.pg[gl].copy()
            trade_sur = self.sur[:, gl].copy()
            op = line_rev - line_inputs - line_labor + lab["agent_rev_net_owner"] + robot_rev - tax_robots - upkeep + logistics
            tax_cap = pol["income_tax.capitalists"] * np.maximum(op, 0)
            net_cap = op - tax_cap
            cons = np.stack([spend_goods(qc[:, k]) for k in range(NP)], 1)
            inv_spent_cp = q_inv[:, gcp] * F[:, gcp] * pb[:, gcp]
            inv_spent_rb = q_inv[:, grb] * F[:, grb] * pb[:, grb]
            rd_k_spent = (rd_w * fw * wage_paid).sum(1)
            rd_c_spent = q_rd[:, gc] * F[:, gc] * pb[:, gc]
            rd_spent = rd_k_spent + rd_c_spent
            cap_share_rd = np.where(rd_val > 0, rd_cap / np.maximum(rd_val, 1e-12), 0)
            rd_spent_cap = rd_spent * cap_share_rd
            rd_spent_gov = rd_spent - rd_spent_cap
            pub_spent = spend_goods(q_pub)
            gross = lab["emp"] * pay                     # wages per worker pop (R, NW)
            tax_w = np.stack([pol[f"income_tax.{p}"] for p in c.worker_pops], 1) * gross
            # the benefit pays for every unworked hour, and pops claim them all (feature negotiated-wages)
            ben_req = np.zeros((R, NP))
            _, claimed, _, ben_req[:, WI] = negotiation.benefit_claim(
                cap_units / c.prod_w, lab["emp"] / c.prod_w, pol["unemployment_benefit"][:, None] * ref_wage[:, None])
            requested["unemployment_benefits"] = ben_req.sum(1)
            ben_p = ben_req * scale[:, None]
            ben = ben_p.sum(1)
            ubi = ubi_requested * scale[:, None]
            transfers = ben + ubi.sum(1)
            primary = transfers + rd_spent_gov + pub_spent
            gov_rev = tax_w.sum(1) + tax_cap + tax_auto
            owner_change = net_cap - cons[:, CAP] - inv_spent_cp - inv_spent_rb - rd_spent_cap
            restock_spent = np.zeros(R)
            if q_restock is not None:       # owners pay for restocking out of their cash (feature stockpiling)
                restock_spent = (q_restock * F * pb)[:, nonlab].sum(1)
                owner_change = owner_change - restock_spent
            # All owner purchases share one cash constraint. Re-clear reduced orders,
            # rather than clipping the cash ledger after goods have been delivered.
            if not frozen:
                insolvent = self.M_cap + net_cap < -1e-8
                if insolvent.any():
                    if attempt == max_trials - 1:
                        raise RuntimeError("Owner operating funding trials did not converge")
                    # Curtail only loss-making production lines and loss-making machine operations
                    # so profitable lines keep running while owners stay solvent.
                    lo = c.line_output
                    in_unit = (A[:, :, nonlab] * (Fin[:, nonlab] * pb[:, nonlab])[:, None, :]).sum(-1)
                    lab_unit = (A[:, :, c.WG] * (fw * wage_paid)[:, None, :]).sum(-1)
                    line_net = Q * (SR[:, lo] * ps[:, lo] - in_unit - lab_unit)
                    mach_net = lab["agent_rev_net_owner"] + robot_rev - tax_robots - upkeep
                    for r in np.flatnonzero(insolvent):
                        deficit = -(self.M_cap[r] + net_cap[r])
                        loss_lines = line_net[r] < -1e-12
                        loss_mach = mach_net[r] < -1e-12
                        tot_loss = (-line_net[r, loss_lines]).sum() + (-mach_net[r] if loss_mach else 0.0)
                        if attempt >= fallback_trial:
                            if tot_loss > 1e-12:
                                line_scale[r, loss_lines] = 0.0
                                if loss_mach:
                                    mach_scale[r] = 0.0
                            else:
                                line_scale[r] = 0.0
                                mach_scale[r] = 0.0
                        elif tot_loss > 1e-12:
                            cut_r = float(np.clip(1.0 - 1.05 * deficit / tot_loss, 0.0, 0.8))
                            line_scale[r, loss_lines] *= cut_r
                            if loss_mach:
                                mach_scale[r] *= cut_r
                        else:
                            cut_r = float(np.minimum(0.8, 0.95 * max(self.M_cap[r], 0.0) / max(-net_cap[r], 1e-12)))
                            line_scale[r] *= cut_r
                            mach_scale[r] *= cut_r
                    operating_scale = np.minimum(line_scale.min(1), mach_scale)
                purchases = cons[:, CAP] + inv_spent_cp + inv_spent_rb + rd_spent_cap
                if q_restock is not None:
                    purchases += restock_spent
                funds_owner = np.maximum(self.M_cap + net_cap, 0)
                short_owner = (~insolvent) & (purchases > funds_owner + 1e-10)
                if short_owner.any():
                    if attempt == max_trials - 1:
                        raise RuntimeError("Owner funding trials did not converge")
                    cut = np.ones(R)
                    cut[short_owner] = 0.95 * funds_owner[short_owner] / purchases[short_owner]
                    if attempt >= fallback_trial:
                        cut[short_owner] = 0
                    budget[:, CAP] *= cut
                    invest = invest * cut
                    rd_cap *= cut
                    restock_scale *= cut
                    rest *= cut
                    owner_cut *= cut
                    # Re-plan against the smaller budget, preserving maintenance priority
                    # and applying investment steering only once for this week.
                    self.alloc_s = opening_alloc
                    cp_val, rb_val, self.inv_plan = self._invest_plan(rest, maint_val, roi, pb)
                    q_inv[:, gcp] = cp_val.sum(1) / pb[:, gcp]
                    q_inv[:, grb] = rb_val / pb[:, grb]
                if short_owner.any() or insolvent.any():
                    continue
            # Philanthropy (feature owner-spending): owners give a share of their weekly surplus
            # plus an optional annual share of spare cash above the liquidity buffer (deducted before credit check).
            own_surplus = np.maximum(owner_change, 0)
            give = hh["owner_giving_share"] * own_surplus
            w_give = hh.get("owner_wealth_giving", 0.0)
            if not frozen and w_give > 0:
                spare_give = np.maximum(self.M_cap + owner_change - give - inc_cap * P["fiscal"]["owner_buffer_weeks"], 0.0)
                give = give + (w_give / 52.0) * spare_give
            if not financed:
                break
            credit = np.minimum(opening_credit, fiscal.credit_available(self, annual_gdp, self.M_cap + owner_change - give))
            funds = np.maximum(self.M_gov + gov_rev + credit - self.interest_arrears - interest_due, 0)
            short = primary > funds + 1e-12
            if not short.any():
                break
            if attempt >= fallback_trial:
                # A cut in one region can reduce another's receipts. This
                # fallback commits no primary outlays if trials don't converge.
                scale[:] = 0
            else:
                scale[short] *= 0.98 * funds[short] / primary[short]
        else:
            raise RuntimeError("Private/public funding trials did not converge")
        self.dep_prev = lab["dep_oj"]
        self.avail_prev = pl["avail"]
        self.rob_on = lab["robots_dep"].copy()      # robots in service: those at work (feature worker-pops)
        self.rob_dep_prev = lab["robots_dep_w"].copy()
        if not frozen:
            done_w = lab["M"] + lab["emp"]
            self.auto_share_prev = np.where(done_w > 1e-12, lab["M"] / np.maximum(done_w, 1e-12), 0.0)
        self.prod_last = auto_throughput
        owner_change = owner_change - give
        wa = self.part[:, WI] * self.N[:, WI]
        g_share = float(np.clip(hh.get("owner_giving_global_share", 0.0), 0.0, 1.0))
        gift_home = ((1.0 - g_share) * give)[:, None] * wa / np.maximum(wa.sum(1, keepdims=True), 1e-300)
        gift_global = (g_share * give.sum()) * wa / max(float(wa.sum()), 1e-300)
        gift = gift_home + gift_global
        ubi_all = ubi + gift
        net = np.zeros((R, NP))
        net[:, CAP] = net_cap
        net[:, WI] = gross - tax_w + ben_p[:, WI] + ubi_all
        self.M_pop[:, WI] += net[:, WI] - cons[:, WI]
        self.M_cap += owner_change
        if not financed:
            self.M_gov += gov_rev - primary
            financing = None
        else:
            financing = fiscal.settle(self, annual_gdp, credit, interest_due, gov_rev, primary)
            fiscal.update_tax_scale(self, gov_rev, sum(requested.values()), interest_due,
                                    financing["reserve_interest"])
        gov_spend = primary + (interest_due if financed else 0)
        actual = dict(zip(fiscal.SPENDING, (pub_spent, rd_spent_gov, ben, ubi.sum(1))))
        g = c.is_global
        # smoothed incomes
        a = hh["income_smoothing"]
        self.inc_s += a * (net - self.inc_s)
        self.gov_rev_s += a * (gov_rev - self.gov_rev_s)
        self.transfers_s += a * (transfers - self.transfers_s)
        emp_workers = (lab["emp"] / (c.prod_w * K)).sum(1)
        self.avg_wage = np.where(emp_workers > 0, gross.sum(1) / np.maximum(emp_workers * K, 1e-12), self.avg_wage)
        # R&D units (for next tick's tech progress)
        rd_units = (rd_w * fw).sum(1) + q_rd[:, gc] * F[:, gc]
        self.rd_units_last = rd_units[:, None] * self.rd_split
        # bills research could cut, at planned output (smoothed)
        bill = np.stack([(lab_plan["D_lines"] * wage)[:, c.mental].sum(1), (lab_plan["D_lines"] * wage)[:, ~c.mental].sum(1),
                         ((Din - q_up) * pb)[:, nonlab].sum(1)], 1)
        if self.bill_s is None:
            self.bill_s = bill
        else:
            self.bill_s = self.bill_s + ip["rd_bill_smoothing"] * (bill - self.bill_s)
        # 5b prices -----------------------------------------------------------
        pr_ = P["prices"]
        # Unfilled production plans still bid for inputs. Clearing cuts the
        # delivered quantities, while prices respond to the original orders.
        price_demand = D - Din + Din_plan
        Dt, St = price_demand[:, g].sum(0), S[:, g].sum(0)
        ex = np.clip((Dt - St) / np.maximum(St, 1e-9), -pr_["clip"], pr_["clip"])
        self.pg[g] = np.maximum(self.pg[g] * (1 + pr_["eta"] * ex), pr_["min_price"])
        rg = ~g & ~c.is_labor
        exr = np.clip((price_demand[:, rg] - S[:, rg]) / np.maximum(S[:, rg], 1e-9), -pr_["clip"], pr_["clip"])
        self.preg[:, rg] = np.maximum(self.preg[:, rg] * (1 + pr_["eta"] * exr), pr_["min_price"])
        wp = P["wages"]
        sens, cap = P["switching"]["sensitivity"], P["switching"]["max_share"]
        t_w = np.stack([pol[f"income_tax.{p}"] for p in c.worker_pops], 1)
        ben_pw = (pol["unemployment_benefit"] * ref_wage * scale)[:, None]
        net_full = pay * c.prod_w * (1 - t_w)
        self.ben_scale = scale.copy()
        cpi_next = self._cpi(self._buyer_prices())
        dcpi = cpi_next / np.maximum(cpi_now, 1e-12) - 1.0
        if frozen:      # settle-in: wages move with planned work against the work on offer
            sw = lab["H"] + lab["M"]
            exw = np.clip((lab_plan["D"] - sw) / np.maximum(sw, 1e-9), -wp["clip"], wp["clip"])
            self.preg[:, c.WG] = np.maximum(wage * (1 + wp["eta"] * exw), pr_["min_price"])
        else:           # this week's wages were negotiated; both sides learn for the next round
            self._learn(rnd, lab["emp"], dcpi)
            # the going rate follows agreed wages gradually: once machines do nearly all of a kind of work,
            # the few human hours still traded would otherwise swing the price of all of it every week
            self.preg[:, c.WG] = np.maximum(wage + P["negotiation"]["going_rate_speed"] * (pay - wage), pr_["min_price"])
            self.pay = pay
        # 6 import surcharge on physical goods
        for gi in np.nonzero(c.freight)[0]:
            Sg = S[:, gi]
            for r in range(R):
                others = np.arange(R) != r
                so = Sg[others].sum()
                dbar = (c.dist[r, others] * Sg[others]).sum() / so if so > 0 else 0.0
                imp = max(0.0, 1 - Sg[r] / D[r, gi]) if D[r, gi] > 0 else 0.0
                self.sur[r, gi] = pr_["transport_tau"] * imp * dbar
        self.sell_last = SR
        self.fill_last = F
        self.compute_fill = float(Fin[0, gc])
        self.fin_last = Fin_plan
        got = q_pub * F
        self.prov_pp = self._provision_pp(got[:, gs], got[:, gh])
        self.agent_marg = lab["agent_marg"]
        # Machine building follows the work owners planned, not the work a shortage let them
        # do (otherwise a shortage looks like no need for more machines; planned labor demand).
        self.agent_room = lab_plan["agent_room"]
        self.agent_best_v = lab_plan["agent_best_v"]
        self.rob_marg = lab_plan["rob_marg"]
        self.rob_next = lab_plan["rob_next"]
        self.rob_target = lab_plan["rob_target"]
        stock_flows = None
        if c.stock_on:
            stock_flows = self._update_comm_stocks(frozen, S, D, Din, F, Fin, SR, rel, q_restock, hhp["q"], stk["target"],
                                                   q_inv[:, grb] * F[:, grb] * self._space_factor()[:, grb])
        # 8 pops adapt ----------------------------------------------------------
        lp = P["labor"]
        sub = pol["retraining_subsidy"]
        boost = 1 + lp["retrain_subsidy_boost"] * sub
        # Work is sold by the hour (feature negotiated-wages): a pop works what it sold, and people
        # whose hours go unsold look for other work.
        NWp = self.N[:, WI]
        on_offer = cap_units * self.offered
        worked = np.where(cap_units > 0, lab["emp"] / np.maximum(cap_units, 1e-300), 0.0)     # share of all hours
        self.worked = worked
        sold_share = np.where(on_offer > 0, np.minimum(lab["emp"] / np.maximum(on_offer, 1e-300), 1.0), 1.0)
        idle_p = NWp * self.offered * (1 - sold_share)           # unsold hours, in full-time people
        # retraining by income gap: what a person gets for the hours offered, against the people looking for work
        inc_offer = sold_share * net_full + (1 - sold_share) * ben_pw
        rt = retraining(idle_p, inc_offer, c.retrain_in, sens, boost, self.premium0, cap)    # (R, s, d) people a week
        if frozen:
            # settle-in: pops offer the work the goods allow, so 2026 starts with nothing unsold; the rest
            # of their time is between jobs
            need = np.maximum(lab_plan["D"] - lab_plan["M"], 0)
            self.offered = np.clip(need / np.maximum(cap_units, 1e-300), 0.0, 1.0)
            rt = np.zeros_like(rt)
        rt_in, rt_out = rt.sum(1), rt.sum(2)
        # savings and age mix move with the people (feature population)
        mv = np.where(NWp > 0, rt_out / np.maximum(NWp, 1e-12), 0)       # share of each source that leaves
        money = self.M_pop[:, WI]
        per_s = np.where(NWp > 0, 1 / np.maximum(NWp, 1e-12), 0)[:, :, None] * money[:, :, None]
        self.M_pop[:, WI] = money + (rt * per_s).sum(1) - mv * money
        sh = self.age[:, WI] / np.maximum(NWp, 1e-300)[:, :, None]      # (R, pop, age)
        self.age[:, WI] += np.einsum("rsd,rsa->rda", rt, sh) - rt_out[:, :, None] * sh
        if c.stock_on:                  # pantries move with the people too (feature stockpiling)
            held = self.stock_hh[:, WI]
            per_h = np.where(NWp > 0, 1 / np.maximum(NWp, 1e-12), 0)[:, :, None] * held
            self.stock_hh[:, WI] = held + np.einsum("rsd,rsg->rdg", rt, per_h) - mv[:, :, None] * held
        self.N[:, WI] += rt_in - rt_out
        # wellbeing
        wb = c.wb_weights
        Fw = F
        if c.stock_on:
            # Pantries (feature stockpiling): pops draw on them when the shops are short or their budgets
            # fall below their normal consumption; what they draw counts as consumed.
            Fw, boost = self._update_pantries(qc_eat, qc_full, hhp, F, pb, stock_flows)
            if boost.max() > 0:
                _, tiers, _, hh_groups = self._consume(budget - hhp["cost"] + boost, pb, self.prov_pp)
        fill_basic = np.array([(c.need_basic * Fw[r] * pb[r]).sum() / max((c.need_basic * pb[r]).sum(), 1e-12) for r in range(R)])
        fill_every = np.array([(c.need_everyday * Fw[r] * pb[r]).sum() / max((c.need_everyday * pb[r]).sum(), 1e-12) for r in range(R)])
        wb_t = (wb["basic"] * tiers[:, :, 0] * fill_basic[:, None] + wb["everyday"] * tiers[:, :, 1] * fill_every[:, None]
                + wb["luxury"] * tiers[:, :, 2])
        self.wellbeing += hh["wellbeing_smoothing"] * (wb_t - self.wellbeing)
        hh_without, hh_severe = self._hardship(hh_groups, fill_basic)
        # people are born, age and die (feature population); not during the settle-in
        gh_ = c.gi["health_care"]
        health_pp = ((qc[:, :, gh_] * F[:, gh_][:, None]).sum(1) + qprov[:, :, gh_].sum(1)) / np.maximum(self.N.sum(1), 1e-300)
        demo_out = self._demography(hh_without, hh_severe, health_pp) if not frozen else None
        # 9 construction, maintenance, repair, decay, robots ------------------
        cp_got = cp_val / pb[:, [gcp]] * F[:, [gcp]]
        if frozen:
            self.cap += cp_got / c.build_cost[None, :]
            self.cap *= 1 - c.depreciation[None, :]
        else:
            ubc = c.unit_build_cost[None, :]
            maint_need = self.buildings * ubc * c.depreciation[None, :]
            maint_paid = np.minimum(cp_got, maint_need)
            self.maint_fill = np.where(maint_need > 0, maint_paid / np.maximum(maint_need, 1e-12), 1.0)
            # disrepair -> derelicts
            shortfall_cp = np.maximum(maint_need - cp_got, 0.0)
            shortfall_cp = np.where(shortfall_cp > 1e-9 * maint_need, shortfall_cp, 0.0)   # rounding is not a shortfall
            self.wear += shortfall_cp / ubc
            fell = np.minimum(self.buildings, np.floor(self.wear).astype(np.int64))
            self.buildings -= fell
            self.derelicts += fell
            self.wear = np.where(self.buildings > 0, self.wear - fell, 0.0)
            # leftover CP -> repair derelicts first (at repair_cost_share), then new construction
            cp_left = np.maximum(cp_got - maint_paid, 0.0)
            rep_cost = float(ip["repair_cost_share"]) * ubc
            need_rep_cp = np.maximum(self.derelicts - self.repair_progress, 0.0) * rep_cost
            cp_to_rep = np.where(self.derelicts > 0, np.minimum(cp_left, need_rep_cp), 0.0)
            self.repair_progress += cp_to_rep / rep_cost
            repaired = np.minimum(self.derelicts, np.floor(self.repair_progress + 1e-12).astype(np.int64))
            self.derelicts -= repaired
            self.buildings += repaired
            self.repair_progress = np.where(self.derelicts > 0, np.maximum(self.repair_progress - repaired, 0.0), 0.0)
            cp_to_build = cp_left - cp_to_rep
            self.build_progress += cp_to_build / ubc
            built = np.floor(self.build_progress).astype(np.int64)
            self.buildings += built
            self.build_progress -= built
            # derelict decay
            self.derelict_decay += self.derelicts * c.depreciation[None, :]
            demolished = np.minimum(self.derelicts, np.floor(self.derelict_decay).astype(np.int64))
            self.derelicts -= demolished
            self.derelict_decay = np.where(self.derelicts > 0, self.derelict_decay - demolished, 0.0)
            self.cap = self.buildings * c.unit_capacity[None, :]
        if not frozen:
            new_rob = (rb_val / pb[:, grb] * F[:, grb]) / (self.body_cost * K)
            if c.stock_on:
                # Robot bodies (feature stockpiling): robots at work wear out, idle bodies keep (idle_robot_wear);
                # unsold bodies a region made join its owners' idle fleet while there is storage.
                # Robots live in commercial storage (feature stockpiling): those without room wear
                # at robots.unhoused_wear instead.
                act = np.minimum(lab["robots_dep"], self.robots)
                idle = np.maximum(self.robots - act, 0)
                stored_rb = stock_flows["stored"][:, grb] / (self.body_cost * K)
                unh = np.clip(self.robots - self._storage()["comm"] / (c.robot_space * K), 0.0, self.robots)
                housed = np.where(self.robots > 0, 1 - unh / np.maximum(self.robots, 1e-300), 1.0)
                wear = (housed * (act * c.tech["robots"]["retire_rate"] + idle * float(c.stock.get("idle_robot_wear", 0.0)))
                        + unh * c.tech["robots"]["unhoused_wear"])
                self.rob_unhoused = unh
                self.robots = self.robots - wear + new_rob + stored_rb
            else:
                self.robots = self.robots * (1 - c.tech["robots"]["retire_rate"]) + new_rob
        if c.rb_good is not None:       # the whole robot fleet takes commercial storage (feature stockpiling)
            self.stock_comm[:, c.rb_good] = self.robots * self.body_cost * K
        self._track_demand(Q, D, S, productivity, mrel, mrel_ref)
        # 10 indicators and events -------------------------------------------
        self.last = {k: v for k, v in locals().items() if k in ("lab", "lab_plan", "D", "S", "F", "Fin", "Fin_plan", "Din", "Din_plan", "SR", "Q", "Q0", "mrel", "budget", "invest", "cons", "inv_spent_cp", "inv_spent_rb", "rd_spent_cap", "restock_spent", "operating_scale", "attempt", "fallback_trial", "net_cap", "rd_cap", "cp_val", "rb_val", "q_pub", "q_inv", "q_rd", "q_up", "rd_w", "line_rev", "line_inputs", "line_labor", "agent_rev", "robot_rev", "upkeep", "logistics", "trade_q", "trade_p", "trade_sur", "op",
                                                                     "qc", "qc_eat", "qprov", "tiers", "stock_flows", "rel", "demo_out", "hh_groups", "hh_without", "hh_severe", "fill_basic", "fill_every", "pb", "net", "gross", "tax_w", "tax_cap", "tax_auto", "ben", "ben_p", "ubi", "gift", "give", "rt_in", "rt_out", "idle_p", "worked", "sold_share", "claimed", "rnd", "cap_units", "ref_wage", "ben_req")}
        if self.tick >= 0:
            self._record(locals())
        elif self.tick == -1:
            self._start_locals = locals()
        self.tick += 1

    # ------------------------------------------------------------ indicators
    def _record(self, v, provisional=False):
        c = self.cfg
        R = c.R
        h = self.history
        if self.provisional:          # the first real week replaces the provisional week 0
            for series in h.values():
                series.pop()
        self.provisional = provisional
        weeks = len(h["money_check"])

        def put(name, arr_r, world=None):
            arr_r = np.asarray(arr_r, float)
            if world is None:
                world = arr_r.sum()
            if len(h[name]) < weeks:      # an indicator first recorded later in the run: no values before it
                h[name][:0] = [np.full(R + 1, np.nan)] * (weeks - len(h[name]))
            h[name].append(np.append(arr_r, world))

        pop = self.N.sum(1)
        WI = c.WI
        humans_w = (self.N[:, WI] * self.part[:, WI]).sum(1)
        lab = v["lab"]
        put("agents", self.agents)
        put("robots", self.robots)
        put("agents_deployed", lab["agents_dep"])
        put("robots_deployed", lab["robots_dep"])
        # machines by role, counted where their owners live (feature worker-pops): robots at work per
        # physical work; agents per mental work, idle ones included in the role they last had
        Mi, Pi = np.where(c.mental)[0], np.where(~c.mental)[0]
        working = np.zeros((R, c.NW))
        working[:, Mi] = lab["dep_oj"].sum(1)
        working[:, Pi] = lab["robots_dep_w"]
        size = working.copy()
        prev = [h.get(f"machines.{c.machine_pops[j]}") for j in Mi]
        prev = np.stack([np.asarray(p[-1][:R], float) for p in prev], 1) if all(prev) else None
        size[:, Mi] = _roles_with_idle(working[:, Mi], self.agents, prev)
        for j, name in enumerate(c.machine_pops):
            put(f"machines.{name}", size[:, j])
            put(f"machine_working_share.{name}", np.where(size[:, j] > 0, working[:, j] / np.maximum(size[:, j], 1e-300), 1.0),
                working[:, j].sum() / max(size[:, j].sum(), 1e-300) if size[:, j].sum() > 0 else 1.0)
        put("robots_idle", np.maximum(self.robots - working[:, Pi].sum(1), 0))
        put("robots_unhoused", self.rob_unhoused)
        put("human_workforce", humans_w)
        plan = v["lab_plan"]
        for j, work in enumerate(c.works):
            # share of the work done that machines did
            Mj = lab["M"][:, j]
            done, want = Mj + lab["emp"][:, j], plan["D"][:, j]
            put(f"machine_share.{work}",
                np.where(done > 1e-12, Mj / np.maximum(done, 1e-12), 0.0),
                Mj.sum() / max(done.sum(), 1e-12) if done.sum() > 1e-12 else 0.0)
            # share of the planned work that got done (below 1: a labor shortage limits output)
            put(f"labor_fill.{work}", np.where(want > 0, np.minimum(done / np.maximum(want, 1e-12), 1), 1.0),
                min(done.sum() / max(want.sum(), 1e-12), 1.0))
        auto = self.agents + self.robots
        put("automated_share", auto / humans_w, auto.sum() / humans_w.sum())
        # unemployment (feature negotiated-wages): every hour not worked, in full-time people
        lf = self.N[:, WI].sum(1)
        unemp = (self.N[:, WI] * (1 - v["worked"])).sum(1)
        put("unemployment_rate", unemp / lf, unemp.sum() / lf.sum())
        put("unemployed", unemp)
        rnd = v.get("rnd")
        for j, (k, name) in enumerate(zip(WI, c.worker_pops)):
            n = self.N[:, k]
            mean = lambda x: (x * n).sum() / max(n.sum(), 1e-300)
            put(f"workers.{name}", n)
            put(f"employment_rate.{name}", v["worked"][:, j], mean(v["worked"][:, j]))
            put(f"hours_offered.{name}", self.offered[:, j], mean(self.offered[:, j]))
            unsold = 1 - v["sold_share"][:, j]
            put(f"underemployment.{name}", unsold, mean(unsold))
            put(f"retrains.{name}", v["rt_in"][:, j])
            work = c.works[j]
            for key, x in (("expected_wage", self.ask_exp[:, j] / self.wage0[:, j]), ("wage_concession", self.ask_con[:, j]),
                           ("wage_floor", (rnd["floor"][:, j] / self.pay[:, j]) if rnd else np.zeros(R))):
                put(f"{key}.{work}", x, mean(x))
        cons, pub_spent = v["cons"], v["pub_spent"]
        gdp = cons.sum(1) + pub_spent + v["inv_spent_cp"] + v["inv_spent_rb"] + v["rd_spent"]
        put("gdp", gdp)
        put("gdp_per_capita", gdp / (pop * K), gdp.sum() / (pop.sum() * K))
        # Real output: one unit of every good (and of work) is worth 1 credit at 2026 prices,
        # so final goods actually delivered, counted in units, are GDP at 2026 prices.
        # Real consumption counts what households actually consumed (eating purchases + pantry draws,
        # excluding pantry restocking), while real_gdp counts final market deliveries (matching gdp).
        F, nonlab = v["F"], ~c.is_labor
        real_hh_bought = (v["qc"].sum(1) * F)[:, nonlab].sum(1)
        real_cons = (v["qc_eat"].sum(1) * F)[:, nonlab].sum(1) + (self.hh_drawn.sum((1, 2)) if c.stock_on else 0.0)
        real_other = ((v["q_pub"] + v["q_inv"] + v["q_rd"]) * F)[:, nonlab].sum(1) + (v["rd_w"] * v["lab"]["f"]).sum(1)
        put("real_gdp", real_hh_bought + real_other)
        put("real_consumption", real_cons)
        wage = self.pay                      # this week's agreed wages
        W = self.N[:, WI] * self.part[:, WI]
        for j, work in enumerate(c.works):
            wj, Wj = wage[:, j] * c.prod_w[:, j], W[:, j]
            put(f"wage.{work}", wj, (wj * Wj).sum() / max(Wj.sum(), 1e-12))
            ij = wage[:, j] / self.wage0[:, j]
            put(f"wage_index.{work}", ij, (ij * Wj).sum() / max(Wj.sum(), 1e-12))
        labor_inc = v["gross"].sum(1)
        cap_inc = np.maximum(v["op"], 0)
        put("labor_income", labor_inc)
        put("capital_income", cap_inc)
        put("automation_income", v["agent_rev"] + v["robot_rev"])
        put("wage_share", labor_inc / np.maximum(labor_inc + cap_inc, 1e-12),
            labor_inc.sum() / max((labor_inc + cap_inc).sum(), 1e-12))
        net = v["net"]
        netp = np.maximum(net, 0)
        put("owner_income_share", netp[:, CAP] / np.maximum(netp.sum(1), 1e-12), netp[:, CAP].sum() / max(netp.sum(), 1e-12))
        put("owner_cash", self.M_cap)                    # feature owner-spending
        put("owner_cash_to_gdp", self.M_cap / np.maximum(gdp, 1e-12), self.M_cap.sum() / max(gdp.sum(), 1e-12))
        put("owner_spending", cons[:, CAP])
        # Gini over pop groups (per-capita net income, person weighted), per region and world
        def gini(inc, w):
            o = np.argsort(inc)
            inc, w = inc[o], w[o]
            if w.sum() <= 0 or (inc * w).sum() <= 0:
                return 0.0
            cw = np.cumsum(w) / w.sum()
            ci = np.cumsum(inc * w) / (inc * w).sum()
            prev_w = np.concatenate([[0], cw[:-1]])
            prev_i = np.concatenate([[0], ci[:-1]])
            return float(1 - ((cw - prev_w) * (ci + prev_i)).sum())
        pc = netp / np.maximum(self.N, 1e-9)
        g_r = [gini(pc[r], self.N[r]) for r in range(R)]
        put("gini", g_r, gini(pc.ravel(), self.N.ravel()))
        for k, name in enumerate(c.pop_types):
            put(f"income_per_person.{name}", pc[:, k] / K, (netp[:, k].sum() / max(self.N[:, k].sum(), 1e-9)) / K)
            put(f"wellbeing.{name}", self.wellbeing[:, k], (self.wellbeing[:, k] * self.N[:, k]).sum() / self.N[:, k].sum())
        # people (feature population)
        put("population", pop)
        put("children", self.age[:, :, 0].sum(1))
        put("working_age", self.age[:, :, 1].sum(1))
        put("retired", self.age[:, :, 2].sum(1))
        dep = self.age[:, :, [0, 2]].sum((1, 2))
        put("dependency_ratio", dep / np.maximum(self.age[:, :, 1].sum(1), 1e-300), dep.sum() / max(self.age[:, :, 1].sum(), 1e-300))
        put("population_vs_peak", pop / np.maximum(self.pop_peak, 1e-300), pop.sum() / max(self.pop_peak.sum(), 1e-300))
        do = v.get("demo_out")
        z = np.zeros(R)
        put("births", do["births"] if do else z)
        put("deaths", do["deaths"] if do else z)
        hard = do["hardship"] if do else z
        # deaths from hardship since 2026 (feature population): running total, and as a share of the 2026 population
        wk = 7 / 365.25
        tot = h["hardship_deaths_total"]
        if tot and np.isfinite(tot[-1][0]):
            prev = tot[-1][:R]
        else:                           # first week: start from its history
            old = [row[:R] for row in h["deaths_from_hardship"] if np.all(np.isfinite(row[:R]))]
            prev = np.sum(old, 0) * wk if old else z
        put("deaths_from_hardship", hard)
        total = prev + hard * wk
        pop0 = next((row[:R] for row in h["population"] if np.all(np.isfinite(row[:R]))), pop)
        put("hardship_deaths_total", total)
        put("hardship_deaths_share", total / np.maximum(pop0, 1e-300), total.sum() / max(pop0.sum(), 1e-300))
        le = do["life_expectancy"] if do else self.cfg.life_expectancy
        put("life_expectancy", le, (le * pop).sum() / pop.sum())
        # who goes short (feature going-without): people going without their basic needs
        for name, sh in (("going_without", v["hh_without"]), ("going_without_severe", v["hh_severe"])):
            x = (self.N * sh).sum(1)
            put(name, x / np.maximum(pop, 1e-300), x.sum() / max(pop.sum(), 1e-300))
            if name == "going_without":
                for k, pn in zip(WI, c.worker_pops):
                    put(f"going_without.{pn}", sh[:, k], (self.N[:, k] * sh[:, k]).sum() / max(self.N[:, k].sum(), 1e-300))
        wb_avg = (self.wellbeing * self.N).sum(1) / pop
        put("wellbeing", wb_avg, (self.wellbeing * self.N).sum() / pop.sum())
        self.wb_slow += 0.01 * (wb_avg - self.wb_slow)
        disc = np.clip((0.8 - wb_avg) / 0.8 + 3 * np.maximum(self.wb_slow - wb_avg, 0), 0, 1)
        put("discontent", disc, (disc * pop).sum() / pop.sum())
        financing = v["financing"]
        if financing is None:
            financing = dict.fromkeys((*fiscal.FLOWS, *fiscal.STOCKS), np.zeros(R))
            annual_gdp = gdp * 52 if provisional else v["annual_gdp"]
            financing.update(treasury_cash=np.maximum(self.M_gov, 0), legacy_debt=self.legacy_debt,
                             annual_gdp=annual_gdp, tax_scale=self.tax_scale.copy())
            if self.fiscal_active:
                financing["borrowing_headroom"] = fiscal.credit_available(self, annual_gdp, self.M_cap)
        revenue = v["gov_rev"] + financing["reserve_interest"]
        put("gov_revenue", revenue)
        put("gov_spending", v["gov_spend"])
        put("gov_transfers", v["transfers"])
        put("gov_balance", revenue - v["gov_spend"])
        for name, value in zip(fiscal.TAXES, (v["tax_w"].sum(1), v["tax_cap"],
                                              v["lab"]["agent_tax_work"], v["tax_robots"])):
            put(f"gov_{name}", value)
        for kind in ("requested", "actual"):
            for name, value in v[kind].items():
                put(f"gov_{kind}.{name}", value)
        financing["primary_balance"] = revenue - v["primary"]
        financing["funding_reduction"] = sum(v["requested"].values()) * (1 - v["scale"])
        for name, value in financing.items():
            if name == "tax_scale":
                put("gov_tax_scale", value, (value * gdp).sum() / max(gdp.sum(), 1e-12))
            else:
                put(f"gov_{name}", value)
        # public services people received (feature government), and their share of basic + everyday needs
        prov_val = (v["qprov"] * v["pb"][:, None, :]).sum((1, 2))
        need = (c.need_basic + c.need_everyday)[None, None, :] * self.N[:, :, None] * c.living_standard[:, None, None] \
            * c.class_mult[None, :, None] * K
        need_val = (need * v["pb"][:, None, :]).sum((1, 2))
        put("public_provision_per_person", prov_val / (pop * K), prov_val.sum() / (pop.sum() * K))
        put("public_share_of_needs", prov_val / np.maximum(need_val, 1e-12), prov_val.sum() / max(need_val.sum(), 1e-12))
        debt = fiscal.debt(self)
        put("gov_debt", debt)
        annual_gdp = financing["annual_gdp"]
        put("debt_to_gdp", debt / np.maximum(annual_gdp, 1e-9), debt.sum() / max(annual_gdp.sum(), 1e-9))
        pb = v["pb"]
        cpi = self._cpi(pb)
        put("cpi", cpi, (cpi * pop).sum() / pop.sum())
        cpis = h["cpi"]
        infl = cpis[-1] / cpis[max(0, len(cpis) - 53)] - 1                # vs. one year ago (less in the first year)
        put("inflation", infl[:R], infl[R])
        put("rd_spending", v["rd_spent"])
        for k in self.T:
            put(f"tech.{k}", self.T[k], self.T[k].max())
        put("capability.agents", self.phi_a, self.phi_a.max())        # general curves (difficulty 1)
        put("capability.robots", self.phi_r, self.phi_r.max())
        for j, work in enumerate(c.works):                              # per kind of work (feature worker-pops)
            put(f"capability.{work}", self.phi_w[:, j], self.phi_w[:, j].max())
        ca = v["lab"]["cost_a"]
        put("agent_cost_per_week", ca, (ca * self.agents).sum() / max(self.agents.sum(), 1e-12))
        inv, rdc = np.maximum(v["invest"], 0), v["rd_cap"]
        rs_r = np.where(inv > 1e-12, rdc / np.maximum(inv, 1e-12), v["rd_share_plan"])
        rs_w = rdc.sum() / inv.sum() if inv.sum() > 1e-12 else float(v["rd_share_plan"].mean())
        put("research_share", rs_r, rs_w)
        units = self.rd_units_last
        u, u0 = units.sum(1), self.rd_units0 if self.rd_units0 is not None else units.sum(1)
        put("research_units", u / np.maximum(u0, 1e-12), u.sum() / max(u0.sum(), 1e-12))   # feature researchers
        for j, k in enumerate(self.T):
            put(f"research_split.{k}", self.rd_split[:, j], units[:, j].sum() / max(units.sum(), 1e-12))
        b0 = self.bill0 if self.bill0 is not None else self.bill_s
        for j, k in enumerate(("mental", "physical", "inputs")):
            put(f"research_bill.{k}", self.bill_s[:, j] / np.maximum(b0[:, j], 1e-12),
                self.bill_s[:, j].sum() / max(b0[:, j].sum(), 1e-12))
        aout = self.qa * (c.prod_w * self.preg[:, c.WG])[:, c.mental].max(1)
        dep_w = lab["agents_dep"]                   # world: averaged over agents working in each region
        put("agent_output_per_week", aout, (aout * dep_w).sum() / dep_w.sum() if dep_w.sum() > 0 else aout.mean())
        be = self._building_efficiency(frozen=False)
        for b, name in enumerate(c.buildings):
            if c.has_lines[b]:              # warehouses store, they don't make anything
                put(f"capacity.{name}", self.cap[:, b] * be)
            put(f"buildings.{name}", self.buildings[:, b])
            put(f"buildings_derelict.{name}", self.derelicts[:, b])
            put(f"buildings_progress.{name}", self.build_progress[:, b])
        # owners' investment plan (feature owner-investment); none during the settle-in
        plan = None if provisional else self.inv_plan
        if plan is not None:
            for b, name in enumerate(c.buildings):
                put(f"target.{name}", plan["target"][:, b])
            put("target.robots", plan["target"][:, c.B])
            put("invest_use.rd", v["rd_cap"])
            put("invest_use.maintenance", plan["maintenance"])
            put("invest_use.buildings", plan["funded"][:, : c.B].sum(1))
            put("invest_use.robots", plan["funded"][:, c.B])
            put("invest_use.unspent", plan["unspent"])
            put("owner_surplus", v["own_surplus"])
            put("philanthropy", v["give"])
        else:       # settle-in rule (the provisional week 0): targets are today's stock, nothing unspent
            for b, name in enumerate(c.buildings):
                put(f"target.{name}", self.buildings[:, b] + self.build_progress[:, b])
            put("target.robots", self.robots)
            cp = v["cp_val"].sum(1)
            maint = np.minimum(v["maint_val"].sum(1), cp)
            put("invest_use.rd", v["rd_cap"])
            put("invest_use.maintenance", maint)
            put("invest_use.buildings", cp - maint)
            put("invest_use.robots", v["rb_val"])
            put("invest_use.unspent", np.zeros(R))
            put("owner_surplus", v["own_surplus"])
            put("philanthropy", v["give"])
        # stocks and storage (feature stockpiling)
        st = self._storage()
        held = self.stock_comm + self.stock_hh.sum(1)
        D_, Din_ = v["D"], v["Din"]
        used_wk = Din_ * v["Fin"] + (D_ - Din_) * v["F"]
        use = np.where(c.stock_trade[None, :], self.use_s, used_wk) if self.use_s is not None else used_wk
        for gi in np.where(c.storable)[0]:
            gname = c.goods[gi]
            put(f"stock_comm.{gname}", self.stock_comm[:, gi])
            if c.pantry[gi]:
                put(f"stock_hh.{gname}", self.stock_hh[:, :, gi].sum(1))
            u = use[:, gi]
            put(f"stock_weeks.{gname}", np.where(u > 1e-12, held[:, gi] / np.maximum(u, 1e-12), 0.0),
                held[:, gi].sum() / u.sum() if u.sum() > 1e-12 else 0.0)
        put("storage_comm_cap", st["comm"])
        put("storage_comm_used", self._comm_used())
        put("storage_hh_cap", st["hh"])
        put("storage_hh_used", self.stock_hh.sum((1, 2)))
        for gi, gname in enumerate(c.goods):
            if c.is_labor[gi]:
                continue
            world = self.pg[gi] if c.is_global[gi] else float((pb[:, gi] * pop).sum() / pop.sum())
            put(f"price.{gname}", pb[:, gi], world)
            put(f"supply.{gname}", v["S"][:, gi])
            put(f"demand.{gname}", v["D"][:, gi])
        Fin, Din = v["Fin_plan"], v["Din_plan"]
        for gi, gname in enumerate(c.goods):
            if c.is_labor[gi]:
                continue
            wd = Din[:, gi].sum()
            put(f"producer_fill.{gname}", Fin[:, gi], (Fin[:, gi] * Din[:, gi]).sum() / wd if wd > 0 else 1.0)
        Q = v["Q"]
        for l, (bn, out) in enumerate(c.lines):
            if c.multi_output[l]:
                put(f"output.{bn}.{out}", Q[:, l])
        # trade (feature industry-and-trade-view): net, at world prices
        if "trade_q" in v:
            tq, tp = v["trade_q"], v["trade_p"]
            ex = (np.maximum(tq, 0) * tp).sum(1)
            im = (np.maximum(-tq, 0) * tp).sum(1)
            put("exports", ex)
            put("imports", im)
            put("trade_balance", ex - im)
            for k, gi in enumerate(np.where(c.is_global)[0]):
                put(f"net_exports.{c.goods[gi]}", tq[:, k])
        put("money_check", np.zeros(R), self.total_money() - self.money0)
        if not provisional:
            self._check_events()

    def _check_events(self):
        c = self.cfg
        h = self.history
        if len(h["gdp"]) < 2:
            return
        for ev in self.cfg.events:
            series = h.get(ev["metric"])
            if series is None or len(series) < 2:     # e.g. an indicator not recorded yet
                continue
            cur, prev = series[-1], series[-2]
            targets = []
            if ev["scope"] in ("region", "both"):
                targets += [(i, c.regions[i], f" in {c.region_names[i]}") for i in range(c.R)]
            if ev["scope"] in ("global", "both"):
                targets.append((c.R, None, " worldwide"))
            for idx, region, where in targets:
                for th in ev["thresholds"]:
                    key = (ev["id"], region, th)
                    if key in self._fired:
                        continue
                    up = ev["direction"] == "up"
                    crossed = (prev[idx] < th <= cur[idx]) if up else (prev[idx] > th >= cur[idx])
                    if crossed:
                        self._fired.add(key)
                        msg = ev["message"].format(value=cur[idx], threshold=th, where=where)
                        self.events.append({"tick": self.tick, "date": self.date.isoformat(), "id": ev["id"],
                                            "region": region, "threshold": th, "value": float(cur[idx]),
                                            "message": msg})

    # -------------------------------------------------------------- helpers
    @property
    def date(self):
        return self.cfg.date_of(max(self.tick, 0))

    @property
    def finished(self) -> bool:
        return self.tick > self.cfg.end_tick

    def series(self, metric: str, region: str | None = None) -> np.ndarray:
        idx = self.cfg.R if region is None else self.cfg.ri[region]
        return np.array([x[idx] for x in self.history[metric]])

    def latest(self, metric: str, region: str | None = None) -> float:
        idx = self.cfg.R if region is None else self.cfg.ri[region]
        return float(self.history[metric][-1][idx])
