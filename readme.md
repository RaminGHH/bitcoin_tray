# Bitcoin Tray

A lightweight Windows system tray app that tracks the Bitcoin price in real time using the CoinGecko API — no browser tab needed.

## Features

- 🔄 **Aligned auto-refresh** — updates precisely at `:00`, `:15`, `:30`, and `:45` every hour (not just "every 15 minutes from launch")
- 🟢🔴🟡 **Color-coded tray icon** based on 24h price change:
  - 🟢 Green — up more than 0.1%
  - 🔴 Red — down more than 0.1%
  - 🟡 Yellow — within ±0.1% (neutral)
  - 🟠 Orange — shown after 3 consecutive failed price fetches
- 📊 **Detailed tooltip** on hover: yesterday's close, current price, % change, absolute price difference, and last update time
- ⚡ **Concurrent requests** — current price and historical price are fetched in parallel threads for faster updates
- 🧠 **Cached icon rendering** — each color's icon is generated once and cached (`lru_cache`) instead of being redrawn every update
- 🛑 **Graceful shutdown** via the tray menu's Exit option, with a `stop_event` that interrupts the wait cleanly instead of killing the thread mid-request

## Tech Stack

- **Language:** Python
- **Tray integration:** [pystray](https://github.com/moses-palmer/pystray)
- **Icon rendering:** Pillow (PIL)
- **HTTP requests:** requests, using a persistent `Session` for connection reuse
- **Data source:** [CoinGecko API](https://www.coingecko.com/en/api) — `simple/price` and `market_chart` endpoints

## Requirements

```bash
pip install pystray pillow requests
```

## Usage

```bash
python bitcoin_tray.py
```

The app starts in the Windows system tray with a gray "loading" icon, waits until the next `:00/:15/:30/:45` mark, then begins updating.

Right-click the tray icon → **Exit** to close the app.

## How It Works

1. **Startup:** the icon appears with a neutral gray color while waiting for the first aligned update time.
2. **Price fetch:** every quarter-hour, two API calls run concurrently on separate threads:
   - `simple/price` → current BTC price
   - `market_chart` (last 2 days) → yesterday's closing price
3. **Change calculation:** `((current - yesterday) / yesterday) * 100` determines the color and arrow direction (▲/▼/•).
4. **Update:** the tray icon color and tooltip text are updated with the new price, change %, absolute difference, and timestamp.
5. **Error handling:** if a fetch fails 3 times in a row (`MAX_ERRORS_BEFORE_WARN`), the icon turns orange with a connection-warning tooltip, instead of silently showing stale data.
6. **Shutdown:** exiting from the tray menu sets a `threading.Event`, which interrupts the sleep cycle immediately and closes the app cleanly.

## Configuration

A few constants at the top of the script can be adjusted directly:

```python
UPDATE_INTERVAL_MINUTES = 15   # how often to check (aligned to clock quarters)
REQUEST_TIMEOUT = 10           # seconds before an API call times out
MAX_ERRORS_BEFORE_WARN = 3     # consecutive failures before showing a warning icon
```

## Known Limitations

- Update timing is aligned to **clock quarters** (`:00/:15/:30/:45`), not to "15 minutes after launch" — this is intentional for predictability, but means the first update may happen sooner than 15 minutes after starting the app.
- Windows only (uses the Windows system tray via `pystray`); not tested on macOS/Linux tray implementations.
- No historical price chart — the tooltip only shows yesterday's close vs. the current price, not a trend graph.

## Author

**Ramin Ghorbani Hesari** — Full-Stack Developer
🔗 raminmini.com