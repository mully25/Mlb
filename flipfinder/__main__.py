"""Scan resale sites for underpriced listings you can buy and relist for profit."""
import argparse
import csv
import json
import os
import sys
import time

from . import alerts
from .history import History
from .report import write_html
from .sources.ebay import EbaySource
from .sources.files import FileSource
from .valuation import FEES, find_deals, matches_query

DEAL_KEYS = {"min_profit", "min_roi", "exclude", "max_price", "min_seller_pct", "min_seller_score",
             "auction_hours", "haircut", "sell_on", "ship_out", "other_costs", "auction_uplift",
             "resale_override"}


def run_watch(w, ebay, files, defaults, hist=None):
    cfg = {**defaults, **w}
    q = cfg["query"]
    pool = []
    if ebay:
        pool += ebay.search(q, limit=cfg.get("limit", 200), with_auctions=cfg.get("auctions", True))
    for f in files:
        pool += [l for l in f.search(q) if matches_query(l.title, q)]
    kw = {k: v for k, v in cfg.items() if k in DEAL_KEYS and v is not None}
    if hist:
        kw["history_median"] = hist.median_30d(q)
    deals = find_deals(candidates=pool, comps=pool, query=q, **kw)
    if hist:
        if deals:
            hist.record_estimate(q, deals[0].resale_price, deals[0].comps)
            hist.record_deals(q, deals)
    return deals


def print_deals(q, deals, top):
    print(f"\n=== {q}: {len(deals)} deal(s) ===")
    for d in deals[:top]:
        l = d.listing
        print(f"  +${d.profit:>7.2f}  ROI {d.roi*100:4.0f}%  buy ${l.total:>7.2f} (max ${d.max_buy:.2f}) "
              f"-> sell ~${d.resale_price:>7.2f} on {d.sell_on} ({d.discount*100:.0f}% under, {d.confidence} conf, "
              f"{d.comps} comps) [{l.source}]")
        print(f"      {l.title[:90]}\n      {l.url}")
        for n in d.notes:
            print(f"      ! {n}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="flipfinder", description=__doc__)
    p.add_argument("-q", "--query", action="append", help="search term (repeatable)")
    p.add_argument("-w", "--watchlist", help="JSON watchlist file")
    p.add_argument("--file", action="append", default=[], help="CSV/JSON of listings from other sites")
    p.add_argument("--no-ebay", action="store_true")
    p.add_argument("--no-auctions", action="store_true", help="ignore auctions")
    p.add_argument("--min-profit", type=float, default=15)
    p.add_argument("--min-roi", type=float, default=0.25)
    p.add_argument("--max-price", type=float, help="budget cap per item (incl. shipping)")
    p.add_argument("--sell-on", choices=sorted(FEES), default="ebay", help="where you'll relist (fee model)")
    p.add_argument("--min-seller-pct", type=float, help="skip sellers below this feedback %% (eBay)")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--csv", help="write all deals to CSV")
    p.add_argument("--html", help="write an HTML report")
    p.add_argument("--history", help="SQLite path: logs estimates/deals, flags softening markets")
    p.add_argument("--notify-webhook", default=os.environ.get("FLIP_WEBHOOK"), help="Discord/Slack webhook URL")
    p.add_argument("--notify-ntfy", default=os.environ.get("FLIP_NTFY"), help="ntfy.sh topic (phone push)")
    p.add_argument("--notify-email", default=os.environ.get("FLIP_EMAIL"), help="needs SMTP_HOST/USER/PASS")
    p.add_argument("--state", default="flipfinder_seen.json", help="remembers announced deals")
    p.add_argument("--loop", type=float, metavar="MIN", help="rescan every MIN minutes")
    a = p.parse_args(argv)

    if a.watchlist:
        cfgf = json.load(open(a.watchlist))
        watches, file_defaults = cfgf["watches"], cfgf.get("defaults", {})
    else:
        watches, file_defaults = [{"query": q} for q in (a.query or [])], {}
    if not watches:
        p.error("give -q QUERY or -w watchlist.json")
    defaults = {"min_profit": a.min_profit, "min_roi": a.min_roi, "max_price": a.max_price,
                "sell_on": a.sell_on, "min_seller_pct": a.min_seller_pct, "auctions": not a.no_auctions}
    defaults.update(file_defaults)
    ebay = None if a.no_ebay else EbaySource()
    files = [FileSource(f) for f in a.file]
    hist = History(a.history) if a.history else None

    def scan():
        rows, errors = [], []
        for w in watches:
            try:
                deals = run_watch(w, ebay, files, defaults, hist)
            except Exception as e:  # keep scanning other watches
                print(f"[{w['query']}] failed: {e}", file=sys.stderr)
                errors.append((w["query"], str(e)))
                continue
            print_deals(w["query"], deals, a.top)
            rows.extend((w["query"], d) for d in deals)
        if a.notify_webhook or a.notify_ntfy or a.notify_email:
            seen = alerts.load_seen(a.state)
            fresh_ids = {id(d) for d in alerts.fresh([d for _, d in rows], seen)}
            new = [(q, d) for q, d in rows if id(d) in fresh_ids]
            try:
                alerts.send(new, a.notify_webhook, a.notify_ntfy, a.notify_email)
                alerts.save_seen(a.state, seen)  # only after a successful send
                print(f"\n{len(new)} new deal(s) alerted")
            except Exception as e:
                print(f"alert failed (will retry next scan): {e}", file=sys.stderr)
        if a.csv:
            with open(a.csv, "w", newline="") as f:
                wr = csv.writer(f)
                wr.writerow(["query", "profit", "roi", "buy_total", "max_buy", "est_resale", "sell_on", "comps",
                             "confidence", "source", "title", "url", "notes"])
                for q, d in rows:
                    l = d.listing
                    wr.writerow([q, d.profit, round(d.roi, 3), l.total, d.max_buy, d.resale_price, d.sell_on,
                                 d.comps, d.confidence, l.source, l.title, l.url, " | ".join(d.notes)])
        if a.html:
            write_html(a.html, rows, errors, [w["query"] for w in watches])
        return rows

    scan()
    while a.loop:
        time.sleep(a.loop * 60)
        scan()


if __name__ == "__main__":
    main()
