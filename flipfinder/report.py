"""Self-contained HTML report of the deals from a scan."""
import html


def write_html(path, rows):
    tr = "".join(
        "<tr><td>{q}</td><td class=g>+${p:.0f}</td><td>{roi:.0f}%</td><td>${cost:.2f}</td><td>${mb:.2f}</td>"
        "<td>${r:.2f}</td><td>{c}</td><td>{src}</td><td><a href='{u}'>{t}</a>{n}</td></tr>".format(
            q=html.escape(q), p=d.profit, roi=d.roi * 100, cost=d.listing.total, mb=d.max_buy, r=d.resale_price,
            c=f"{d.confidence} ({d.comps})", src=html.escape(d.listing.source),
            u=html.escape(d.listing.url, quote=True), t=html.escape(d.listing.title[:90]),
            n="".join(f"<div class=n>{html.escape(x)}</div>" for x in d.notes))
        for q, d in rows)
    open(path, "w").write(
        "<!doctype html><meta charset=utf-8><title>Flip deals</title><style>"
        "body{font:14px system-ui;margin:2rem}table{border-collapse:collapse;width:100%}"
        "td,th{padding:6px 10px;border-bottom:1px solid #ddd;text-align:left}.g{color:#0a7d33;font-weight:600}"
        ".n{color:#a15c00;font-size:12px}</style><h1>Flip deals</h1><table><tr><th>Search<th>Profit<th>ROI"
        "<th>Cost<th>Max buy<th>Resell ~<th>Conf<th>Source<th>Listing</tr>" + tr + "</table>")
