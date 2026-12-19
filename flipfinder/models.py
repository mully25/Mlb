from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Listing:
    source: str
    title: str
    price: float                 # item price (current bid for auctions)
    shipping: float = 0.0        # buyer-paid shipping to you
    url: str = ""
    condition: str = ""
    is_auction: bool = False
    ends_at: Optional[str] = None  # ISO8601
    query: str = ""
    seller_pct: Optional[float] = None    # positive feedback %, if the source exposes it
    seller_score: Optional[int] = None    # feedback count
    best_offer: bool = False

    @property
    def total(self) -> float:
        return self.price + self.shipping


@dataclass
class Deal:
    listing: Listing
    resale_price: float
    comps: int
    fees: float
    ship_out: float
    profit: float
    roi: float
    discount: float
    confidence: str
    max_buy: float = 0.0          # most you can pay (incl. shipping) and still hit your targets
    offer: Optional[float] = None  # suggested offer when Best Offer is enabled
    offer_profit: Optional[float] = None  # profit if that offer is accepted
    sell_on: str = "ebay"
    trend: Optional[float] = None  # resale estimate vs. your own 30-day history (-0.2 = 20% lower)
    notes: list = field(default_factory=list)
