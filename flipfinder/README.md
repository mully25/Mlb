# flipfinder

Finds listings priced well below what comparable items sell for, then shows the profit after fees and shipping.

## Run
```
export EBAY_CLIENT_ID=... EBAY_CLIENT_SECRET=...   # free at developer.ebay.com
python3 -m flipfinder -q "sony wh-1000xm5" --min-profit 40
python3 -m flipfinder -w flipfinder/watchlist.example.json --csv deals.csv
# demo with no API keys:
python3 -m flipfinder -q "nintendo switch oled console" --no-ebay --file flipfinder/sample_listings.csv
python3 -m unittest discover -s flipfinder/tests -t .
```

## How it values things
Resale estimate = trimmed median of comparable *fixed-price* listings x 0.90 haircut (asking prices run above sell prices). Listings with "for parts", "broken", "box only", etc. are dropped. Profit = resale - fees (13.25% + $0.30) - outbound shipping - your total cost. Confidence is low under 10 comps. Tune per watch in the watchlist JSON.

## Sources
- **eBay**: official Browse API. Built in.
- **Depop, Facebook Marketplace, Mercari, OfferUp, Poshmark**: no public search APIs, and their terms prohibit scraping (accounts get banned). Feed them in through `--file` (CSV/JSON export, alert emails, etc.). Adding a new API-backed source means one class with `search(query)` returning `Listing`s.

## Caveats
- Active asking prices are only a proxy for sold prices. eBay's sold-data API is restricted; check sold comps by hand before buying anything big.
- Authenticity, condition and shipping damage are on you. Very deep discounts are flagged as possible scams.
- Not yet run against live eBay (the build sandbox blocks it); the OAuth/response parsing follows the documented API.

## Alerts
New deals (never announced before) can be pushed to Discord/Slack (`--notify-webhook URL`), your phone via ntfy.sh (`--notify-ntfy my-topic`), or email (`--notify-email`, needs `SMTP_HOST/SMTP_USER/SMTP_PASS`). Announced deals are remembered in `--state` so you only hear about each once; a failed send is retried next scan.

- **Local/server:** `python3 -m flipfinder -w flipfinder/watchlist.json --notify-ntfy my-topic --loop 30`
- **GitHub Actions (no server):** `.github/workflows/flipfinder.yml` scans every 30 min. Add repo secrets `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET`, and `FLIP_WEBHOOK` or `FLIP_NTFY`. GitHub only runs scheduled workflows from the default branch, so merge this branch first. Edit `flipfinder/watchlist.json` to choose what to watch.
