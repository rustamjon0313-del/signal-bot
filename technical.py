"""SMC va Volume Profile hisoblari (faqat yopilgan shamlar)."""

def volume_profile(bars, bins=24):
    """(POC, VAH, VAL). Sham hajmi uning tipik narxiga yoziladi (taxminiy profil)."""
    low, high = min(b.l for b in bars), max(b.h for b in bars)
    step = (high - low) / bins or 1
    vol = [0.0] * bins
    for b in bars:
        vol[min(int(((b.h + b.l + b.c) / 3 - low) / step), bins - 1)] += b.v
    poc = i = j = max(range(bins), key=vol.__getitem__)
    got, total = vol[poc], sum(vol)
    while got < 0.7 * total and (i > 0 or j < bins - 1):
        below = vol[i - 1] if i > 0 else -1
        above = vol[j + 1] if j < bins - 1 else -1
        if above >= below:
            j, got = j + 1, got + above
        else:
            i, got = i - 1, got + below
    return low + (poc + 0.5) * step, low + (j + 1) * step, low + i * step

def fvg(bars, side, look=20):
    """Hali to'liq yopilmagan oxirgi Fair Value Gap: (past, baland) yoki None."""
    s, n = 1 if side == "BUY" else -1, len(bars)
    for i in range(n - 2, n - look, -1):
        a, c = bars[i - 2], bars[i]
        edge, far = (a.h, c.l) if s == 1 else (a.l, c.h)
        if (far - edge) * s > 0 and all(((x.l if s == 1 else x.h) - edge) * s > 0 for x in bars[i + 1:-1]):
            return tuple(sorted((edge, far)))

def order_block(bars, side, look=30):
    """Structure yorilishidan (BOS) oldingi oxirgi teskari sham: (past, baland, BOS darajasi)."""
    s, n = 1 if side == "BUY" else -1, len(bars)
    for i in range(n - 2, n - look, -1):
        before = bars[i - 12:i]
        level = max(x.h for x in before) if s == 1 else min(x.l for x in before)
        if (bars[i].c - level) * s > 0 and (bars[i - 1].c - level) * s <= 0:
            for x in reversed(before):
                if (x.c - x.o) * s < 0:
                    return x.l, x.h, level

def vwap(bars, n=50):
    """Siljuvchi VWAP: oxirgi n sham."""
    out = []
    for i in range(len(bars)):
        part = bars[max(0, i - n + 1):i + 1]
        out.append(sum((b.h + b.l + b.c) / 3 * b.v for b in part) / (sum(b.v for b in part) or 1)
                   if any(b.v for b in part) else bars[i].c)
    return out

def bollinger(close, n=20, k=2):
    mid, up, low = [], [], []
    for i in range(len(close)):
        part = close[max(0, i - n + 1):i + 1]
        m = sum(part) / len(part)
        d = (sum((x - m) ** 2 for x in part) / len(part)) ** 0.5
        mid.append(m); up.append(m + k * d); low.append(m - k * d)
    return mid, up, low

def fibonacci(bars, side, n=60):
    """Oxirgi harakatning 0.5 va 0.618 qaytish darajalari yoki None."""
    part = bars[-n:]
    hi = max(range(len(part)), key=lambda i: part[i].h)
    lo = min(range(len(part)), key=lambda i: part[i].l)
    top, bottom = part[hi].h, part[lo].l
    if (side == "BUY" and lo < hi) or (side == "SELL" and hi < lo):
        size = top - bottom
        return tuple(top - r * size if side == "BUY" else bottom + r * size for r in (0.5, 0.618))

def divergence(bars, side, rsi_values):
    """Narx yangi tub/cho'qqi qilgan, RSI esa tasdiqlamagan."""
    s = 1 if side == "BUY" else -1
    v = [(b.l if s == 1 else -b.h) for b in bars[-60:]]
    r = rsi_values[-60:]
    p = [i for i in range(3, len(v) - 1) if v[i] == min(v[i - 3:i + 4])]
    if len(p) > 1:
        a, b = p[-2], p[-1]
        return v[b] < v[a] and (r[b] - r[a]) * s > 0 and len(v) - b <= 8
    return False
