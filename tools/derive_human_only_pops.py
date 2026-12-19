"""One-off derivation of the 2026 service worker and artisan pops (feature human-only-work).

Run against the data *before* the split (commit 50a0f5e, where medical centres and service hubs
still use only knowledge and manual work and luxury goods use manual work for their craft share):

    git stash/checkout 50a0f5e -- data && .venv/bin/python tools/derive_human_only_pops.py

For each region it measures the 2026 work each production line buys and moves:
- into service work: the knowledge and manual work of medical centres and service hubs above the
  0.05 / 0.05 (administration / janitors and repairs) that stays;
- into artisan work: 0.35 of the 0.40 manual work in luxury goods.
People move with the work, at their own pop's 2026 wage, so a pop's share of people shrinks by the
share of its work that moved. Service workers' wage is the cost-preserving blend of the wages they bring.
Prints the YAML for data/pops.yaml.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sim import Config, World  # noqa: E402

KEEP = {"medical_centre": (0.05, 0.05), "service_hub": (0.05, 0.05)}   # knowledge, manual that stay
ARTISAN, LUX_MANUAL = 0.35, 0.40


def main():
    c = Config()
    w = World(c)
    u0 = c.params["production"]["calibration_utilization"]
    x = np.stack([w.cap[:, c.line_building[l]] * w.mix[:, l] for l in range(c.L)], 1) * u0
    A = w._coefs()
    kw, mw = c.gi["knowledge_work"], c.gi["manual_work"]
    use_k, use_m = x * A[:, :, kw], x * A[:, :, mw]            # (R, L) work units bought
    mk = np.zeros(c.R)
    mm = np.zeros(c.R)
    ma = np.zeros(c.R)
    for l, (bn, g) in enumerate(c.lines):
        if bn in KEEP:
            k0, m0 = c.A0[l, kw], c.A0[l, mw]
            mk += use_k[:, l] * (1 - KEEP[bn][0] / k0)
            mm += use_m[:, l] * (1 - KEEP[bn][1] / m0)
        if g == "luxury_goods":
            ma += use_m[:, l] * ARTISAN / LUX_MANUAL
    fk = mk / use_k.sum(1)                 # share of knowledge work (and workers) that moves
    fm = mm / use_m.sum(1)
    fa = ma / use_m.sum(1)
    j_k, j_m = c.worker_pops.index("knowledge_workers"), c.worker_pops.index("manual_workers")
    sh_k, sh_m = c.worker_share[:, j_k], c.worker_share[:, j_m]
    pk, pm = c.prod_w[:, j_k], c.prod_w[:, j_m]
    serv = sh_k * fk + sh_m * fm
    art = sh_m * fa
    wage_s = (sh_k * fk * pk + sh_m * fm * pm) / serv
    r2 = lambda a, n=4: "[" + ", ".join(f"{v:.{n}f}" for v in a) + "]"
    print("# moved shares  knowledge:", r2(fk, 3), " manual:", r2(fm, 3), " artisan:", r2(fa, 5))
    print("knowledge_workers share:", r2(sh_k * (1 - fk)))
    print("service_workers share:  ", r2(serv))
    print("service_workers output_per_worker:", "[" + ", ".join(f"{v:.0f}" for v in wage_s) + "]")
    print("artisans share:         ", r2(art, 5))
    print("artisans output_per_worker:", "[" + ", ".join(f"{v:.0f}" for v in pm) + "]")
    world_k = (w.N[:, 1 + j_k] * fk).sum()
    world_m = (w.N[:, 1 + j_m] * fm).sum()
    print(f"# world: service workers come {world_k / (world_k + world_m):.0%} from knowledge workers")


if __name__ == "__main__":
    main()
