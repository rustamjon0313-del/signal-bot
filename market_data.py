import json, time, urllib.request, urllib.error
from collections import namedtuple
from datetime import datetime
from zoneinfo import ZoneInfo
from config import TIMEFRAMES

Bar = namedtuple("Bar", "start end o h l c v")
NY = ZoneInfo("America/New_York")

def get_json(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))

def valid(b):
    return b.l > 0 and b.l <= min(b.o, b.c) and b.h >= max(b.o, b.c)

def crypto(sym, tf):
    rows = get_json("https://data-api.binance.vision/api/v3/klines"
                    f"?symbol={sym}USDT&interval={tf}&limit=1000")
    bars = [Bar(x[0] // 1000, x[6] // 1000 + 1, *map(float, x[1:6])) for x in rows]
    return [b for b in bars if b.end <= time.time() and valid(b)]

def stock(sym, tf):
    part, rng = {"5m": ("5m", "1mo"), "15m": ("15m", "1mo"), "30m": ("30m", "1mo"), "1d": ("1d", "2y")}.get(tf, ("60m", "6mo"))
    res = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
                   f"?range={rng}&interval={part}")["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    days = {}
    for row in zip(res["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]):
        if None not in row:
            days.setdefault(datetime.fromtimestamp(row[0], NY).date(), []).append(row)
    out, size = [], 4 if tf == "4h" else 1
    for day, rows in days.items():
        close = int(datetime(day.year, day.month, day.day, 16, tzinfo=NY).timestamp())
        for i in range(0, len(rows), size):
            g = rows[i:i + size]
            b = Bar(g[0][0], min(g[0][0] + TIMEFRAMES[tf], close), g[0][1], max(x[2] for x in g),
                    min(x[3] for x in g), g[-1][4], sum(x[5] for x in g))
            if b.end <= time.time() and valid(b):
                out.append(b)
    return out

def load(market, sym, tf):
    return (crypto if market == "crypto" else stock)(sym, tf)
