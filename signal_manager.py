import time
from datetime import datetime
from zoneinfo import ZoneInfo
import config

def pair(market, sym):
    return f"{sym}/USDT" if market == "crypto" else sym

def link(msg_id):
    """Faqat kanal/superguruhda ishlaydi (@nom yoki -100...)."""
    chat = config.CHAT_ID
    if msg_id and chat.startswith("@"):
        return f"\nSignal: https://t.me/{chat[1:]}/{msg_id}"
    if msg_id and chat.startswith("-100"):
        return f"\nSignal: https://t.me/c/{chat[4:]}/{msg_id}"
    return ""

def step(sig, bar):
    """Bitta shamni qo'llaydi: (yangi holat yoki None, chiqish narxi). Noaniqlikda yomon variant."""
    s = 1 if sig["side"] == "BUY" else -1
    worst, best = (bar.l, bar.h) if s == 1 else (bar.h, bar.l)
    stop = sig["entry"] if sig["tp1_hit"] else sig["sl"]
    if (worst - stop) * s <= 0:
        price = bar.o if (bar.o - stop) * s < 0 else stop  # gap
        return ("BREAK EVEN" if sig["tp1_hit"] else "STOP LOSS HIT"), price
    if (best - sig["tp2"]) * s >= 0 and (sig["tp1_hit"] or (worst - sig["entry"]) * s > 0):
        sig["tp1_hit"] = 1
        return "TP2 HIT", sig["tp2"]
    if not sig["tp1_hit"] and (best - sig["tp1"]) * s >= 0:
        sig["tp1_hit"] = 1
        return "TP1 HIT", None
    return None, None

def pnl(sig, price):
    gross = (price / sig["entry"] - 1) * 100 * (1 if sig["side"] == "BUY" else -1)
    return gross, gross - 2 * (config.FEE_PCT + config.SLIPPAGE_PCT)

def create(db, market, sym, tf, strategy, side, levels, note, bar_end, send):
    # bitta aktivda bir vaqtda faqat bitta ochiq signal
    if db.execute("SELECT 1 FROM signals WHERE symbol=? AND market=? "
                  "AND status IN ('ACTIVE','TP1 HIT')", (sym, market)).fetchone():
        return
    now = int(time.time())
    cur = db.execute("INSERT OR IGNORE INTO signals(symbol,market,strategy,tf,side,entry,sl,tp1,tp2,"
                     "bar_end,created,checked) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (sym, market, strategy, tf, side, *levels, bar_end, now, now))
    if not cur.rowcount:
        return
    e, sl, t1, t2 = levels
    when = datetime.fromtimestamp(now, ZoneInfo("Asia/Almaty")).strftime("%d.%m.%Y %H:%M")
    try:
        msg_id = send(f"RUSVINE CAPITAL\n\n{'🟢' if side == 'BUY' else '🔴'} {side}\n\n"
             f"Aktiv: {pair(market, sym)}\nStrategiya: {strategy}\nTimeframe: {tf.upper()}\n\n"
             f"Entry: {e:.8g}\nStop Loss: {sl:.8g}\nTake Profit 1: {t1:.8g}\nTake Profit 2: {t2:.8g}\n"
             f"Risk/Reward: 1:{config.TP2_R}\n\nSignal ID: RV-{cur.lastrowid:05d}\n"
             f"Vaqt: {when} (Almaty)\nTasdiq: {note}")
        db.execute("UPDATE signals SET msg_id=? WHERE id=?", (msg_id, cur.lastrowid))
        db.commit()
    except Exception as ex:
        db.rollback()  # yuborilmagan signal saqlanmaydi
        print("Telegram:", type(ex).__name__)

def track(db, load, send):
    for row in db.execute("SELECT * FROM signals WHERE status IN ('ACTIVE','TP1 HIT')").fetchall():
        sig = dict(row)
        try:
            bars = load(sig["market"], sig["symbol"], "5m")
            events, price = [], None
            for bar in bars:
                # signal yuborilgan sham o'tkazib yuboriladi: ichidagi ketma-ketlik noma'lum
                if bar.start < sig["created"] or bar.end <= sig["checked"]:
                    continue
                sig["checked"] = bar.end
                status, price = step(sig, bar)
                if status:
                    sig["status"] = status
                    events.append(status)
                elif bar.end - sig["created"] >= config.EXPIRE_BARS * config.TIMEFRAMES[sig["tf"]]:
                    sig["status"], price = "EXPIRED", bar.c
                    events.append("EXPIRED")
                if sig["status"] not in ("ACTIVE", "TP1 HIT"):
                    sig["closed"] = bar.end
                    sig["gross"], sig["net"] = pnl(sig, price)
                    break
            for status in events:
                extra = f"\nSof PnL: {sig['net']:+.2f}%" if sig["net"] is not None and status == sig["status"] else ""
                if status == "TP1 HIT":
                    extra += "\nStop Loss Entry darajasiga surildi"
                text = f"RV-{sig['id']:05d} {pair(sig['market'], sig['symbol'])} {sig['tf']}\n{status}{extra}"
                text += link(sig.get("msg_id"))
                if sig.get("msg_id"):
                    send(text, reply=sig["msg_id"])
                else:
                    send(text)
            keys = ("status", "tp1_hit", "checked", "closed", "gross", "net")
            db.execute(f"UPDATE signals SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                       [sig[k] for k in keys] + [sig["id"]])
            db.commit()
        except Exception as ex:
            print("Kuzatuv", sig["symbol"], type(ex).__name__)
