"""Spread, yangilik va kunlik zarar filtrlari."""
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import config
from market_data import get_json
from performance import r_value

def spread_ok(market, sym):
    """Faqat kripto: aksiyalar uchun ishonchli bepul bid/ask manbasi yo'q."""
    if market != "crypto":
        return True
    try:
        q = get_json(f"https://data-api.binance.vision/api/v3/ticker/bookTicker?symbol={sym}USDT")
        bid, ask = float(q["bidPrice"]), float(q["askPrice"])
        return bid > 0 and (ask - bid) / bid * 100 <= config.MAX_SPREAD_PCT
    except Exception:
        return False  # tekshirib bo'lmasa, signal yuborilmaydi

def news_blocked(now=None):
    """config.NEWS_EVENTS dagi vaqtlar atrofida signal to'xtatiladi (qo'lda kiritiladi)."""
    now = now or time.time()
    zone = ZoneInfo("Asia/Almaty")
    return any(abs(now - datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=zone).timestamp())
               <= config.NEWS_MINUTES * 60 for t in config.NEWS_EVENTS)

def daily_loss_hit(db):
    rows = db.execute("SELECT * FROM signals WHERE net IS NOT NULL AND closed>=?", (time.time() - 86400,))
    return sum(r_value(r) for r in rows) <= -config.MAX_DAILY_LOSS_R
