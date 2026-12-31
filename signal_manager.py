import time
from datetime import datetime
from zoneinfo import ZoneInfo
import logging
import config

log = logging.getLogger("rusvine")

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
    target = sig["tp2"] if sig["tp1_hit"] else sig["tp1"]
    if (worst - stop) * s <= 0:
        if (bar.o - stop) * s <= 0 and not sig["tp1_hit"]:
            return "SL HIT", bar.o  # gap
        if (best - target) * s >= 0 and (bar.o - stop) * s > 0:
            return "AMBIGUOUS", stop  # tartib noma'lum: yutuq deb hisoblanmaydi
        price = bar.o if (bar.o - stop) * s < 0 else stop
        return ("BREAKEVEN" if sig["tp1_hit"] else "SL HIT"), price
    if (best - sig["tp2"]) * s >= 0:
        sig["tp1_hit"] = 1
        return "TP2 HIT", sig["tp2"]
    if not sig["tp1_hit"] and (best - sig["tp1"]) * s >= 0:
        sig["tp1_hit"] = 1
        return "TP1 HIT", None
    return None, None

def pnl(sig, price):
    gross = (price / sig["entry"] - 1) * 100 * (1 if sig["side"] == "BUY" else -1)
    return gross, gross - 2 * (config.FEE_PCT + config.SLIPPAGE_PCT)

def create(db, market, sym, tf, strategy, side, levels, info, bar_end, send, draw=None, confluence=1):
    # har bir strategiya mustaqil: faqat o'zining ochiq signali takrorni bloklaydi
    if db.execute("SELECT 1 FROM signals WHERE symbol=? AND market=? AND tf=? AND strategy=? AND side=? "
                  "AND status IN ('ACTIVE','TP1 HIT')", (sym, market, tf, strategy, side)).fetchone():
        return
    now = int(time.time())
    cur = db.execute("INSERT OR IGNORE INTO signals(symbol,market,strategy,tf,side,entry,sl,tp1,tp2,"
                     "bar_end,created,checked,confluence) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (sym, market, strategy, tf, side, *levels, bar_end, now, now, confluence))
    if not cur.rowcount:
        return
    e, sl, t1, t2 = levels
    way = "LONG" if side == "BUY" else "SHORT"
    when = datetime.fromtimestamp(now, ZoneInfo("Asia/Almaty")).strftime("%d.%m.%Y %H:%M")
    if isinstance(info, dict):
        analysis = (f"Trend: {info['trend']} | Struktura: {info['structure']}\n"
                    f"Tasdiq: {info['confirms']} | Confluence: {confluence}")
    else:
        analysis = f"Tasdiq: {info}"
    text = (f"RUSVINE CAPITAL SIGNALS\n\n{'🟢' if side == 'BUY' else '🔴'} {way}\n"
            f"Asset: {pair(market, sym)}\nStrategy: {strategy}\nTimeframe: {tf.upper()}\n\n"
            f"Entry: {e:.8g}\nStop Loss: {sl:.8g}\nTP1: {t1:.8g}\nTP2: {t2:.8g}\n"
            f"Risk/Reward: 1:{config.TP2_R}\nSignal ID: RV-{cur.lastrowid:05d}\nStatus: ACTIVE\n"
            f"Vaqt: {when} (Almaty)\n\n{analysis}\nRisk Warning: Trading involves risk.")
    try:
        png = None
        if draw:
            try:
                png = draw(f"{pair(market, sym)} {tf.upper()} {way} | {strategy}", levels, analysis)
            except Exception:
                log.exception("Grafik chizilmadi: %s %s", sym, tf)
                raise
        msg_id = send(text, photo=png) if png else send(text)
        db.execute("UPDATE signals SET msg_id=? WHERE id=?", (msg_id, cur.lastrowid))
        db.commit()
    except Exception as ex:
        db.rollback()  # yuborilmagan signal saqlanmaydi
        log.error("Yuborilmadi: %s", type(ex).__name__)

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
            log.error("Kuzatuv %s %s", sig["symbol"], type(ex).__name__)
