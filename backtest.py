"""python backtest.py  — tarixiy sinov. Jonli qoidalar bilan bir xil."""
import sys
import config
from market_data import load
from strategies import check
from risk_manager import plan
from signal_manager import step, pnl
from scoring import score
from performance import line

def run(bars, tf):
    trades, busy = [], {}
    for i in range(210, len(bars) - 1):
        window = bars[max(0, i - 499):i + 1]   # faqat o'tmish
        for name, side, *_ in check(window):
            levels = plan(window, side)
            points = levels and score(window, side, 1)
            if not points or points[0] < config.MIN_SCORE:
                continue
            if not levels or busy.get((name, side), 0) > i:
                continue
            sig = dict(zip(("entry", "sl", "tp1", "tp2", "tp3"), levels), side=side, tp1_hit=0, strategy=name, score=points[0])
            for j in range(i + 1, len(bars)):
                status, price = step(sig, bars[j])
                if status in (None, "TP1 HIT", "TP2 RUN") and j - i >= config.EXPIRE_BARS:
                    status, price = "EXPIRED", bars[j].c
                if status not in (None, "TP1 HIT", "TP2 RUN"):
                    sig["gross"], sig["net"] = pnl(sig, price)
                    sig["tf"] = tf
                    sig.update(status=status, closed=bars[j].end)
                    trades.append(sig)
                    busy[(name, side)] = j
                    break
            else:
                busy[(name, side)] = len(bars)
    return trades

if __name__ == "__main__":
    market = sys.argv[1] if len(sys.argv) > 1 else "crypto"
    symbols = sys.argv[2:] or (["BTC", "ETH", "SOL"] if market == "crypto" else ["AAPL", "MSFT", "NVDA"])
    for tf in config.SCAN_TIMEFRAMES:
        trades = []
        for sym in symbols:
            try:
                trades += run(load(market, sym, tf), tf)
            except Exception as ex:
                print(sym, tf, "ma'lumot olinmadi:", ex)
        trades.sort(key=lambda t: t["closed"])
        print(f"\n===== {market} {tf} {symbols} =====")
        for name in config.STRATEGIES:
            sel = [t for t in trades if t["strategy"] == name]
            print(line(name, sel, len(sel)))
