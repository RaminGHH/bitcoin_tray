import requests  # pyright: ignore[reportMissingModuleSource]
from pystray import Icon, MenuItem, Menu  # type: ignore
from PIL import Image, ImageDraw  # type: ignore
import threading
import time
import sys
from datetime import datetime, timedelta
from functools import lru_cache

# ── Constants ────────────────────────────────────────────────────────────────
UPDATE_INTERVAL_MINUTES = 15
REQUEST_TIMEOUT = 10
MAX_ERRORS_BEFORE_WARN = 3
ICON_SIZE = 64
ICON_MARGIN = 4

COLORS = {
    "up":      (0, 200, 0),
    "down":    (220, 0, 0),
    "neutral": (255, 200, 0),
    "error":   (255, 165, 0),
    "loading": (128, 128, 128),
}

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
HEADERS = {"User-Agent": "Mozilla/5.0"}

# ── Icon cache ────────────────────────────────────────────────────────────────
@lru_cache(maxsize=len(COLORS))
def create_icon(color: tuple) -> Image.Image:
    """Create a cached circular icon for a given RGB color."""
    img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse(
        [ICON_MARGIN, ICON_MARGIN, ICON_SIZE - ICON_MARGIN, ICON_SIZE - ICON_MARGIN],
        fill=color,
    )
    return img.copy()  # return a copy so PIL doesn't mutate the cached original


# ── Price fetching ────────────────────────────────────────────────────────────
_session = requests.Session()
_session.headers.update(HEADERS)


def get_price() -> tuple[float | None, float | None, float | None]:
    """
    Fetch BTC current price and yesterday's close in a single session.
    Returns (current_price, yesterday_close, change_percent) or (None, None, None).
    """
    try:
        # Batch both requests concurrently using threads
        results = {}
        errors = []

        def fetch_current():
            resp = _session.get(
                f"{COINGECKO_BASE}/simple/price",
                params={"ids": "bitcoin", "vs_currencies": "usd"},
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            results["current"] = float(resp.json()["bitcoin"]["usd"])

        def fetch_history():
            resp = _session.get(
                f"{COINGECKO_BASE}/coins/bitcoin/market_chart",
                params={"vs_currency": "usd", "days": 2, "interval": "daily"},
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            prices = resp.json()["prices"]
            if len(prices) >= 2:
                results["yesterday"] = float(prices[-2][1])

        threads = [
            threading.Thread(target=fetch_current, daemon=True),
            threading.Thread(target=fetch_history, daemon=True),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        current = results.get("current")
        yesterday = results.get("yesterday")

        if current is None:
            return None, None, None

        if yesterday is None:
            return current, current, 0.0

        change = ((current - yesterday) / yesterday) * 100
        return current, yesterday, change

    except Exception as e:
        print(f"[{_now()}] Error fetching price: {e}")
        return None, None, None


# ── Helpers ───────────────────────────────────────────────────────────────────
def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _seconds_to_next_quarter() -> float:
    """Seconds until the next :00, :15, :30, or :45 minute mark."""
    now = datetime.now()
    next_minute = (now.minute // UPDATE_INTERVAL_MINUTES + 1) * UPDATE_INTERVAL_MINUTES

    if next_minute >= 60:
        next_time = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    else:
        next_time = now.replace(minute=next_minute, second=0, microsecond=0)

    return max(0.0, (next_time - now).total_seconds())


def _build_title(price: float, yesterday: float, change: float) -> str:
    arrow = "▲" if change > 0 else ("▼" if change < 0 else "•")
    diff = price - yesterday
    diff_str = f"{'+'if diff > 0 else ''}{diff:,.2f}"

    lines = [
        f"🗓 Yesterday: ${yesterday:,.2f}",
        f"{'─' * 34}",
        f"💰 BTC: ${price:,.2f}",
        f"📊 Change: {arrow} {abs(change):.2f}%",
    ]
    if price != yesterday:
        lines.append(f"💵 Diff: ${diff_str}")
    lines.append(f"🕒 {_now()}")
    return "\n".join(lines)


def _color_for_change(change: float) -> tuple:
    if change > 0.1:
        return COLORS["up"]
    if change < -0.1:
        return COLORS["down"]
    return COLORS["neutral"]


# ── Update loop ───────────────────────────────────────────────────────────────
def update(icon: Icon, stop_event: threading.Event) -> None:
    """Aligned update loop: fires at :00, :15, :30, :45."""
    error_count = 0

    # Wait until the first quarter-hour boundary
    wait = _seconds_to_next_quarter()
    print(f"[{_now()}] First update in {wait:.0f}s")
    stop_event.wait(timeout=wait)

    while not stop_event.is_set():
        price, yesterday, change = get_price()

        if price is not None and yesterday is not None and change is not None:
            icon.icon = create_icon(_color_for_change(change))
            icon.title = _build_title(price, yesterday, change)
            error_count = 0
            print(f"[{_now()}] BTC ${price:,.2f} ({change:+.2f}%)")
        else:
            error_count += 1
            if error_count >= MAX_ERRORS_BEFORE_WARN:
                icon.icon = create_icon(COLORS["error"])
                icon.title = "⚠️ Price fetch failed\nCheck your internet connection"

        # Sleep until next quarter — interruptible by stop_event
        stop_event.wait(timeout=_seconds_to_next_quarter())


# ── Entry point ───────────────────────────────────────────────────────────────
def on_exit(icon: Icon, item, stop_event: threading.Event) -> None:
    stop_event.set()
    icon.stop()
    sys.exit(0)


def main() -> None:
    stop_event = threading.Event()

    icon = Icon(
        "btc_tracker",
        create_icon(COLORS["loading"]),
        title="BTC Tracker — waiting for next :15 min mark…",
        menu=Menu(
            MenuItem("Exit", lambda i, it: on_exit(i, it, stop_event))
        ),
    )

    thread = threading.Thread(
        target=update, args=(icon, stop_event), daemon=True
    )
    thread.start()

    print(f"[{_now()}] ✅ BTC Tracker started — updates at :00 / :15 / :30 / :45")
    try:
        icon.run()
    except KeyboardInterrupt:
        on_exit(icon, None, stop_event)


if __name__ == "__main__":
    main()