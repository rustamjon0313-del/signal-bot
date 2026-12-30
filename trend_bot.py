"""30 kripto + 30 aksiya: 15m va 4h trend chizig'i yorilishi, Stop va Take bilan."""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

CRYPTO = ("BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK DOT LTC BCH XLM HBAR "
          "SUI TON NEAR UNI APT ICP ETC ATOM FIL ARB OP AAVE INJ SHIB PEPE").split()
STOCKS = ("AAPL MSFT NVDA GOOGL AMZN META TSLA AVGO BRK-B JPM LLY V MA UNH XOM "
          "COST WMT HD PG JNJ ORCL NFLX AMD CRM BAC KO CVX ABBV PLTR ADBE").split()
FRAMES = {"15m": 900, "4h": 14400}
STOP_ATR = 1.5   # Stop = 1.5 x ATR
RR = 2           # Take = Stop masofasining 2 barobari
NY = ZoneInfo("America/New_York")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


# Har bir sham: (yopilish vaqti, high, low, close)
def crypto(sym, tf):
    rows = get_json("https://data-api.binance.vision/api/v3/klines"
                    f"?symbol={sym}USDT&interval={tf}&limit=200")
    return [(x[6] // 1000 + 1, float(x[2]), float(x[3]), float(x[4]))
            for x in rows if x[6] / 1000 < time.time()]


def stock(sym, tf):
    part, rng = ("15m", "1mo") if tf == "15m" else ("60m", "6mo")
    res = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
                   f"?range={rng}&interval={part}")["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    days = {}
    for t, h, l, c in zip(res["timestamp"], q["high"], q["low"], q["close"]):
        if None not in (h, l, c):
            days.setdefault(datetime.fromtimestamp(t, NY).date(), []).append((t, h, l, c))
    out = []
    for day, bars in days.items():
        end = datetime(day.year, day.month, day.day, 16, tzinfo=NY).timestamp()
        size = 1 if tf == "15m" else 4
        for i in range(0, len(bars), size):
            g = bars[i:i + size]
            close_time = min(g[0][0] + FRAMES[tf], end)
            if close_time <= time.time():
                out.append((int(close_time), max(b[1] for b in g),
                            min(b[2] for b in g), g[-1][3]))
    return out


def pivots(values, pick, k=5):
    return [i for i in range(k, len(values) - k)
            if values[i] == pick(values[i - k:i + k + 1])
            and values[i - k:i + k + 1].count(values[i]) == 1]


def signal(rows):
    """Oxirgi shamda yorilish bo'lsa matn qaytaradi."""
    if len(rows) < 30:
        return []
    _, highs, lows, closes = (list(x) for x in zip(*rows))
    n = len(rows) - 1
    atr = sum(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]),
                  abs(lows[i] - closes[i - 1])) for i in range(n - 13, n + 1)) / 14
    out = []
    for values, pick, sign, name in ((highs, max, 1, "🟢 LONG"),
                                     (lows, min, -1, "🔴 SELL")):
        p = pivots(values[:n], pick)[-2:]
        if len(p) < 2:
            continue
        a, b = p
        slope = (values[b] - values[a]) / (b - a)
        if slope * sign >= 0:
            continue
        before = values[a] + slope * (n - 1 - a)
        now = values[a] + slope * (n - a)
        if (closes[n - 1] - before) * sign <= 0 < (closes[n] - now) * sign:
            entry = closes[n]
            risk = STOP_ATR * atr
            out.append(f"{name}\nKirish: {entry:.8g}\nStop: {entry - sign * risk:.8g}"
                       f"\nTake: {entry + sign * risk * RR:.8g}")
    return out


def send(text):
    data = urllib.parse.urlencode(
        {"chat_id": os.environ["CHAT_ID"], "text": text}).encode()
    url = f"https://api.telegram.org/bot{os.environ['TOKEN']}/sendMessage"
    urllib.request.urlopen(url, data=data, timeout=20).close()


def main():
    try:
        with open("state.json") as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = {}
    found = []
    for symbols, load in ((CRYPTO, crypto), (STOCKS, stock)):
        for sym in symbols:
            for tf, length in FRAMES.items():
                key = f"{sym}-{tf}"
                try:
                    rows = load(sym, tf)
                    # GitHub kechiksa, oxirgi 3 ta shamgacha tekshiradi
                    for i in range(max(0, len(rows) - 3), len(rows)):
                        t = rows[i][0]
                        if t <= state.get(key, 0) or time.time() - t > max(length, 3600):
                            continue
                        found += [f"{sym} ({tf})\n{s}" for s in signal(rows[:i + 1])]
                        state[key] = t
                except Exception as e:
                    print(key, "xato:", e)
                time.sleep(0.1)
    for i in range(0, len(found), 15):
        send("\n\n".join(found[i:i + 15]))
    with open("state.json", "w") as f:
        json.dump(state, f)


if __name__ == "__main__":
    main()
