from config import ATR_BUFFER, MIN_RISK_ATR, MAX_RISK_ATR, TP1_R, TP2_R, TP3_R
from strategies import atr, swings

def plan(bars, side):
    """(entry, sl, tp1, tp2) yoki None."""
    s, a, entry = (1 if side == "BUY" else -1), atr(bars), bars[-1].c
    recent = [x.l if s == 1 else x.h for x in bars[-5:]]
    near = [v for v in swings(bars[-40:], s == -1)[-1:] if 0 < (entry - v) * s <= 3 * a]
    level = (min if s == 1 else max)(recent + near)
    sl = level - s * ATR_BUFFER * a
    risk = (entry - sl) * s
    if not a or not MIN_RISK_ATR * a <= risk <= MAX_RISK_ATR * a:
        return None
    tp1, tp2 = entry + s * TP1_R * risk, entry + s * TP2_R * risk
    tp3 = entry + s * TP3_R * risk
    return (entry, sl, tp1, tp2, tp3) if min(sl, tp1, tp2, tp3) > 0 else None
