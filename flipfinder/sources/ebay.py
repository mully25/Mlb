"""eBay via the official Browse API (free developer account: https://developer.ebay.com).

Set EBAY_CLIENT_ID and EBAY_CLIENT_SECRET. Uses the client-credentials flow, which
is all that's needed to search public listings.
"""
import base64
import json
import os
import urllib.parse
import urllib.request
from typing import List

from ..models import Listing

HOSTS = {
    "production": ("https://api.ebay.com", "https://api.ebay.com/identity/v1/oauth2/token"),
    "sandbox": ("https://api.sandbox.ebay.com", "https://api.sandbox.ebay.com/identity/v1/oauth2/token"),
}


class EbaySource:
    name = "ebay"

    def __init__(self, env: str = "production", marketplace: str = "EBAY_US"):
        self.base, self.token_url = HOSTS[env]
        self.marketplace = marketplace
        self._token = None

    def _auth(self) -> str:
        if self._token:
            return self._token
        cid, sec = os.environ.get("EBAY_CLIENT_ID"), os.environ.get("EBAY_CLIENT_SECRET")
        if not (cid and sec):
            raise RuntimeError("Set EBAY_CLIENT_ID and EBAY_CLIENT_SECRET (see README).")
        basic = base64.b64encode(f"{cid}:{sec}".encode()).decode()
        req = urllib.request.Request(
            self.token_url,
            data=urllib.parse.urlencode(
                {"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"}
            ).encode(),
            headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            self._token = json.load(r)["access_token"]
        return self._token

    def _fetch(self, query, limit, sort, flt):
        out, offset = [], 0
        while len(out) < limit:
            params = {"q": query, "limit": min(200, limit - len(out)), "offset": offset}
            if sort:
                params["sort"] = sort
            if flt:
                params["filter"] = flt
            req = urllib.request.Request(
                f"{self.base}/buy/browse/v1/item_summary/search?{urllib.parse.urlencode(params)}",
                headers={"Authorization": f"Bearer {self._auth()}", "X-EBAY-C-MARKETPLACE-ID": self.marketplace},
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            items = data.get("itemSummaries", [])
            if not items:
                break
            out += [l for l in map(self._parse, items) if l]
            offset += len(items)
            if offset >= data.get("total", 0):
                break
        return [replace_q(l, query) for l in out]

    @staticmethod
    def _parse(it):
        price = it.get("currentBidPrice") or it.get("price")
        if not price:
            return None
        opts = it.get("buyingOptions", [])
        so = it.get("shippingOptions") or []
        ship = float(so[0]["shippingCost"]["value"]) if so and so[0].get("shippingCost") else 0.0
        seller = it.get("seller") or {}
        pct = seller.get("feedbackPercentage")
        return Listing(
            source="ebay", title=it.get("title", ""), price=float(price["value"]), shipping=ship,
            url=it.get("itemWebUrl", ""), condition=it.get("condition", ""),
            is_auction="AUCTION" in opts and "FIXED_PRICE" not in opts, ends_at=it.get("itemEndDate"),
            seller_pct=float(pct) if pct else None, seller_score=seller.get("feedbackScore"),
            best_offer="BEST_OFFER" in opts)

    def search(self, query: str, limit: int = 200, with_auctions: bool = True, **_) -> List[Listing]:
        """Returns comps (best-match order, so the sample isn't biased to the cheapest items) plus the
        cheapest fixed-price listings and soonest-ending auctions as buy candidates, de-duplicated."""
        pool = self._fetch(query, limit, None, "buyingOptions:{FIXED_PRICE}")
        pool += self._fetch(query, 50, "price", "buyingOptions:{FIXED_PRICE}")
        if with_auctions:
            pool += self._fetch(query, 50, "endingSoonest", "buyingOptions:{AUCTION}")
        seen, uniq = set(), []
        for l in pool:
            if l.url not in seen:
                seen.add(l.url)
                uniq.append(l)
        return uniq


def replace_q(l, q):
    l.query = q
    return l
