"""Self-contained, phone-friendly HTML page of the deals from a scan."""
import html
from datetime import datetime, timezone

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0d0d12;color:#eee;font:15px/1.45 system-ui,-apple-system,'Segoe UI',sans-serif;padding:16px;max-width:760px;margin:auto}
header{padding:12px 0 18px}
h1{font-size:1.6rem;letter-spacing:1px}
.sub{color:#999;font-size:.9rem;margin-top:4px}
.bar{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 16px}
.chip{background:#1b1b24;border:1px solid #2c2c3a;color:#ccc;border-radius:999px;padding:5px 12px;font-size:.85rem;cursor:pointer}
.chip.on{background:#2a6df4;border-color:#2a6df4;color:#fff}
select{background:#1b1b24;color:#ccc;border:1px solid #2c2c3a;border-radius:8px;padding:5px 8px;font-size:.85rem}
.card{background:#16161e;border:1px solid #262633;border-radius:14px;padding:14px 16px;margin-bottom:12px}
.top{display:flex;justify-content:space-between;align-items:baseline;gap:10px}
.profit{color:#3ddc84;font-size:1.7rem;font-weight:700}
.roi{color:#3ddc84;font-size:.95rem;margin-left:6px;white-space:nowrap}
.badge{font-size:.75rem;padding:2px 8px;border-radius:6px;background:#262633;color:#bbb;white-space:nowrap}
.conf-high{background:#123d24;color:#5fe39a}.conf-medium{background:#3d3412;color:#f0c75e}.conf-low{background:#3d1a12;color:#f0895e}
.title{margin:6px 0 10px;color:#fff;font-weight:500}
.nums{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px}
.nums div{background:#1d1d27;border-radius:10px;padding:8px}
.nums b{display:block;font-size:1.05rem;color:#fff}
.nums span{font-size:.72rem;color:#999;text-transform:uppercase;letter-spacing:.5px}
.note{color:#f0b25e;font-size:.85rem;margin:3px 0}
.meta{color:#888;font-size:.8rem;margin:8px 0}
a.btn{display:block;text-align:center;background:#2a6df4;color:#fff;text-decoration:none;border-radius:10px;padding:10px;font-weight:600;margin-top:10px}
.empty,.err{border-radius:14px;padding:16px;margin-bottom:12px}
.empty{background:#16161e;border:1px dashed #333;color:#aaa;text-align:center}
.err{background:#2b1a10;border:1px solid #5a3415;color:#f4c08e;font-size:.9rem}
.watch{color:#888;font-size:.85rem;margin-top:24px;border-top:1px solid #222;padding-top:12px}
"""

JS = """
const ts=document.querySelector('[data-ts]');
if(ts){const d=new Date(ts.dataset.ts),m=Math.round((Date.now()-d)/60000);
 ts.textContent='Updated '+(m<1?'just now':m<60?m+' min ago':m<1440?Math.round(m/60)+' h ago':d.toLocaleDateString())+' · '+d.toLocaleString();}
let q='all';
function apply(){const by=document.getElementById('sort').value,list=document.getElementById('list');
 [...list.children].sort((a,b)=>b.dataset[by]-a.dataset[by]).forEach(c=>list.appendChild(c));
 [...list.children].forEach(c=>c.style.display=(q==='all'||c.dataset.q===q)?'':'none');}
document.querySelectorAll('.chip').forEach(c=>c.onclick=()=>{q=c.dataset.q;
 document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===c));apply();});
const s=document.getElementById('sort');if(s)s.onchange=apply;
"""


def _card(q, d):
    l = d.listing
    e = html.escape
    notes = "".join(f"<div class=note>⚠ {e(n)}</div>" for n in d.notes)
    meta = f"{e(l.source)} · {e(l.condition or 'condition n/a')} · {d.discount*100:.0f}% under market"
    offer = f"<b>${d.offer:.0f}</b><span>Offer</span>" if d.offer else f"<b>${d.max_buy:.0f}</b><span>Max buy</span>"
    profit = d.offer_profit if d.offer is not None else d.profit
    cost = (d.offer + l.shipping) if d.offer is not None else l.total
    roi = profit / cost if cost else 0
    head = (f"<span class=profit>{'+' if profit >= 0 else '-'}${abs(profit):.0f}</span><span class=roi>{roi*100:.0f}% ROI</span>"
            + ("<div class=meta style='margin:0'>if your offer is accepted</div>" if d.offer is not None else ""))
    return (
        f"<div class=card data-q='{e(q, quote=True)}' data-profit='{profit}' data-roi='{roi:.4f}' "
        f"data-discount='{d.discount:.4f}'>"
        f"<div class=top><div>{head}</div>"
        f"<span class='badge conf-{d.confidence}'>{d.confidence} confidence · {d.comps} comps</span></div>"
        f"<div class=title>{e(l.title)}</div>"
        f"<div class=nums><div><b>${l.total:.0f}</b><span>Buy</span></div><div>{offer}</div>"
        f"<div><b>${d.resale_price:.0f}</b><span>Resell ({e(d.sell_on)})</span></div></div>"
        f"{notes}<div class=meta>{meta} · <i>{e(q)}</i></div>"
        + (f"<a class=btn href='{e(l.url, quote=True)}' target=_blank rel=noopener>Open listing</a>" if l.url else "")
        + "</div>"
    )


def render(rows, errors=None, queries=None, now=None) -> str:
    """rows: [(query, Deal)]; errors: [(query, message)]; queries: all watched searches."""
    now = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    errors = errors or []
    queries = queries or sorted({q for q, _ in rows})
    e = html.escape
    total = sum(d.offer_profit if d.offer is not None else d.profit for _, d in rows)
    chips = "".join(
        f"<button class=chip data-q='{e(q, quote=True)}'>{e(q)} ({sum(1 for x, _ in rows if x == q)})</button>"
        for q in queries if any(x == q for x, _ in rows))
    err = "".join(f"<div class=err><b>{e(q)}</b>: {e(m)}</div>" for q, m in errors)
    body = "".join(_card(q, d) for q, d in rows) or (
        "<div class=empty>No deals right now. New ones show up here (and on your phone) as soon as a scan finds them.</div>")
    return (
        "<!doctype html><html lang=en><head><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        "<meta name=robots content='noindex,nofollow'><title>Flip Deals</title>"
        f"<style>{CSS}</style></head><body><header><h1>💸 Flip Deals</h1>"
        f"<div class=sub data-ts='{now}'>Updated {now}</div>"
        f"<div class=sub>{len(rows)} deal(s) · ${total:.0f} potential profit · {len(queries)} search(es) watched</div>"
        "</header>" + err
        + (f"<div class=bar><button class='chip on' data-q=all>All ({len(rows)})</button>{chips}"
           "<select id=sort><option value=profit>Sort: profit</option><option value=roi>Sort: ROI</option>"
           "<option value=discount>Sort: % under market</option></select></div>" if rows else "")
        + f"<div id=list>{body}</div>"
        + f"<div class=watch>Watching: {', '.join(e(q) for q in queries)}. Prices are estimates from active listings; "
          "check sold prices before big buys.</div>"
        + f"<script>{JS}</script></body></html>"
    )


def write_html(path, rows, errors=None, queries=None):
    import os
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(rows, errors, queries))
