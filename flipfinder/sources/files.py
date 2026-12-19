"""Import listings from a CSV/JSON file.

Depop, Facebook Marketplace, Mercari, OfferUp, Poshmark etc. have no public search
API and their terms forbid scraping. Use this adapter for data you export or copy
yourself (saved-search alert emails, a browser extension export, manual entry).

Columns: source,title,price,shipping,url,condition
"""
import csv
import json
from typing import List

from ..models import Listing


class FileSource:
    name = "file"

    def __init__(self, path: str):
        self.path = path

    def search(self, query: str = "", **_) -> List[Listing]:
        if self.path.endswith(".json"):
            rows = json.load(open(self.path))
        else:
            rows = list(csv.DictReader(open(self.path, newline="", encoding="utf-8")))
        out = []
        for r in rows:
            try:
                out.append(
                    Listing(
                        source=r.get("source") or "file",
                        title=r["title"],
                        price=float(str(r["price"]).replace("$", "").replace(",", "")),
                        shipping=float(r.get("shipping") or 0),
                        url=r.get("url", ""),
                        condition=r.get("condition", ""),
                        query=query,
                    )
                )
            except (KeyError, ValueError):
                continue
        return out
