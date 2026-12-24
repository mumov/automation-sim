"""Run report (feature run-report): everything about a game in one file, as Markdown or JSON.

    report = build(world, resolution="year")   # dict, JSON-ready
    text = to_markdown(report)

The history is sampled at the first week of each period (year, quarter, month or
every week), plus the last week reached.
"""
from __future__ import annotations

import datetime as dt
import math
from pathlib import Path

import numpy as np
import yaml

from .version import code_version
from .world import World

ROOT = Path(__file__).resolve().parent.parent
RESOLUTIONS = ("year", "quarter", "month", "week")
UNITS_NOTE = ("People and machines are in millions; money and goods in billions of credits per week "
              "(bn credits / week); one unit of any good is worth 1 credit at 2026 prices, so 2026 prices are 1. "
              "Each indicator's own unit is listed under 'Indicator descriptions'. Region columns are the "
              "regions' values; the 'world' column is formed as each description says (a sum, an average, ...).")


# ------------------------------------------------------------------ helpers
def _num(x):
    """JSON-safe float (NaN and infinity become None)."""
    x = float(x)
    return x if math.isfinite(x) else None


def _metric_docs() -> list[tuple[str, dict]]:
    d = yaml.safe_load((ROOT / "data" / "metrics.yaml").read_text())["metrics"]
    return list(d.items())


def _doc_for(name: str, docs) -> tuple[str, dict] | None:
    for key, d in docs:                       # an exact name wins over a family
        if key == name:
            return key, d
    for key, d in docs:
        if "*" in key:
            pre, post = key.split("*", 1)
            if name.startswith(pre) and name.endswith(post) and len(name) > len(pre) + len(post):
                return key, d
    return None


def _known_issues() -> str:
    """The open known issues from the wiki page (without the 'Fixed' list)."""
    p = ROOT / "docs" / "design" / "known-issues.md"
    if not p.exists():
        return ""
    text = p.read_text()
    text = text.split("\n## Fixed", 1)[0]
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip()


def sample_ticks(w: World, resolution: str = "year") -> list[int]:
    """Week indices: the first week of each period, plus the last week reached."""
    if resolution not in RESOLUTIONS:
        raise ValueError(f"resolution must be one of {', '.join(RESOLUTIONS)}")
    n = len(w.history["gdp"])
    if n == 0:
        return []
    if resolution == "week":
        return list(range(n))

    def key(t):
        d = w.cfg.date_of(t)
        if resolution == "year":
            return d.year
        if resolution == "quarter":
            return d.year, (d.month - 1) // 3
        return d.year, d.month

    ticks, last = [], None
    for t in range(n):
        k = key(t)
        if k != last:
            ticks.append(t)
            last = k
    if ticks[-1] != n - 1:
        ticks.append(n - 1)
    return ticks


# ------------------------------------------------------------------ checks
def checks(w: World) -> list[dict]:
    """The checks the tests run on the baseline, applied to this game.
    status: pass, flag (worth a look), info (for reading) or not yet (too early to tell)."""
    c, h = w.cfg, w.history
    out = []
    n = len(h["gdp"])
    if n == 0:
        return [{"check": "game started", "status": "not yet", "detail": "No week simulated yet."}]

    def series(m, i=None):
        return np.array([x[c.R if i is None else i] for x in h[m]])

    # money
    drift = np.abs(series("money_check")).max()
    lim = 1e-9 * max(abs(w.money0), 1.0)
    out.append({"check": "money is conserved", "status": "pass" if drift < lim else "flag",
                "detail": f"largest drift of the total money since the start: {drift:.3g} bn credits "
                          f"(limit {lim:.3g}, total money {w.money0:.4g})"})
    # impossible values
    bad = [m for m, rows in h.items() if not np.isfinite(np.array(rows, float)).all()]
    neg = []
    for name, arr in (("people", w.N), ("hours worked", w.worked), ("capacity", w.cap), ("robots", w.robots),
                      ("buildings", w.buildings), ("derelicts", w.derelicts),
                      ("build_progress", w.build_progress), ("repair_progress", w.repair_progress),
                      ("wear", w.wear), ("derelict_decay", w.derelict_decay)):
        if (np.asarray(arr) < 0).any():
            neg.append(name)
    if (w.wear >= 1.0).any() or (w.derelict_decay >= 1.0).any():
        neg.append("wear/decay >= 1")
    if (w.pg <= 0).any() or (w.preg <= 0).any():
        neg.append("prices")
    if (w.agents <= 0).any():
        neg.append("agents")
    if (w.worked > 1 + 1e-9).any():
        neg.append("more hours worked than people have")
    out.append({"check": "no impossible values", "status": "pass" if not bad and not neg else "flag",
                "detail": ("no NaN or infinite values; no negative people, capacity, machines or prices"
                           if not bad and not neg else
                           f"non-finite indicators: {bad or 'none'}; impossible state: {neg or 'none'}")})
    # jumps
    main = ["unemployment_rate", "wellbeing", "cpi", "gdp", "real_gdp", "agents", "robots", "gov_balance"]
    jumps = []
    for m in main:
        s = series(m)
        if len(s) < 2:
            continue
        rel = np.abs(np.diff(s)) / np.maximum(np.abs(s[:-1]), 1e-9)
        if m in ("unemployment_rate", "wellbeing"):
            rel = np.abs(np.diff(s))          # shares: change in points
        if m == "gov_balance":
            rel = np.abs(np.diff(s)) / max(np.abs(series("gdp")).max(), 1e-9)
        t = int(np.argmax(rel))
        jumps.append({"indicator": m, "week": t + 1, "date": c.date_of(t + 1).isoformat(),
                      "from": _num(s[t]), "to": _num(s[t + 1]), "change": _num(rel[t])})
    jumps.sort(key=lambda j: -(j["change"] or 0))
    out.append({"check": "largest week-to-week jumps (world)", "status": "info",
                "detail": "relative change (unemployment and wellbeing: change in points; government balance: "
                          "change against the largest weekly GDP)", "jumps": jumps})
    # hidden labor shortages (planned labor demand)
    worst = []
    for i, r in enumerate(c.regions):
        for kind in c.works:
            m = f"labor_fill.{kind}"
            if m not in h:
                continue
            run_len = longest = 0
            for v in series(m, i) < 0.5:
                run_len = run_len + 1 if v else 0
                longest = max(longest, run_len)
            worst.append((longest, r, kind))
    if worst:
        longest, r, kind = max(worst)
        out.append({"check": "no hidden labor shortages", "status": "pass" if longest <= 26 else "flag",
                    "detail": (f"longest run below half the planned work: {longest} week{'' if longest == 1 else 's'} ({r}, {kind.replace('_', ' ')}); "
                               if longest else "no region ever did less than half its planned work; ") + "limit 26 weeks"})
    # wellbeing swings after 2040
    t0 = 14 * 52
    if n > t0 + 52:
        sw = []
        for i, r in enumerate(c.regions):
            wb = series("wellbeing", i)[t0:]
            d = np.abs(wb[52:] - wb[:-52])
            k = int(np.argmax(d))
            sw.append((float(d[k]), r, c.date_of(t0 + k).isoformat(), c.date_of(t0 + k + 52).isoformat()))
        top = max(sw)
        # information only: a region can really collapse within a year in a crisis (week-to-week
        # whiplash is caught by the labor-fill and jump checks)
        out.append({"check": "wellbeing swings (after 2040)", "status": "info",
                    "detail": f"largest change within one year: {top[0]:.3f} in {top[1]}, {top[2]} to {top[3]}",
                    "by_region": {r: _num(v) for v, r, _, _ in sw}})
    else:
        out.append({"check": "wellbeing swings (after 2040)", "status": "not yet",
                    "detail": "the game hasn't reached 2041"})
    # research limits (feature research)
    if "research_share" in h:
        ip = c.params["investment"]
        rs = np.array(h["research_share"], float)[1:, : c.R] if n > 1 else np.array(h["research_share"], float)[:, : c.R]
        lo, hi = float(rs.min()), float(rs.max())
        ok = lo >= ip["rd_min"] - 1e-6 and hi <= ip["rd_max"] + 1e-6   # 2026 shares differ by region (feature researchers)
        out.append({"check": "research within its limits", "status": "pass" if ok else "flag",
                    "detail": f"research as a share of owners' investment, all regions and weeks: {lo:.4f} to "
                              f"{hi:.4f}; expected between {ip['rd_min']} and {ip['rd_max']}"})
    return out


# ------------------------------------------------------------------ build
def build(w: World, resolution: str = "year") -> dict:
    c, h = w.cfg, w.history
    ticks = sample_ticks(w, resolution)
    docs = _metric_docs()
    n = len(h["gdp"])
    group_order = []
    for _, d in docs:
        if d["group"] not in group_order:
            group_order.append(d["group"])
    indicators = {}
    for name in sorted(h):
        m = _doc_for(name, docs)
        key, d = m if m else (None, {})
        indicators[name] = {"group": d.get("group", "Other"), "description": d.get("description"),
                            "unit": d.get("unit"), "world": d.get("world"), "documented_as": key}
    names = sorted(h, key=lambda m: (group_order.index(indicators[m]["group"])
                                     if indicators[m]["group"] in group_order else 99, m))
    series = {}
    for m in names:
        rows = h[m]
        series[m] = {r: [_num(rows[t][i]) for t in ticks] for i, r in enumerate(c.regions)}
        series[m]["world"] = [_num(rows[t][c.R]) for t in ticks]
    levers = w.describe_levers()
    keep = ("lever", "description", "unit", "global", "overrides", "tax_auto", "tax_scale", "effective")
    tax_mode = {r: ("auto" if bool(w.tax_auto[i]) else "manual") for i, r in enumerate(c.regions)}
    return {
        "about": {
            "title": "Automation Sim run report",
            "description": "A simulation of the world economy from 2026 to 2050 in which AI agents and robots "
                           "take over knowledge work and manual work. Seven regions; weekly steps.",
            "generated": dt.datetime.now().isoformat(timespec="seconds"),
            "game_date": w.date.isoformat(),
            "weeks_played": 0 if getattr(w, "provisional", False) else n,   # week 0 is provisional until played
            "end_date": c.end_date.isoformat(),
            "finished": bool(w.finished),
            "seed": w.seed,
            "data_version": c.data_hash,
            "code_version": code_version(),
            "regions": {r: c.region_names[i] for i, r in enumerate(c.regions)},
            "resolution": resolution,
            "units": UNITS_NOTE,
        },
        "known_issues": _known_issues(),
        "policy": {"levers": [{k: v for k, v in d.items() if k in keep} for d in levers],
                   "tax_mode": tax_mode,
                   "action_log": [{**a, "date": c.date_of(a["tick"]).isoformat() if a.get("tick", -1) >= 0 else None}
                                  for a in w.action_log]},
        "checks": checks(w),
        "events": list(w.events),
        "indicators": indicators,
        "history": {"weeks": ticks, "dates": [c.date_of(t).isoformat() for t in ticks], "series": series},
        "rules": c.rules_text(),
    }


# ------------------------------------------------------------------ markdown
def _fmt(x, *, digits=4) -> str:
    if x is None:
        return "–"
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e5:
        return f"{x:,.0f}"
    if a >= 1:
        return f"{x:.{digits}g}"
    return f"{x:.3g}"


def _value(v) -> str:
    if isinstance(v, dict):
        return ", ".join(f"{k} {_fmt(x) if isinstance(x, (int, float)) else x}" for k, x in v.items())
    return _fmt(v) if isinstance(v, (int, float)) else str(v)


def to_markdown(rep: dict) -> str:
    a = rep["about"]
    L = [f"# {a['title']}", "",
         "## About this file", "",
         a["description"], "",
         f"- Game date reached: {a['game_date']} (the game runs to {a['end_date']}); weeks played: {a['weeks_played']}"
         + (" (finished)" if a["finished"] else ""),
         f"- Seed: {a['seed']}; data version: {a['data_version']}; code version: {a['code_version'] or 'unknown'}",
         f"- Generated: {a['generated']}; history resolution: {a['resolution']} (first week of each period, plus the last week reached)",
         "- Regions: " + ", ".join(f"{k} ({v})" for k, v in a["regions"].items()),
         f"- Units: {a['units']}", ""]
    L += ["## Known issues", "", "Problems in the model that are already known:", "", rep["known_issues"] or "(none listed)", ""]
    # policy
    L += ["## Policy", "", "### Levers", "", "| Lever | Value (global) | Per-region overrides | Unit |", "|---|---|---|---|"]
    for d in rep["policy"]["levers"]:
        ov = "; ".join(f"{r}: {_value(v)}" for r, v in d["overrides"].items()) or "–"
        L.append(f"| `{d['lever']}` | {_value(d['global'])} | {ov} | {d['unit']} |")
    tax_mode = rep["policy"].get("tax_mode")
    if tax_mode:
        modes = set(tax_mode.values())
        if len(modes) == 1:
            mode = next(iter(modes))
            L += ["", f"Income tax mode: `{mode}` (all regions)."]
        else:
            detail = ", ".join(f"{r}: `{m}`" for r, m in tax_mode.items())
            L += ["", f"Income tax mode: {detail}."]
    L += ["", "### Lever changes during the game", ""]
    log = rep["policy"]["action_log"]
    if log:
        L += ["| Week | Date | Change |", "|---|---|---|"]
        for e in log:
            if e.get("action") == "tax_mode":
                where = e.get("region") or "world"
                rest = f"tax_mode {e.get('mode')} ({where})"
            else:
                rest = ", ".join(f"{k} {v}" for k, v in e.items() if k not in ("tick", "date") and v is not None)
            L.append(f"| {e.get('tick')} | {e.get('date') or 'before the start'} | {rest} |")
    else:
        L.append("None: the levers kept their starting values.")
    L.append("")
    # checks
    L += ["## Automatic checks", "", "| Check | Result | Details |", "|---|---|---|"]
    for ch in rep["checks"]:
        L.append(f"| {ch['check']} | {ch['status']} | {ch['detail']} |")
    for ch in rep["checks"]:
        if "jumps" in ch:
            L += ["", "Largest week-to-week jumps (world):", "", "| Indicator | Week | Date | From | To | Change |",
                  "|---|---|---|---|---|---|"]
            for j in ch["jumps"]:
                L.append(f"| {j['indicator']} | {j['week']} | {j['date']} | {_fmt(j['from'])} | {_fmt(j['to'])} | {_fmt(j['change'])} |")
    L.append("")
    # events
    L += ["## Events", ""]
    if rep["events"]:
        L += ["| Week | Date | Region | Event |", "|---|---|---|---|"]
        for e in rep["events"]:
            L.append(f"| {e['tick']} | {e['date']} | {e.get('region') or 'world'} | {e['message']} |")
    else:
        L.append("No events yet.")
    L.append("")
    # indicator descriptions
    L += ["## Indicator descriptions", "", "| Indicator | Group | Description | Unit | World value |", "|---|---|---|---|---|"]
    seen = set()
    for name, d in rep["indicators"].items():
        key = d["documented_as"] or name
        if key in seen:
            continue
        seen.add(key)
        L.append(f"| `{key}` | {d['group']} | {d['description'] or ''} | {d['unit'] or ''} | {d['world'] or ''} |")
    L.append("")
    # history
    hist = rep["history"]
    regions = list(rep["about"]["regions"])
    cols = regions + ["world"]
    yearly = a["resolution"] == "year"
    digits = 3 if yearly else 4
    labels = [d[:4] if yearly and k < len(hist["dates"]) - 1 else d for k, d in enumerate(hist["dates"])]
    L += ["## History", "",
          "One table per indicator; columns are regions and the world. "
          + ("Rows are years (the first week of the year), and the last row is the last week reached."
             if yearly else f"Rows are the first week of each {a['resolution']}, and the last week reached."), ""]
    if yearly:
        L += ["Yearly values are rounded to three significant digits, with large counts shown as whole numbers.", ""]
    group = None
    for name, s in hist["series"].items():
        g = rep["indicators"][name]["group"]
        if g != group:
            L += [f"### {g}", ""]
            group = g
        unit = rep["indicators"][name]["unit"]
        L += [f"#### {name}" + (f" ({unit})" if unit else ""), ""]
        cells = {_fmt(s[cname][k], digits=digits) for cname in cols for k in range(len(labels))}
        if len(cells) == 1:                     # the same value everywhere: one line instead of a table
            L += [f"The same in every region and every row: {cells.pop()}.", ""]
            continue
        # Leading and trailing bars are optional in Markdown tables.
        L += ["Date|" + "|".join(cols), "|".join(["---"] * (len(cols) + 1))]
        for k, date in enumerate(labels):
            L.append(f"{date}|" + "|".join(_fmt(s[cname][k], digits=digits) for cname in cols))
        L.append("")
    L += ["## How the model works", "", "The model's rules, as the game describes them (`GET /api/rules`):", "", "```text",
          rep["rules"].rstrip(), "```", ""]
    return "\n".join(L)
