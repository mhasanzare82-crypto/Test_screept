# LBank Futures Inventory Export

This repository fetches LBank's public **linear futures** instrument list and full ticker feed, then publishes JSON, CSV, and raw API responses as a downloadable GitHub Actions artifact.

## Run

- The workflow starts automatically when its workflow file is added or updated on `main`.
- To run it again: open **Actions** → **Export LBank Futures Inventory** → **Run workflow**.
- Download the artifact named `lbank-linear-futures-inventory` from the completed run.

No API key or secret is required for these public market-data endpoints.

## API endpoints

- `POST https://openapi.lbank.com/api/v3/market/symbols` with `{"category":"linear"}`
- `POST https://openapi.lbank.com/api/v3/market/tickers-full` with `{"category":"linear"}`

The exporter does not assume a fixed number of contracts. It reports the actual number returned by LBank and the number of matching ticker records.

## Asset classification

The documented instruments endpoint provides the trading pair, base/quote coins, product category, status, precision, fees and order limits. It does not expose a Stock/Metal/Commodity classification field. Therefore, the exporter labels assets as `Unclassified` unless an exact symbol or base-coin override is added to `scripts/asset_type_overrides.json` after independent verification. It never guesses an asset class from the ticker name.

## Output files

- `lbank_linear_futures_inventory.json`
- `lbank_linear_futures_inventory.csv`
- `lbank_linear_futures_raw.json` — complete raw responses for future field mapping


## Asset profile enrichment

Run **Actions → Enrich LBank Asset Profiles → Run workflow** and select the feature branch or `main`. The workflow refreshes the LBank inventory, then attempts conservative external identification using CoinGecko (crypto) and Yahoo Finance (exact-symbol quote metadata).

It creates a separate `lbank-asset-profiles` artifact containing JSON and CSV profiles with descriptions where available, contract specifications, live market fields, source URLs, match confidence, and explicit review statuses. Raw inventory outputs are retained separately. Ambiguous or unmatched symbols are marked for manual review; the workflow does not infer a definitive identity from a ticker string alone.
