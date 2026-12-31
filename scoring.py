"""100 ballik baholash. Qoidaga asoslangan, o'qitilgan AI emas."""
from strategies import ema, rsi, structure, swings
from technical import volume_profile, fvg, order_block, vwap, fibonacci, divergence
from chart_math import rsi_series

def score(b, side, strategies, higher=None):
    """(ball, qismlar) yoki katta timeframe qarshi bo'lsa None."""
    s = 1 if side == "BUY" else -1
    close = [x.c for x in b]
    cur = b[-1]
    e20, e50, e200 = (ema(close, n)[-1] for n in (20, 50, 200))
    aligned = True
    if higher and len(higher) >= 60:
        hc = [x.c for x in higher]
        aligned = (hc[-1] - ema(hc, 50)[-1]) * s > 0
        if not aligned:
            return None
    st = structure(b[-100:])
    macd = [x - y for x, y in zip(ema(close, 12), ema(close, 26))]
    hist = [x - y for x, y in zip(macd, ema(macd, 9))]
    r = rsi(close)
    rvol = cur.v / (sum(x.v for x in b[-21:-1]) / 20 or 1)
    low_side = swings(b[-60:-1], s == -1)
    wick = cur.l if s == 1 else cur.h
    swept = bool(low_side) and any((wick - low_side[-1]) * s < 0 < (x.c - low_side[-1]) * s for x in (cur,))
    zone = fvg(b, side) or order_block(b, side)
    poc = volume_profile(b[-100:])[0]
    fib = fibonacci(b, side)
    in_fib = bool(fib) and min(fib) <= wick <= max(fib)
    diverge = divergence(b, side, rsi_series(close))
    wrong_vwap = (cur.c - vwap(b[-100:])[-1]) * s < 0
    parts = {
        "Structure": 20 if st == ("UP" if s == 1 else "DOWN") else 12 if st == "RANGE" else 0,
        "Strategiya": {1: 17, 2: 22}.get(strategies, 25),
        "Volume": (15 if rvol >= 1.5 else 11 if rvol >= 1 else 4) - 4 * wrong_vwap,
        "Trend": 5 * (((e20 - e50) * s > 0) + ((e50 - e200) * s > 0) + aligned),
        "Momentum": 5 * (((45 <= r < 70 if s == 1 else 30 < r <= 55) or diverge) + ((hist[-1] - hist[-2]) * s > 0)),
        "Liquidity": 6 * swept + 5 * ((cur.c - poc) * s > 0) + 4 * bool(zone or in_fib),
    }
    return sum(parts.values()), parts
