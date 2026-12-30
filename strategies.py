"""Har bir funksiya: (nom, "BUY"/"SELL") yoki hech narsa. Faqat yopilgan shamlar."""
from config import STRATEGIES, MIN_CONFIRMS

def ema(v, n):
    out, k = [v[0]], 2 / (n + 1)
    for x in v[1:]:
        out.append(x * k + out[-1] * (1 - k))
    return out

def atr(b, n=14):
    return sum(max(x.h - x.l, abs(x.h - p.c), abs(x.l - p.c))
               for p, x in zip(b[-n - 1:-1], b[-n:])) / n

def rsi(c, n=14):
    d = [y - x for x, y in zip(c, c[1:])]
    up = sum(max(x, 0) for x in d[:n]) / n
    dn = sum(max(-x, 0) for x in d[:n]) / n
    for x in d[n:]:
        up, dn = (up * (n - 1) + max(x, 0)) / n, (dn * (n - 1) + max(-x, 0)) / n
    return 100 * up / (up + dn) if up + dn else 50

def swings(b, high, k=3):
    v = [x.h if high else -x.l for x in b]
    return [abs(v[i]) for i in range(k, len(v) - k) if v[i] == max(v[i - k:i + k + 1])]

def structure(b):
    h, l = swings(b, True), swings(b, False)
    if len(h) > 1 and len(l) > 1:
        if h[-1] > h[-2] and l[-1] > l[-2]: return "UP"
        if h[-1] < h[-2] and l[-1] < l[-2]: return "DOWN"
    return "RANGE"

def check(b):
    """[(strategiya, tomon, tasdiqlar)] oxirgi yopilgan sham uchun."""
    if len(b) < 210:
        return []
    close = [x.c for x in b]
    cur, prev, a = b[-1], b[-2], atr(b)
    e50, e200 = ema(close, 50)[-1], ema(close, 200)[-1]
    macd = [x - y for x, y in zip(ema(close, 12), ema(close, 26))]
    hist = [x - y for x, y in zip(macd, ema(macd, 9))]
    r, trend = rsi(close), structure(b[-100:])
    vol = cur.v > sum(x.v for x in b[-21:-1]) / 20
    found = []
    for side, s in (("BUY", 1), ("SELL", -1)):
        buy = s == 1
        green = (cur.c - cur.o) * s > 0
        old = b[-60:-1]
        # himoya darajasi (BUY: support) va yoriladigan daraja (BUY: resistance)
        base, wall = swings(old, not buy), swings(b[-60:-10], buy)
        major = (min(x.l for x in b[-52:-2]) if buy else max(x.h for x in b[-52:-2]))
        wick = cur.l if buy else cur.h
        hits = []
        if (prev.c - major) * s < 0 < (cur.c - major) * s and green:
            hits.append("FALSE BREAKOUT")
        if base and (wick - base[-1]) * s < 0 < (cur.c - base[-1]) * s and (prev.c - base[-1]) * s > 0 and green:
            hits.append("LIQUIDITY SWEEP")
        if wall:
            lv = wall[-1]
            broke = any((b[i - 1].c - lv) * s <= 0 < (b[i].c - lv) * s for i in range(-10, -1))
            if broke and (wick - lv) * s <= 0.2 * a and (cur.c - lv) * s > 0 and green:
                hits.append("BREAKOUT + RETEST")
        if (green and (prev.c - prev.o) * s < 0 and (cur.c - prev.o) * s > 0
                and (cur.o - prev.c) * s <= 0 and (cur.c - e50) * s > 0
                and trend != ("DOWN" if buy else "UP")):
            hits.append("ENGULFING")
        if any(sum(abs(y - lv) <= 0.5 * a for y in base) >= 2 and (wick - lv) * s <= 0.25 * a
               and (cur.c - lv) * s > 0.25 * a and (prev.c - lv) * s > 0 for lv in base[-5:]) and green:
            hits.append("SUPPORT / RESISTANCE")
        if ((e50 - e200) * s > 0 and (cur.c - e200) * s > 0
                and ((prev.l if buy else prev.h) - e50) * s <= 0
                and (cur.c - (prev.h if buy else prev.l)) * s > 0):
            hits.append("TREND PULLBACK")
        ok = []
        if (r < 70 if buy else r > 30): ok.append(f"RSI {r:.0f}")
        if (hist[-1] - hist[-2]) * s > 0: ok.append("MACD")
        if vol: ok.append("Volume")
                if len(ok) >= MIN_CONFIRMS and (e50 - e200) * s > 0 and trend != ("DOWN" if buy else "UP"):
            note = ", ".join(ok) + f", struktura {trend}, EMA50{'>' if e50 > e200 else '<'}EMA200"
            found += [(n, side, note) for n in hits if STRATEGIES[n]]
    return found
