"""Alohida sifat filtrlari: faqat 15M setup / 5M entry oqimida ishlatiladi."""

def _ema(values, period):
    if len(values) < period:
        return []
    alpha = 2 / (period + 1)
    out = [float(values[0])]
    for value in values[1:]:
        out.append(float(value) * alpha + out[-1] * (1 - alpha))
    return out

def trend_alignment(higher_bars, side):
    """1H narx EMA50 ning to'g'ri tomonida va EMA50 so'nggi 5 shamda yo'nalishda."""
    if side not in ("BUY", "SELL") or len(higher_bars) < 60:
        return False
    closes = [bar.c for bar in higher_bars]
    line = _ema(closes, 50)
    if len(line) < 6:
        return False
    if side == "BUY":
        return closes[-1] > line[-1] and line[-1] > line[-6]
    return closes[-1] < line[-1] and line[-1] < line[-6]

def volume_confirmation(entry_bars, multiplier=1.2, lookback=20):
    """Oxirgi yopilgan 5M sham hajmi oldingi 20 sham o'rtachasidan 1.2x katta."""
    if len(entry_bars) < lookback + 1:
        return False
    previous = [bar.v for bar in entry_bars[-lookback-1:-1]]
    average = sum(previous) / lookback
    return average > 0 and entry_bars[-1].v >= average * multiplier
