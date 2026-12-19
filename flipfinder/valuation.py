"""Turn a pile of comparable listings into a resale estimate and score deals."""
import re
import statistics
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from .models import Deal, Listing

# Titles containing these are rarely a clean flip: broken, incomplete, or not the item.
JUNK = re.compile(
    r"\b(for parts|parts only|not working|broken|as is|read desc|cracked|"
    r"box only|case only|empty box|manual only|lot of|bundle of|replica|fake|"
    r"repair|untested|locked|icloud lock|bad |faulty|damaged|salvage|water damage)\b",
    re.I,
)
STOP = {"the", "a", "an", "and", "for", "with", "of", "in", "new", "used", "-"}

# Platform you'll RESELL on: (percent fee, fixed fee, fn override). These are approximate
# defaults and platforms change them often: verify and edit.
def _poshmark(p):  # flat $2.95 under $15, else 20%
    return 2.95 if p < 15 else p * 0.20


FEES: Dict[str, Callable[[float], float]] = {
    "ebay": lambda p: p * 0.1325 + 0.30,
    "depop": lambda p: p * 0.033 + 0.45,      # payment processing; selling fee waived in the US
    "mercari": lambda p: p * 0.029 + 0.50,    # processing only in the US
    "poshmark": _poshmark,
    "facebook": lambda p: max(p * 0.10, 0.80),  # shipped orders; local cash pickup is free
    "local": lambda p: 0.0,
}


def is_junk(title: str, extra_exclude: Iterable[str] = ()) -> bool:
    if JUNK.search(title):
        return True
    t = title.lower()
    return any(w.lower() in t for w in extra_exclude)


def _tokens(s: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9][a-z0-9\-\.]*", s.lower()) if t not in STOP]


def matches_query(title: str, query: str) -> bool:
    """Every query token must appear in the title. Stops 'Switch OLED' comps being polluted by
    'Switch Lite' etc. when the query says OLED, and keeps model numbers exact."""
    t = title.lower()
    return all(tok in t for tok in _tokens(query))


def condition_class(l: Listing) -> str:
    c = (l.condition or l.title).lower()
    if re.search(r"\b(new|sealed|nwt|nib|brand new)\b", c) and "like new" not in c and "open box" not in c:
        return "new"
    return "used"


def trimmed_median(values: List[float]) -> float:
    """Median after dropping top/bottom 10%: robust to lowball bait and moonshot asks."""
    v = sorted(values)
    k = int(len(v) * 0.1)
    core = v[k : len(v) - k] if len(v) - 2 * k >= 3 else v
    return statistics.median(core)


def estimate_resale(
    comps: List[Listing], cond: Optional[str] = None, haircut: float = 0.90
) -> Optional[Tuple[float, int]]:
    """Asking prices overstate sale prices, so apply a haircut. If `cond` is given and there are
    enough comps in that condition class, use only those. Returns (price, n) or None."""
    fixed = [c for c in comps if not c.is_auction]
    if cond:
        same = [c for c in fixed if condition_class(c) == cond]
        if len(same) >= 8:
            fixed = same
    if len(fixed) < 5:
        return None
    return round(trimmed_median([c.total for c in fixed]) * haircut, 2), len(fixed)


def hours_left(l: Listing, now=None) -> Optional[float]:
    if not l.ends_at:
        return None
    try:
        end = datetime.fromisoformat(l.ends_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (end - (now or datetime.now(timezone.utc))).total_seconds() / 3600


def max_buy_price(resale, fees, ship_out, min_profit, min_roi) -> float:
    """Highest total cost that still meets BOTH min_profit and min_roi."""
    net = resale - fees - ship_out
    return round(max(0.0, min(net - min_profit, net / (1 + min_roi))), 2)


def score(
    listing: Listing,
    resale: float,
    n_comps: int,
    *,
    ship_out: float = 6.0,
    sell_on: str = "ebay",
    other_costs: float = 0.0,
    min_profit: float = 15.0,
    min_roi: float = 0.25,
    auction_uplift: float = 1.15,
) -> Deal:
    price = listing.price * (auction_uplift if listing.is_auction else 1.0)
    cost = price + listing.shipping + other_costs
    fees = round(FEES[sell_on](resale), 2)
    profit = round(resale - fees - ship_out - cost, 2)
    roi = profit / cost if cost else 0.0
    discount = 1 - cost / resale if resale else 0.0
    conf = "high" if n_comps >= 20 else "medium" if n_comps >= 10 else "low"
    mb = max_buy_price(resale, fees, ship_out, min_profit, min_roi)
    notes = []
    offer = None
    if listing.is_auction:
        h = hours_left(listing)
        notes.append(f"auction: bid will likely rise (assumed +{(auction_uplift-1)*100:.0f}%)"
                     + (f", ends in {h:.1f}h" if h is not None else ""))
        notes.append(f"don't bid above ${max(0, mb - listing.shipping - other_costs):.2f}")
    elif listing.best_offer and cost > mb:
        offer = round(max(0.0, mb - listing.shipping - other_costs), 2)
        notes.append(f"Best Offer enabled: try ${offer:.2f}")
    if discount > 0.6:
        notes.append("very deep discount: verify it isn't a scam or mismatch")
    if listing.seller_pct is not None and listing.seller_pct < 97:
        notes.append(f"seller feedback only {listing.seller_pct:.0f}%")
    d = Deal(listing, resale, n_comps, fees, ship_out, profit, roi, discount, conf,
             max_buy=mb, offer=offer, sell_on=sell_on, notes=notes)
    if offer is not None:
        d.offer_profit = round(resale - fees - ship_out - (offer + listing.shipping + other_costs), 2)
    return d


def find_deals(
    candidates: List[Listing],
    comps: List[Listing],
    *,
    query: str = "",
    min_profit: float = 15.0,
    min_roi: float = 0.25,
    exclude: Iterable[str] = (),
    max_price: Optional[float] = None,
    min_seller_pct: Optional[float] = None,
    min_seller_score: int = 0,
    auction_hours: float = 24.0,
    haircut: float = 0.90,
    sell_on: str = "ebay",
    ship_out: float = 6.0,
    other_costs: float = 0.0,
    auction_uplift: float = 1.15,
    resale_override: Optional[float] = None,
    history_median: Optional[float] = None,
) -> List[Deal]:
    ok = lambda l: not is_junk(l.title, exclude) and (not query or matches_query(l.title, query))
    clean_comps = [c for c in comps if ok(c)]

    def build(cond):
        if resale_override:
            return resale_override, 99
        return estimate_resale(clean_comps, cond, haircut)

    deals = []
    for l in candidates:
        if not ok(l):
            continue
        if l.is_auction:
            h = hours_left(l)
            if h is None or h < 0 or h > auction_hours:
                continue
        if max_price is not None and l.total > max_price:
            continue
        if l.seller_pct is not None and min_seller_pct and l.seller_pct < min_seller_pct:
            continue
        if l.seller_score is not None and l.seller_score < min_seller_score:
            continue
        est = build(condition_class(l))
        if not est:
            continue
        resale, n = est
        d = score(l, resale, n, ship_out=ship_out, sell_on=sell_on, other_costs=other_costs,
                  min_profit=min_profit, min_roi=min_roi, auction_uplift=auction_uplift)
        if history_median:
            d.trend = resale / history_median - 1
            if d.trend < -0.15:
                d.notes.append(f"market softening: estimate is {abs(d.trend)*100:.0f}% below your 30-day history")
        # Best Offer listings qualify at their offer price even if the ask is too high.
        if (d.profit >= min_profit and d.roi >= min_roi) or d.offer:
            deals.append(d)
    return sorted(deals, key=lambda d: d.profit, reverse=True)
