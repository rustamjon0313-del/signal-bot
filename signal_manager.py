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
    stage, tp3 = sig["tp1_hit"], sig.get("tp3")   # 0, 1 (TP1 olindi), 2 (TP2 olindi)
    stop = (sig["sl"], sig["entry"], sig["tp1"])[stage]
    target = (sig["tp1"], sig["tp2"], tp3)[stage]
    if (worst - stop) * s <= 0:
        gap = (bar.o - stop) * s <= 0
        if not gap and target and (best - target) * s >= 0:
            return "AMBIGUOUS", stop  # tartib noma'lum: yutuq deb hisoblanmaydi
        return ("SL HIT", "BREAKEVEN", "TRAIL STOP")[stage], bar.o if gap else stop
    if tp3 and (best - tp3) * s >= 0:
        sig["tp1_hit"] = 2
        return "TP3 HIT", tp3
    if stage < 2 and (best - sig["tp2"]) * s >= 0:
        sig["tp1_hit"] = 2
        return ("TP2 RUN", None) if tp3 else ("TP2 HIT", sig["tp2"])
    if stage == 0 and (best - sig["tp1"]) * s >= 0:
        sig["tp1_hit"] = 1
        return "TP1 HIT", None
    return None, None

def pnl(sig, price):
    gross = (price / sig["entry"] - 1) * 100 * (1 if sig["side"] == "BUY" else -1)
    return gross, gross - 2 * (config.FEE_PCT + config.SLIPPAGE_PCT)

def create(db, market, sym, tf, strategy, side, levels, info, bar_end, send, draw=None, confluence=1, points=None, spread_value=None):
    # har bir strategiya mustaqil: faqat o'zining ochiq signali takrorni bloklaydi
    if db.execute("SELECT 1 FROM signals WHERE symbol=? AND market=? AND tf=? AND strategy=? AND side=? "
                  "AND status IN ('ACTIVE','TP1 HIT','TP2 RUN')", (sym, market, tf, strategy, side)).fetchone():
        return "duplicate"
    now = int(time.time())
    cur = db.execute("INSERT OR IGNORE INTO signals(symbol,market,strategy,tf,side,entry,sl,tp1,tp2,"
                     "bar_end,created,checked,confluence) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (sym, market, strategy, tf, side, *levels[:4], bar_end, now, bar_end, confluence))
    if not cur.rowcount:
        return "duplicate"
    e, sl, t1, t2 = levels[:4]
    t3 = levels[4] if len(levels) > 4 else None
    db.execute("UPDATE signals SET tp3=?, score=? WHERE id=?", (t3, points and points[0], cur.lastrowid))
    way = "LONG" if side == "BUY" else "SHORT"
    when = datetime.fromtimestamp(now, ZoneInfo("Asia/Almaty")).strftime("%d.%m.%Y %H:%M")
    if isinstance(info, dict):
        analysis = (f"Trend: {info['trend']} | Struktura: {info['structure']}\n"
                    f"Tasdiq: {info['confirms']} | Confluence: {confluence}")
        if info.get("entry_confirmation"):
            analysis += f"\nEntry: {info['entry_confirmation']} — 15M yo‘nalish + 5M tasdiq"
    else:
        analysis = f"Tasdiq: {info}"
    size = min(100, config.RISK_PCT / (abs(e - sl) / e * 100) * 100)
    grade = ""
    if points:
        total, parts = points
        grade = (f"{'🟢' if total >= 75 else '🟡'} SCORE: {total}/100  |  {'KUCHLI SIGNAL' if total >= 75 else 'OGOHLANTIRISH — 75 DAN PAST'}\n" + "━━━━━━━━━━━━━━━━━━\n" + "  •  ".join(f"{k}: {v}" for k, v in parts.items()) + "\n")
    if spread_value is None:
        spread_note = "⚪ Spread: aniqlanmadi — ehtiyotkorlik bilan tekshiring"
    elif spread_value > config.MAX_SPREAD_PCT:
        spread_note = f"🟠 SPREAD YUQORI: {spread_value:.3f}% (me'yor {config.MAX_SPREAD_PCT:.3f}%). Kirishda sirpanish/xarajat yuqori bo'lishi mumkin."
    else:
        spread_note = f"🟢 Spread: {spread_value:.3f}% — me'yor ichida"
    analysis += "\n" + spread_note
    text = (f"🏛 RUSVINE CAPITAL  |  SIGNAL\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{'🟢 BUY / LONG' if side == 'BUY' else '🔴 SELL / SHORT'}  •  {pair(market, sym)}\n"
            f"⏱ Timeframe: {tf.upper()}  |  🧠 {strategy}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📍 ENTRY   {e:.8g}\n🛑 STOP LOSS   {sl:.8g} (−2%)\n"
            f"🎯 TAKE PROFIT 1   {t1:.8g} (+2%)\n🎯 TAKE PROFIT 2   {t2:.8g} (+4%)\n" + (f"🎯 TAKE PROFIT 3   {t3:.8g} (+6%)\n" if t3 else "") +
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{grade}{analysis}\n"
            f"📊 Pozitsiya: hisobning {size:.0f}% gacha ({config.RISK_PCT:g}% risk, leveragesiz)\n"
            f"🆔 RV-{cur.lastrowid:05d}  •  {when} (UTC+5)\n"
            f"⚠️ Risk mavjud. Foyda kafolatlanmaydi.")
    try:
        png = None
        if draw:
            try:
                chart_tf = "15M setup / 5M entry" if isinstance(info, dict) and info.get("entry_confirmation") else tf.upper()
                png = draw(f"{pair(market, sym)} {chart_tf} {way} | {strategy}", levels, analysis)
            except Exception:
                # Grafik xatosi signal yuborishni to'xtatmasin: matnli signalni yuboramiz.
                log.exception("Grafik chizilmadi, matnli signal yuboriladi: %s %s", sym, tf)
                png = None
        try:
            try:
                msg_id = send(text, photo=png, strategy=strategy, db=db, signal_id=cur.lastrowid) if png else send(
                    text, strategy=strategy, db=db, signal_id=cur.lastrowid)
            except TypeError:
                # Testlar va eski send callbacklar uchun oddiy imzo bilan moslik.
                msg_id = send(text, photo=png) if png else send(text)
        except Exception:
            if png:
                # Rasm yuborish xatosi butun signalni yo'qotmasin.
                log.exception("Grafikli xabar yuborilmadi; matnli xabar qayta uriniladi")
                msg_id = send(text)
            else:
                raise
        db.execute("UPDATE signals SET msg_id=? WHERE id=?", (msg_id, cur.lastrowid))
        db.commit()
        return "sent"
    except Exception:
        db.rollback()  # muvaffaqiyatsiz yuborish keyingi skanda qayta uriniladi
        log.exception("Signal Telegramga yuborilmadi: %s %s %s", sym, tf, side)
        return "failed"

def outcome_label(status, net):
    """Yakuniy natijani foyda/zarar/breakeven rangida belgilaydi."""
    if status == "BREAKEVEN" or (net is not None and abs(net) < 0.05):
        return "🟡 B/U — BREAKEVEN"
    if net is not None and net > 0:
        return "🟢 FOYDA"
    return "🔴 ZARAR"


def track(db, load, send):
    for row in db.execute("SELECT * FROM signals WHERE status IN ('ACTIVE','TP1 HIT','TP2 RUN')").fetchall():
        sig = dict(row)
        try:
            bars = load(sig["market"], sig["symbol"], "5m")
            events, price = [], None
            for bar in bars:
                # signal yuborilgan sham o'tkazib yuboriladi: ichidagi ketma-ketlik noma'lum
                if bar.end <= sig["checked"]:
                    continue
                sig["checked"] = bar.end
                status, price = step(sig, bar)
                if status:
                    sig["status"] = status
                    events.append(status)
                elif bar.end - sig["created"] >= config.EXPIRE_BARS * config.TIMEFRAMES[sig["tf"]]:
                    sig["status"], price = "EXPIRED", bar.c
                    events.append("EXPIRED")
                if sig["status"] not in ("ACTIVE", "TP1 HIT", "TP2 RUN"):
                    sig["closed"] = bar.end
                    sig["gross"], sig["net"] = pnl(sig, price)
                    break
            for event in events:
                final = event == sig["status"] and sig["status"] not in ("ACTIVE", "TP1 HIT", "TP2 RUN")
                extra = ""
                if event == "TP1 HIT":
                    heading = "🟡 TP1 BAJARILDI"
                    extra = "\nStop Loss Entry darajasiga surildi. Kuzatuv davom etmoqda."
                elif event == "TP2 RUN":
                    heading = "🟢 TP2 BAJARILDI"
                    extra = "\nStop Loss TP1 darajasiga surildi. TP3 kutilmoqda."
                elif final:
                    heading = outcome_label(sig["status"], sig["net"])
                    extra = (f"\nYakuniy holat: {sig['status']}"
                             f"\nSof PnL: {sig['net']:+.2f}%"
                             f"\nGross PnL: {sig['gross']:+.2f}%")
                else:
                    heading = event
                text = (f"📊 RUSVINE CAPITAL — SIGNAL NATIJASI\n"
                        f"🆔 RV-{sig['id']:05d}  •  {pair(sig['market'], sig['symbol'])}  •  {sig['tf']}\n"
                        f"{heading}{extra}")
                text += link(sig.get("msg_id"))
                if sig.get("msg_id"):
                    send(text, reply=sig["msg_id"])
                else:
                    send(text)
                # Signalning shaxsiy nusxasini olgan obunachilargagina natija yuboriladi.
                recipients = db.execute("SELECT chat_id,msg_id FROM signal_recipients WHERE signal_id=?",
                                         (sig["id"],)).fetchall()
                for recipient in recipients:
                    try:
                        send(text, chat=recipient["chat_id"], reply=recipient["msg_id"])
                    except Exception:
                        log.warning("Obunachiga natija yuborilmadi: %s", recipient["chat_id"])
            keys = ("status", "tp1_hit", "checked", "closed", "gross", "net")
            db.execute(f"UPDATE signals SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                       [sig[k] for k in keys] + [sig["id"]])
            db.commit()
        except Exception as ex:
            log.error("Kuzatuv %s %s", sig["symbol"], type(ex).__name__)
