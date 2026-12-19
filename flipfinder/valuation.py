"""Turn a pile of comparable listings into a resale estimate and score deals."""
import re
import statistics
from typing import Iterable, List, Optional

from .models import Deal, Listing

# Titles containing these are rarely a clean flip: broken, incomplete, or not the item.
JUNK = re.compile(
    r"\b(for parts|parts only|not working|broken|as is|read desc|cracked|"
    r"box only|case only|empty box|manual only|lot of|bundle of|replica|fake|"
    r"repair|untested|locked|icloud lock|bad |faulty|damaged)\b",
    re.I,
)


def is_junk(title: str, extra_exclude: Iterable[str] = ()) -> bool:
    if JUNK.search(title):
        return True
    t = title.lower()
    return any(w.lower() in t for w in extra_exclude)


def trimmed_median(values: List[float]) -> float:
    """Median after dropping the top/bottom 10%: robust to lowball bait and moonshot asks."""
    v = sorted(values)
    k = int(len(v) * 0.1)
    core = v[k : len(v) - k] if len(v) - 2 * k >= 3 else v
    return statistics.median(core)


def estimate_resale(comps: List[Listing], haircut: float = 0.90) -> Optional[tuple]:
    """Asking prices overstate what items actually sell for, so apply a haircut.
    Returns (resale_price, n_comps) or None if there is not enough data."""
    prices = [c.total for c in comps if not c.is_auction]
    if len(prices) < 5:
        return None
    return round(trimmed_median(prices) * haircut, 2), len(prices)


def fee_model(sale_price: float, fee_pct: float = 0.1325, fee_fixed: float = 0.30) -> float:
    return round(sale_price * fee_pct + fee_fixed, 2)


def score(
    listing: Listing,
    resale: float,
    n_comps: int,
    ship_out: float = 6.0,
    fee_pct: float = 0.1325,
    fee_fixed: float = 0.30,
    other_costs: float = 0.0,
) -> Deal:
    cost = listing.total + other_costs
    fees = fee_model(resale, fee_pct, fee_fixed)
    profit = round(resale - fees - ship_out - cost, 2)
    roi = profit / cost if cost else 0.0
    discount = 1 - listing.total / resale if resale else 0.0
    conf = "high" if n_comps >= 20 else "medium" if n_comps >= 10 else "low"
    notes = []
    if listing.is_auction:
        notes.append("auction: current bid, price may rise")
    if discount > 0.6:
        notes.append("very deep discount: verify it is not a scam/mismatch")
    return Deal(listing, resale, n_comps, fees, ship_out, profit, roi, discount, conf, notes)


def find_deals(
    candidates: List[Listing],
    comps: List[Listing],
    *,
    min_profit: float = 15.0,
    min_roi: float = 0.25,
    exclude: Iterable[str] = (),
    **score_kw,
) -> List[Deal]:
    clean_comps = [c for c in comps if not is_junk(c.title, exclude)]
    est = estimate_resale(clean_comps, score_kw.pop("haircut", 0.90))
    if not est:
        return []
    resale, n = est
    deals = []
    for l in candidates:
        if is_junk(l.title, exclude):
            continue
        d = score(l, resale, n, **score_kw)
        if d.profit >= min_profit and d.roi >= min_roi:
            deals.append(d)
    return sorted(deals, key=lambda d: d.profit, reverse=True)
