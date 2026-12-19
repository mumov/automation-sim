"""Batch runner: play a whole game headless and write indicators + charts.

    python -m sim.run --until 2050 --out out/baseline
    python -m sim.run --policy policies/robot_tax.yaml --out out/robot_tax

A policy file is YAML: a list of {tick or date, changes: [{lever, value, key?, region?}]}.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import time
from pathlib import Path

import numpy as np
import yaml

from .config import Config
from .levers import LeverChange
from .world import World

SUMMARY_METRICS = [
    "automated_share", "agents", "robots", "unemployment_rate", "gdp", "gdp_per_capita",
    "wage.knowledge_work", "wage.manual_work", "wage_share", "owner_income_share", "gini", "wellbeing",
    "discontent", "debt_to_gdp", "cpi", "tech.agent", "tech.robot", "capability.agents", "capability.robots",
]


def load_policy(path: str | None, cfg: Config) -> dict[int, list[LeverChange]]:
    if not path:
        return {}
    items = yaml.safe_load(Path(path).read_text()) or []
    out: dict[int, list[LeverChange]] = {}
    for it in items:
        if "date" in it:
            d = dt.date.fromisoformat(str(it["date"]))
            tick = max(0, (d - cfg.start_date).days // 7)
        else:
            tick = int(it.get("tick", 0))
        out.setdefault(tick, []).extend(LeverChange.from_dict(ch) for ch in it["changes"])
    return out


def run(until_year: int = 2050, policy: str | None = None, seed: int = 1, cfg: Config | None = None,
        scenario: str | None = None) -> World:
    cfg = cfg or Config(scenario=scenario)
    plan = load_policy(policy, cfg)
    w = World(cfg, seed=seed)
    end = min(cfg.end_tick, (dt.date(until_year, 12, 31) - cfg.start_date).days // 7)
    while w.tick <= end:
        w.step(plan.get(w.tick, ()))
    return w


def write_csv(w: World, path: Path) -> None:
    cfg = w.cfg
    cols = ["world"] + cfg.regions
    metrics = sorted(w.history)
    with open(path, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["tick", "date", "metric"] + cols)
        n = len(w.history["gdp"])
        for t in range(n):
            date = cfg.date_of(t).isoformat()
            for m in metrics:
                row = w.history[m][t]
                wr.writerow([t, date, m] + [f"{row[-1]:.6g}"] + [f"{x:.6g}" for x in row[:-1]])


def summary(w: World) -> str:
    cfg = w.cfg
    n = len(w.history["gdp"])
    years = sorted({cfg.date_of(t).year for t in range(n)})
    pick = [y for y in years if y in (2026, 2030, 2035, 2040, 2045, 2050)]
    idx = {y: max(t for t in range(n) if cfg.date_of(t).year == y) for y in pick}
    lines = ["metric".ljust(22) + "".join(str(y).rjust(11) for y in pick)]
    for m in SUMMARY_METRICS:
        s = w.series(m)
        lines.append(m.ljust(22) + "".join(f"{s[idx[y]]:11.4g}" for y in pick))
    lines.append("")
    lines.append(f"events: {len(w.events)}")
    for e in w.events[:60]:
        lines.append(f"  {e['date']}  {e['message']}")
    return "\n".join(lines)


def plot(w: World, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cfg = w.cfg
    n = len(w.history["gdp"])
    years = np.array([2026 + t / 52.18 for t in range(n)])
    panels = [
        ("Agents and robots (millions)", ["agents", "robots", "human_workforce"], None, "log"),
        ("Automated share of human workforce", ["automated_share"], "regions", "log"),
        ("Unemployment rate", ["unemployment_rate"], "regions", None),
        ("GDP (bn credits / week)", ["gdp"], "regions", None),
        ("Wage index (2026 = 1)", [f"wage_index.{x}" for x in w.cfg.works], None, None),
        ("Income shares", ["wage_share", "owner_income_share"], None, None),
        ("Wellbeing", [f"wellbeing.{p}" for p in w.cfg.pop_types], None, None),
        ("Technology", ["tech.agent", "tech.robot", "tech.production"], None, None),
        ("Capability (share of work automatable)", [f"capability.{x}" for x in w.cfg.works], None, None),
        ("Prices", ["cpi", "price.compute", "price.energy", "price.chips", "price.food"], None, "log"),
        ("Capacity: data centres & factories", ["capacity.data_centre", "capacity.factory", "capacity.chip_fab", "capacity.power_plant"], None, "log"),
        ("Government debt / GDP", ["debt_to_gdp"], "regions", None),
    ]
    fig, axes = plt.subplots(4, 3, figsize=(18, 17))
    for ax, (title, metrics, mode, scale) in zip(axes.ravel(), panels):
        if mode == "regions":
            m = metrics[0]
            arr = np.array(w.history[m])
            for i, name in enumerate(cfg.region_names):
                ax.plot(years, arr[:, i], lw=1, label=name)
            ax.plot(years, arr[:, -1], lw=2.5, color="black", label="World")
        else:
            for m in metrics:
                ax.plot(years, w.series(m), lw=1.8, label=m.split(".")[-1])
        if scale == "log":
            ax.set_yscale("log")
        ax.set_title(title)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=80)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--until", type=int, default=2050)
    ap.add_argument("--policy")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--scenario", help="start-of-game scenario from data/params.yaml `scenarios` (feature owner-spending)")
    ap.add_argument("--out", default="out/run")
    ap.add_argument("--no-plot", action="store_true")
    ap.add_argument("--report", action="store_true", help="also write report.md and report.json (feature run-report)")
    ap.add_argument("--resolution", default="year", help="report resolution: year, quarter, month or week")
    a = ap.parse_args()
    t0 = time.time()
    w = run(a.until, a.policy, a.seed, scenario=a.scenario)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(w, out / "indicators.csv")
    (out / "events.json").write_text(json.dumps(w.events, indent=1))
    s = summary(w)
    (out / "summary.txt").write_text(s)
    if not a.no_plot:
        plot(w, out / "overview.png")
    if a.report:
        from . import report
        rep = report.build(w, a.resolution)
        (out / "report.md").write_text(report.to_markdown(rep))
        (out / "report.json").write_text(json.dumps(rep))
    print(s)
    print(f"\n{len(w.history['gdp'])} weeks simulated in {time.time() - t0:.1f}s -> {out}/")


if __name__ == "__main__":
    main()
