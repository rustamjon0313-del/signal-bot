"""Walk-forward: ball chegarasi o'tmishda tanlanadi, keyingi (ko'rilmagan) davrda sinaladi."""
import sys
import config
from market_data import load
from backtest import run
from performance import line

def walk_forward(trades, folds=4, choices=(75, 80, 85)):
    trades = sorted(trades, key=lambda t: t["closed"])
    size = len(trades) // (folds + 1)
    test_all = []
    for k in range(1, folds + 1):
        train, test = trades[:k * size], trades[k * size:(k + 1) * size]
        total = lambda m: sum(t["net"] for t in train if t["score"] >= m)
        best = max(choices, key=total)
        test_all += [t for t in test if t["score"] >= best]
        print(f"Bo'lak {k}: tanlangan ball {best}, sinov savdolari {sum(t['score'] >= best for t in test)}")
    return test_all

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
        print(f"\n===== walk-forward {market} {tf} =====")
        if len(trades) < 50:
            print(f"Savdo kam ({len(trades)}), xulosa qilib bo'lmaydi")
            continue
        out = walk_forward(trades)
        print(line("OUT-OF-SAMPLE", out, len(out)))
