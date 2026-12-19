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

    def search(self, query: str, limit: int = 200, buy_it_now_only: bool = False, **_) -> List[Listing]:
        out: List[Listing] = []
        offset = 0
        while len(out) < limit:
            params = {
                "q": query,
                "limit": min(200, limit - len(out)),
                "offset": offset,
                "sort": "price",
                "filter": "buyingOptions:{FIXED_PRICE}" if buy_it_now_only else "",
            }
            params = {k: v for k, v in params.items() if v != ""}
            req = urllib.request.Request(
                f"{self.base}/buy/browse/v1/item_summary/search?{urllib.parse.urlencode(params)}",
                headers={
                    "Authorization": f"Bearer {self._auth()}",
                    "X-EBAY-C-MARKETPLACE-ID": self.marketplace,
                },
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            items = data.get("itemSummaries", [])
            if not items:
                break
            for it in items:
                opts = it.get("buyingOptions", [])
                ship = 0.0
                so = it.get("shippingOptions") or []
                if so and so[0].get("shippingCost"):
                    ship = float(so[0]["shippingCost"]["value"])
                price = it.get("currentBidPrice") or it.get("price") or {}
                if not price:
                    continue
                out.append(
                    Listing(
                        source="ebay",
                        title=it.get("title", ""),
                        price=float(price["value"]),
                        shipping=ship,
                        url=it.get("itemWebUrl", ""),
                        condition=it.get("condition", ""),
                        is_auction="AUCTION" in opts and "FIXED_PRICE" not in opts,
                        ends_at=it.get("itemEndDate"),
                        query=query,
                    )
                )
            offset += len(items)
            if offset >= data.get("total", 0):
                break
        return out
