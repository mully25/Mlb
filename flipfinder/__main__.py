import argparse
import csv
import json
import sys

from .sources.ebay import EbaySource
from .sources.files import FileSource
from .valuation import find_deals


def load_watchlist(path):
    return json.load(open(path))["watches"]


def run_watch(w, ebay, files, defaults):
    cfg = {**defaults, **w}
    q = cfg["query"]
    pool = []
    if ebay:
        pool += ebay.search(q, limit=cfg.get("limit", 200))
    for f in files:
        pool += [l for l in f.search(q) if all(t in l.title.lower() for t in q.lower().split()[:2])]
    return find_deals(
        candidates=pool,
        comps=pool,
        min_profit=cfg.get("min_profit", 15),
        min_roi=cfg.get("min_roi", 0.25),
        exclude=cfg.get("exclude", []),
        ship_out=cfg.get("ship_out", 6.0),
        haircut=cfg.get("haircut", 0.90),
        other_costs=cfg.get("other_costs", 0.0),
    )


def print_deals(q, deals, top):
    print(f"\n=== {q}: {len(deals)} deal(s) ===")
    for d in deals[:top]:
        l = d.listing
        print(
            f"  +${d.profit:>7.2f}  ROI {d.roi*100:4.0f}%  buy ${l.total:>7.2f} -> sell ~${d.resale_price:>7.2f} "
            f"({d.discount*100:.0f}% under, {d.confidence} conf, {d.comps} comps) [{l.source}]"
        )
        print(f"      {l.title[:90]}\n      {l.url}")
        for n in d.notes:
            print(f"      ! {n}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="flipfinder", description=__doc__)
    p.add_argument("-q", "--query", action="append", help="search term (repeatable)")
    p.add_argument("-w", "--watchlist", help="JSON watchlist file")
    p.add_argument("--file", action="append", default=[], help="CSV/JSON of listings from other sites")
    p.add_argument("--no-ebay", action="store_true", help="skip eBay API")
    p.add_argument("--min-profit", type=float, default=15)
    p.add_argument("--min-roi", type=float, default=0.25)
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--csv", help="write all deals to this CSV")
    a = p.parse_args(argv)

    watches = load_watchlist(a.watchlist) if a.watchlist else [{"query": q} for q in (a.query or [])]
    if not watches:
        p.error("give -q QUERY or -w watchlist.json")
    defaults = {"min_profit": a.min_profit, "min_roi": a.min_roi}
    ebay = None if a.no_ebay else EbaySource()
    files = [FileSource(f) for f in a.file]

    rows = []
    for w in watches:
        try:
            deals = run_watch(w, ebay, files, defaults)
        except Exception as e:  # keep scanning other watches
            print(f"[{w['query']}] failed: {e}", file=sys.stderr)
            continue
        print_deals(w["query"], deals, a.top)
        rows += [(w["query"], d) for d in deals]

    if a.csv:
        with open(a.csv, "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["query", "profit", "roi", "buy_total", "est_resale", "comps", "confidence", "source", "title", "url"])
            for q, d in rows:
                l = d.listing
                wr.writerow([q, d.profit, round(d.roi, 3), l.total, d.resale_price, d.comps, d.confidence, l.source, l.title, l.url])


if __name__ == "__main__":
    main()
