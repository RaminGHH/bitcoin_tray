import requests  # pyright: ignore[reportMissingModuleSource]
from pystray import Icon, MenuItem, Menu  # type: ignore
from PIL import Image, ImageDraw  # type: ignore
import threading
import time
import sys
from datetime import datetime


def get_price():
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}

        # قیمت فعلی
        current = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={
                "ids": "bitcoin",
                "vs_currencies": "usd"
            },
            timeout=10,
            headers=headers
        )
        current.raise_for_status()
        current_price = float(current.json()["bitcoin"]["usd"])

        # قیمت بسته شدن دیروز
        history = requests.get(
            "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart",
            params={
                "vs_currency": "usd",
                "days": 2,
                "interval": "daily"
            },
            timeout=10,
            headers=headers
        )
        history.raise_for_status()

        prices = history.json()["prices"]

        if len(prices) >= 2:
            yesterday_close = float(prices[-2][1])
            change_percent = ((current_price - yesterday_close) / yesterday_close) * 100
            return current_price, yesterday_close, change_percent

        return current_price, current_price, 0

    except Exception as e:
        print(f"Error fetching price: {e}")
        return None, None, None


def create_icon(color):
    """ساخت آیکون دایره‌ای ساده"""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = 4
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=color
    )

    return img


def sleep_until_next_quarter():
    """صبر تا نزدیک‌ترین دقیقه مضرب 15 (00, 15, 30, 45)"""
    now = datetime.now()

    next_minute = (now.minute // 15 + 1) * 15

    if next_minute == 60:
        next_time = now.replace(
            hour=(now.hour + 1) % 24,
            minute=0,
            second=0,
            microsecond=0
        )
    else:
        next_time = now.replace(
            minute=next_minute,
            second=0,
            microsecond=0
        )

    sleep_seconds = (next_time - now).total_seconds()

    if sleep_seconds > 0:
        time.sleep(sleep_seconds)


def update(icon):
    """به‌روزرسانی دقیق سر هر ربع ساعت"""
    error_count = 0

    # اولین اجرا → صبر تا اولین ربع ساعت
    sleep_until_next_quarter()

    while True:
        try:
            price, yesterday_close, change_percent = get_price()

            if price is not None and yesterday_close is not None:

                # تعیین رنگ
                if change_percent > 0.1:
                    color = (0, 200, 0)      # سبز
                elif change_percent < -0.1:
                    color = (220, 0, 0)      # قرمز
                else:
                    color = (255, 200, 0)    # زرد

                icon.icon = create_icon(color)

                arrow = "▲" if change_percent > 0 else "▼" if change_percent < 0 else "•"

                price_diff = price - yesterday_close
                diff_sign = "+" if price_diff > 0 else ""

                title_lines = [
                    f"🗓 Yesterday: ${yesterday_close:,.2f}",
                    f"----------------------------------",
                    f"💰 BTC: ${price:,.2f}",
                    f"📊 Change: {arrow} {abs(change_percent):.2f}%",
                ]

                if yesterday_close != price:
                    title_lines.append(
                        f"💵 Diff: {diff_sign}${price_diff:,.2f}"
                    )

                title_lines.append(
                    f"🕒 {datetime.now().strftime('%H:%M:%S')}"
                )

                icon.title = "\n".join(title_lines)

                error_count = 0

            else:
                error_count += 1
                if error_count > 3:
                    icon.icon = create_icon((255, 165, 0))
                    icon.title = "⚠️ خطا در دریافت قیمت\nاینترنت را بررسی کنید"

        except Exception as e:
            print(f"Error in update loop: {e}")
            error_count += 1
            if error_count > 3:
                icon.icon = create_icon((255, 165, 0))
                icon.title = f"⚠️ خطا: {str(e)[:30]}..."

        # صبر تا ربع ساعت بعدی
        sleep_until_next_quarter()


def on_exit(icon, item):
    icon.stop()
    sys.exit(0)


def main():
    try:
        icon = Icon(
            "btc_tracker",
            create_icon((128, 128, 128)),
            title="BTC Tracker - Waiting for next 15m...",
            menu=Menu(
                MenuItem("خروج", on_exit)
            )
        )

        update_thread = threading.Thread(
            target=update,
            args=(icon,),
            daemon=True
        )
        update_thread.start()

        print("✅ BTC Tracker started")
        print("⏰ Updates at: 00 / 15 / 30 / 45")
        icon.run()

    except Exception as e:
        print(f"❌ Error starting application: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()