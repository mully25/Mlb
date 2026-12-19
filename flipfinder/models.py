from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Listing:
    source: str
    title: str
    price: float                 # item price
    shipping: float = 0.0        # buyer-paid shipping to you
    url: str = ""
    condition: str = ""
    is_auction: bool = False
    ends_at: Optional[str] = None
    query: str = ""              # which watch/search produced it

    @property
    def total(self) -> float:
        return self.price + self.shipping


@dataclass
class Deal:
    listing: Listing
    resale_price: float          # estimated realistic sell price
    comps: int                   # number of comparable listings used
    fees: float
    ship_out: float
    profit: float
    roi: float                   # profit / total cost
    discount: float              # how far under the comp price
    confidence: str              # low / medium / high
    notes: list = field(default_factory=list)
