"""30 kripto + 30 aksiya: kunlik grafikda avtomatik trend chizig'i yorilishi."""
import json
import os
import time
import urllib.parse
import urllib.request

CRYPTO = ("BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK DOT LTC BCH XLM HBAR "
          "SUI TON NEAR UNI APT ICP ETC ATOM FIL ARB OP AAVE INJ SHIB PEPE").split()
STOCKS = ("AAPL MSFT NVDA GOOGL AMZN META TSLA AVGO BRK-B JPM LLY V MA UNH XOM "
          "COST WMT HD PG JNJ ORCL NFLX AMD CRM BAC KO CVX ABBV PLTR ADBE").split()


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def crypto(sym):
    rows = get_json("https://data-api.binance.vision/api/v3/klines"
                    f"?symbol={sym}USDT&interval=1d&limit=120")[:-1]
    if time.time() - rows[-1][6] / 1000 > 36 * 3600:
        return None
    return [(float(x[2]), float(x[3]), float(x[4])) for x in rows]


def stock(sym):
    res = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
                   "?range=6mo&interval=1d")["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    rows = [(t, (h, l, c)) for t, h, l, c in
            zip(res["timestamp"], q["high"], q["low"], q["close"]) if c]
    if time.time() - rows[-1][0] < 7 * 3600:   # bugungi sham hali yopilmagan
        rows.pop()
    if time.time() - rows[-1][0] > 36 * 3600:  # yangi sham yo'q (dam olish kuni)
        return None
    return [r for _, r in rows]


def pivots(values, pick, k=5):
    return [i for i in range(k, len(values) - k)
            if values[i] == pick(values[i - k:i + k + 1])
            and values[i - k:i + k + 1].count(values[i]) == 1]


def breakouts(rows):
    highs, lows, closes = (list(x) for x in zip(*rows))
    n = len(rows) - 1
    out = []
    for values, pick, sign, name in (
            (highs, max, 1, "🟢 Pasayuvchi trend chizig'i yuqoriga yorildi"),
            (lows, min, -1, "🔴 O'suvchi trend chizig'i pastga yorildi")):
        p = pivots(values[:n], pick)[-2:]
        if len(p) < 2:
            continue
        a, b = p
        slope = (values[b] - values[a]) / (b - a)
        if slope * sign >= 0:
            continue

        def line(i):
            return values[a] + slope * (i - a)

        if (closes[n - 1] - line(n - 1)) * sign <= 0 < (closes[n] - line(n)) * sign:
            out.append(f"{name}\nChiziq: {line(n):.8g} | Narx: {closes[n]:.8g}")
    return out


def send(text):
    data = urllib.parse.urlencode(
        {"chat_id": os.environ["CHAT_ID"], "text": text}).encode()
    url = f"https://api.telegram.org/bot{os.environ['TOKEN']}/sendMessage"
    urllib.request.urlopen(url, data=data, timeout=20).close()


def main():
    found, failed = [], []
    for symbols, load in ((CRYPTO, crypto), (STOCKS, stock)):
        for sym in symbols:
            try:
                rows = load(sym)
                if rows:
                    found += [f"{sym}: {s}" for s in breakouts(rows)]
            except Exception as e:
                failed.append(sym)
                print(sym, "xato:", e)
            time.sleep(0.5)
    for i in range(0, len(found), 15):
        send("\n\n".join(found[i:i + 15]))
    if not found:
        send("Bugun yorilish yo'q.")
    if failed:
        send("Ma'lumot olinmadi: " + ", ".join(failed))


if __name__ == "__main__":
    main()
