import config

def plan(bars, side):
    """(entry, sl, tp1, tp2, tp3): fixed 2% stop and 1R/2R/3R targets."""
    s = 1 if side == "BUY" else -1
    entry = bars[-1].c
    risk = entry * (config.STOP_LOSS_PCT / 100)
    sl = entry - s * risk
    tp1 = entry + s * risk
    tp2 = entry + s * risk * 2
    tp3 = entry + s * risk * 3
    return (entry, sl, tp1, tp2, tp3) if min(sl, tp1, tp2, tp3) > 0 else None
