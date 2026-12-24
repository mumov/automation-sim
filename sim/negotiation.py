"""One market for one kind of work: repeated offers and midpoint trades (feature negotiated-wages).

Pure functions with no knowledge of the world. Sellers and buyers are mirror images, so both use
the same offer and learning rules with `side` set to SELL or BUY. Arrays are participant x price
point. Prices and private limits are per hour on one tax basis; limits never leave their owner.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SELL, BUY = 1.0, -1.0


@dataclass(frozen=True)
class Rules:
    """How participants spread, revise and concede (data/params.yaml, negotiation.rules). Rates are shares per week."""
    spread: float = 0.05          # distance between neighbouring individual prices, share of the price
    weights: tuple = (0.10, 0.25, 0.55, 0.07, 0.03)   # hours from 2 spreads easier to 2 spreads better than expected
    split: int = 3                # each share is spread evenly over this many prices around its own, so a small gap
                                  # between two sides' expectations loses few trades instead of a whole share
    steps: int = 4                # rungs between the expected price and the private limit
    concede_slow: float = 0.03    # share of the way to the limit given up after a week without trades: ample reserves
    concede_fast: float = 0.35    # ... and with none
    relax: float = 0.25           # share of a concession withdrawn after a week that sold everything
    learn_slow: float = 0.05      # weight of one week's evidence in the expected price: ample reserves
    learn_fast: float = 0.15      # ... and with none
    miss: float = 0.10            # how far the expected price seems off after a week without trades
    patience: float = 4.0         # weeks of reserves at which urgency has fallen to 1/e


@dataclass
class Fills:
    """What one side sees after a round: its own hours traded and their value, per price point."""
    hours: np.ndarray
    value: np.ndarray


def weeks_covered(held, weekly):
    """How many weeks what a participant holds would last at what it needs each week: a pop's savings and
    pantry against its basic needs, an employer's stock against the output its customers take."""
    return np.maximum(held, 0) / np.maximum(weekly, 1e-300)


def least_accepted(benefit, tax, minimum):
    """The lowest wage for an hour that beats the benefit for the same hour after tax and respects the minimum wage."""
    return np.maximum(benefit / np.maximum(1 - tax, 1e-12), minimum)


def urgency(reserve_weeks, rules: Rules):
    """1 with no reserves, falling towards 0 as they grow."""
    return np.exp(-np.maximum(np.asarray(reserve_weeks, float), 0.0) / rules.patience)


def offers(expected, limit, concession, hours, side, rules: Rules):
    """Prices and hours (n, points) each participant submits. The average moves in a straight line from the
    expected price to the private limit as concession goes from 0 to 1, and no offer passes the limit."""
    expected, limit, c, hours = (np.asarray(x, float)[:, None, None] for x in
                                 np.broadcast_arrays(np.atleast_1d(expected), limit, concession, hours))
    start = side * np.maximum(side * expected, side * limit)
    n = rules.steps
    k = np.arange(n + 1)[None, :, None]
    comb = np.cumprod(np.concatenate([[1.0], (n - np.arange(n)) / (np.arange(n) + 1)]))[None, :, None]
    rung_w = comb * c ** k * (1 - c) ** (n - k)
    w = np.repeat(np.asarray(rules.weights, float), rules.split)
    tilt = 1 + side * rules.spread * ((np.arange(len(w)) + 0.5) / rules.split - len(rules.weights) / 2)
    price = (start + (limit - start) * k / n) * tilt[None, None, :]
    price = side * np.maximum(side * price, side * limit)
    q = hours * rung_w * (w / w.sum())[None, None, :]
    m = len(price)
    return price.reshape(m, -1), np.broadcast_to(q, price.shape).reshape(m, -1).copy()


def bids(expected, limit, known, concession, hours, rules: Rules):
    """An employer's offers when it knows no worker accepts less than `known` (the benefit and the minimum wage
    are public): it doesn't bid below that, unless its own limit is lower still."""
    expected, limit, known, concession, hours = (np.ravel(x) for x in np.broadcast_arrays(expected, limit, known, concession, hours))
    price, q = offers(np.maximum(expected, known), limit, concession, hours, BUY, rules)
    return np.maximum(price, np.minimum(known, limit)[:, None]), q


def meet(ask, ask_hours, bid, bid_hours):
    """Match one round. As many compatible hours trade as can; the cheapest asks and the highest bids win a
    place, and among the winners dearer asks go to higher bids. (Giving the cheapest ask the highest bid
    instead strands compatible hours: high asks are left facing low bids even when hours balance.)
    Each matched pair trades at its midpoint. Equal prices share pro rata, so order never matters.
    Returns the sellers' and buyers' Fills."""
    def levels(price, hours):
        price, hours = np.asarray(price, float), np.asarray(hours, float)
        real = hours > 0                                         # most price points carry no hours
        level, idx = np.unique(price[real], return_inverse=True)
        at = np.zeros(price.shape, int)
        at[real] = idx
        return level, at, np.bincount(idx, hours[real], len(level)), hours

    pa, ia, ta, ha = levels(ask, ask_hours)
    pb, ib, tb, hb = levels(bid, bid_hours)
    if not len(pa) or not len(pb):                               # nobody on one side
        return tuple(Fills(np.zeros(h.shape), np.zeros(h.shape)) for h in (ha, hb))
    ca, cb = np.cumsum(ta), np.cumsum(tb)
    # most hours that can trade: at any price p, the asks from p up can only go to bids from p up
    below = np.concatenate([[0.0], ca])                          # asks cheaper than each ask level, then all of them
    above = cb[-1] - np.concatenate([[0.0], cb])[np.append(np.searchsorted(pb, pa), len(pb))]
    volume = max(min((below + above).min(), cb[-1]), 0.0)
    # the cheapest `volume` asks against the highest `volume` bids, both from the bottom up
    skip = cb[-1] - volume
    ends = np.union1d(np.minimum(ca, volume), np.clip(cb - skip, 0.0, volume))
    size = np.diff(ends, prepend=0.0)
    mid = ends - size / 2
    ja = np.minimum(np.searchsorted(ca, mid), len(pa) - 1)
    jb = np.minimum(np.searchsorted(cb - skip, mid), len(pb) - 1)
    size = np.where(pb[jb] >= pa[ja], size, 0.0)                 # only rounding slivers fail this
    value = size * (pa[ja] + pb[jb]) / 2

    def fills(j, at, total, hours):
        share = np.where(total[at] > 0, hours / np.where(total[at] > 0, total[at], 1.0), 0.0)
        return Fills(np.bincount(j, size, len(total))[at] * share,
                     np.bincount(j, value, len(total))[at] * share)

    return fills(ja, ia, ta, ha), fills(jb, ib, tb, hb)


def revise(expected, limit, concession, offered, fills: Fills, pressure, side, rules: Rules):
    """Next week's expected price and concession, from a participant's own results alone.
    Unsold hours deepen the concession and sold ones withdraw it. The expected price moves separately
    and more slowly: towards the price obtained, by the share traded, and a little towards the other
    side for the share that didn't. A week with nothing offered teaches nothing."""
    total = offered.sum(1)
    sold = fills.hours.sum(1)
    tried = total > 0
    fill = np.where(tried, sold / np.where(tried, total, 1.0), 0.0)
    unsold = np.where(tried, 1 - fill, 0.0)
    price = np.where(sold > 0, fills.value.sum(1) / np.where(sold > 0, sold, 1.0), expected)
    concede = rules.concede_slow + (rules.concede_fast - rules.concede_slow) * pressure
    learn = rules.learn_slow + (rules.learn_fast - rules.learn_slow) * pressure
    c = concession + concede * unsold * (1 - concession) - rules.relax * fill * concession
    e = expected + learn * (fill * (price - expected) - side * rules.miss * unsold * expected)
    past = side * e < side * limit                        # failure alone never pushes it past the limit
    e = np.where(past, side * np.maximum(side * e, np.minimum(side * expected, side * limit)), e)
    return e, np.clip(c, 0.0, 1.0)


def benefit_claim(capacity, worked, rate, claimed=None):
    """Benefit for unworked hours: (entitlement, hours claimed, hours left unclaimed, amount requested).
    claimed=None claims every unworked hour."""
    unworked = np.maximum(np.asarray(capacity, float) - worked, 0.0)
    hours = unworked if claimed is None else np.clip(claimed, 0.0, unworked)
    return rate * unworked, hours, unworked - hours, rate * hours
