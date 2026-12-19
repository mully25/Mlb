"""De-duplicated alerts: only deals not already announced get sent."""
import hashlib
import json
import os
import smtplib
import urllib.request
from email.message import EmailMessage


def key(d) -> str:
    l = d.listing
    return hashlib.sha1(f"{l.source}|{l.url or l.title}|{l.total}".encode()).hexdigest()


def load_seen(path):
    try:
        return set(json.load(open(path)))
    except (OSError, ValueError):
        return set()


def save_seen(path, seen):
    json.dump(sorted(seen)[-5000:], open(path, "w"))


def fresh(deals, seen):
    """Deals not yet announced; marks them seen."""
    out = []
    for d in deals:
        k = key(d)
        if k not in seen:
            seen.add(k)
            out.append(d)
    return out


def format_deal(q, d) -> str:
    l = d.listing
    return (
        f"+${d.profit:.0f} ({d.roi*100:.0f}% ROI) [{q}] {l.title[:80]}\n"
        f"buy ${l.total:.2f} (max ${d.max_buy:.2f}) -> sell ~${d.resale_price:.2f} on {d.sell_on} | "
        f"{d.confidence} conf, {d.comps} comps | {l.source}\n{l.url}"
        + (f"\nOffer ${d.offer:.2f} -> +${d.offer_profit:.0f} if accepted" if d.offer is not None else "")
        + "".join(f"\n! {n}" for n in d.notes)
    )


def _post(url, body: bytes, headers):
    req = urllib.request.Request(url, data=body, headers=headers)
    urllib.request.urlopen(req, timeout=20).read()


def send(items, webhook=None, ntfy=None, email_to=None):
    """items: [(query, Deal)]. Channels: Discord/Slack webhook, ntfy.sh topic, or SMTP email."""
    if not items:
        return
    text = "\n\n".join(format_deal(q, d) for q, d in items)
    if webhook:
        # Discord reads "content", Slack reads "text"; send both.
        _post(webhook, json.dumps({"content": text[:1900], "text": text}).encode(), {"Content-Type": "application/json"})
    if ntfy:
        _post(f"https://ntfy.sh/{ntfy}", text.encode(), {"Title": f"{len(items)} new flip deal(s)"})
    if email_to:
        m = EmailMessage()
        m["Subject"], m["To"] = f"{len(items)} new flip deal(s)", email_to
        m["From"] = os.environ.get("SMTP_USER", email_to)
        m.set_content(text)
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 465))) as s:
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
            s.send_message(m)
