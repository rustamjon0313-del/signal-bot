"""Obunachilar, admin buyruqlari va signal tarqatish. Buyruqlar bot ishga tushganda bajariladi."""
import json, logging, re, time
from datetime import datetime
from zoneinfo import ZoneInfo
import config, telegram_bot
from performance import report, advice

log = logging.getLogger("rusvine")
DAY = 86400
PUBLIC = [("start", "Ro'yxatdan o'tish"), ("status", "Obuna holati"), ("strategiyalar", "Strategiya tanlash"),
          ("signal", "Oxirgi signal"), ("stats", "Statistika"), ("help", "Yordam")]
ADMIN = PUBLIC + [("requests", "Yangi arizalar"), ("users", "Obunachilar"), ("extend", "Uzaytirish: /extend ID"),
                  ("cancel", "Bekor qilish: /cancel ID"), ("list", "Global strategiyalar"), ("on", "Yoqish: /on N"),
                  ("off", "O'chirish: /off N"), ("analysis", "Tahlil"), ("pause", "Signalni to'xtatish"),
                  ("resume", "Davom ettirish")]

def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, status TEXT, until INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS user_strategies(user_id INT, strategy TEXT, enabled INT, PRIMARY KEY(user_id, strategy));
    CREATE TABLE IF NOT EXISTS signal_recipients(main_msg INT, user_id INT, msg_id INT);""")

def get(db, key):
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else None

def put(db, key, value):
    db.execute("REPLACE INTO settings VALUES(?,?)", (key, value))

def paused(db):
    return get(db, "paused") == "1"

def say(chat, text, buttons=None):
    extra = {"reply_markup": json.dumps({"inline_keyboard": buttons} if buttons else {"remove_keyboard": True})}
    try:
        telegram_bot.api("sendMessage", chat_id=chat, text=text[:4000], **extra)
    except Exception as ex:
        log.warning("Xabar yuborilmadi: %s", type(ex).__name__)

def setup_commands(db):
    if get(db, "commands") == "1":
        return
    pack = lambda items: json.dumps([{"command": c, "description": d} for c, d in items])
    telegram_bot.api("setMyCommands", commands=pack(PUBLIC))
    telegram_bot.api("setMyCommands", commands=pack(ADMIN),
                     scope=json.dumps({"type": "chat", "chat_id": int(config.ADMIN_ID)}))
    put(db, "commands", "1")

def expire(db):
    for (uid,) in db.execute("SELECT id FROM users WHERE status='ACTIVE' AND until<?", (time.time(),)).fetchall():
        db.execute("UPDATE users SET status='EXPIRED' WHERE id=?", (uid,))
        say(uid, "Obuna muddati tugadi. Uzaytirish uchun /start yuboring.")

def date(ts):
    return datetime.fromtimestamp(ts, ZoneInfo("Asia/Almaty")).strftime("%d.%m.%Y")

def enabled(db, uid, name):
    row = db.execute("SELECT enabled FROM user_strategies WHERE user_id=? AND strategy=?", (uid, name)).fetchone()
    return row is None or bool(row[0])

def keyboard(db, uid):
    return [[{"text": f"{'✅' if enabled(db, uid, n) else '❌'} {n}", "callback_data": f"s:{i}"}]
            for i, n in enumerate(config.STRATEGIES)]

def approve(db, uid):
    row = db.execute("SELECT until FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        return False
    until = int(max(row[0] or 0, time.time()) + 30 * DAY)
    db.execute("UPDATE users SET status='ACTIVE', until=? WHERE id=?", (until, uid))
    say(uid, f"✅ Obuna faol: {date(until)} gacha.")
    return True

def close(db, uid, status):
    db.execute("UPDATE users SET status=?, until=0 WHERE id=?", (status, uid))
    say(uid, "Ariza rad etildi." if status == "REJECTED" else "Obuna bekor qilindi.")

def apply_button(uid):
    return [[{"text": "✅ Tasdiqlash", "callback_data": f"a:{uid}"}, {"text": "❌ Rad etish", "callback_data": f"r:{uid}"}]]

def on_message(db, m):
    uid, text = m.get("from", {}).get("id"), m.get("text", "")
    if not uid or m.get("chat", {}).get("type") != "private" or not text.startswith("/"):
        return
    cmd, *args = text.split()
    cmd = cmd.split("@")[0]
    admin = str(uid) == config.ADMIN_ID
    row = db.execute("SELECT status, until FROM users WHERE id=?", (uid,)).fetchone()
    active = admin or bool(row and row[0] == "ACTIVE" and row[1] > time.time())
    names = list(config.STRATEGIES)
    if cmd == "/start":
        if active or (row and row[0] == "PENDING"):
            say(uid, "Obuna faol." if active else "Arizangiz kutilmoqda.")
            return
        name = m["from"].get("first_name", "")
        db.execute("INSERT INTO users(id,name,status) VALUES(?,?,'PENDING') "
                   "ON CONFLICT(id) DO UPDATE SET status='PENDING', name=excluded.name", (uid, name))
        say(uid, "Arizangiz adminga yuborildi.\nRisk: signallar sinov bosqichida, foyda kafolatlanmaydi.")
        say(config.ADMIN_ID, f"Yangi ariza: {name} ({uid})", apply_button(uid))
    elif cmd == "/status":
        say(uid, "Admin." if admin else f"{row[0]}" + (f", {date(row[1])} gacha" if row[1] else "") if row else "/start yuboring.")
    elif cmd == "/help":
        say(uid, "\n".join(f"/{c} - {d}" for c, d in (ADMIN if admin else PUBLIC)))
    elif cmd in ("/strategiyalar", "/signal", "/stats") and not active:
        say(uid, "Faol obuna kerak. /start")
    elif cmd == "/strategiyalar":
        say(uid, "Strategiyalaringiz (bosib yoqing/o'chiring):", keyboard(db, uid))
    elif cmd == "/signal":
        r = db.execute("SELECT * FROM signals ORDER BY id DESC LIMIT 1").fetchone()
        say(uid, f"RV-{r['id']:05d} {r['symbol']} {r['tf']} {'LONG' if r['side'] == 'BUY' else 'SHORT'}\n"
                 f"{r['strategy']}\nHolat: {r['status']}" if r else "Hali signal yo'q.")
    elif cmd == "/stats":
        say(uid, report(db))
    elif not admin:
        return
    elif cmd == "/requests":
        rows = db.execute("SELECT id,name FROM users WHERE status='PENDING'").fetchall()
        for r in rows:
            say(uid, f"Ariza: {r[1]} ({r[0]})", apply_button(r[0]))
        if not rows:
            say(uid, "Yangi ariza yo'q.")
    elif cmd == "/users":
        rows = db.execute("SELECT id,name,status,until FROM users").fetchall()
        say(uid, "\n".join(f"{r[0]} {r[1]}: {r[2]}" + (f" ({date(r[3])})" if r[3] else "") for r in rows) or "Bo'sh.")
    elif cmd in ("/extend", "/cancel") and args and args[0].isdigit():
        target = int(args[0])
        if cmd == "/extend":
            say(uid, "Uzaytirildi." if approve(db, target) else "Topilmadi.")
        else:
            close(db, target, "EXPIRED")
            say(uid, "Bekor qilindi.")
    elif cmd in ("/on", "/off") and args and args[0].isdigit() and 1 <= int(args[0]) <= len(names):
        put(db, names[int(args[0]) - 1], cmd[1:])
        say(uid, f"{names[int(args[0]) - 1]}: {cmd[1:].upper()}")
    elif cmd == "/list":
        telegram_bot.apply(db)
        say(uid, "\n".join(f"{i}. {n}: {'ON' if config.STRATEGIES[n] else 'OFF'}" for i, n in enumerate(names, 1)))
    elif cmd == "/analysis":
        say(uid, advice(db))
    elif cmd in ("/pause", "/resume"):
        put(db, "paused", "1" if cmd == "/pause" else "0")
        say(uid, "Signallar to'xtatildi." if cmd == "/pause" else "Signallar davom etadi.")

def on_callback(db, q):
    uid = q["from"]["id"]
    kind, _, value = q.get("data", "").partition(":")
    try:
        telegram_bot.api("answerCallbackQuery", callback_query_id=q["id"])
    except Exception:
        pass  # kechikkan tugma javobi
    if kind in ("a", "r") and str(uid) == config.ADMIN_ID:
        row = db.execute("SELECT status FROM users WHERE id=?", (int(value),)).fetchone()
        if not row or row[0] != "PENDING":
            say(uid, "Bu ariza allaqachon ko'rilgan.")
        elif kind == "a":
            approve(db, int(value))
            say(uid, f"{value} tasdiqlandi.")
        else:
            close(db, int(value), "REJECTED")
            say(uid, f"{value} rad etildi.")
    elif kind == "s":
        row = db.execute("SELECT status FROM users WHERE id=?", (uid,)).fetchone()
        if str(uid) != config.ADMIN_ID and (not row or row[0] != "ACTIVE"):
            return
        name = list(config.STRATEGIES)[int(value)]
        db.execute("REPLACE INTO user_strategies VALUES(?,?,?)", (uid, name, int(not enabled(db, uid, name))))
        try:
            telegram_bot.api("editMessageReplyMarkup", chat_id=uid, message_id=q["message"]["message_id"],
                             reply_markup=json.dumps({"inline_keyboard": keyboard(db, uid)}))
        except Exception as ex:
            log.warning("Tugma: %s", type(ex).__name__)

def poll(db):
    init(db)
    try:
        setup_commands(db)
    except Exception as ex:
        log.warning("Menyu: %s", type(ex).__name__)
    expire(db)
    for u in telegram_bot.api("getUpdates", offset=get(db, "offset") or 0)["result"]:
        put(db, "offset", u["update_id"] + 1)
        try:
            if "callback_query" in u:
                on_callback(db, u["callback_query"])
            elif "message" in u:
                on_message(db, u["message"])
        except Exception:
            log.exception("Bitta so'rovda xato")
        db.commit()
    db.commit()

def sender(db):
    """Asosiy chatga yuboradi, keyin faol obunachilarga. Natija xabarlari reply bo'lib boradi."""
    init(db)
    def send(text, photo=None, reply=None):
        main = telegram_bot.send(text, photo=photo, reply=reply)
        if reply:
            targets = db.execute("SELECT r.user_id, r.msg_id FROM signal_recipients r JOIN users u ON u.id=r.user_id "
                                 "WHERE r.main_msg=? AND u.status='ACTIVE' AND u.until>?", (reply, time.time())).fetchall()
        else:
            found = re.search(r"Strategy: (.+)", text)
            names = found.group(1).split(" + ") if found else []
            users = db.execute("SELECT id FROM users WHERE status='ACTIVE' AND until>?", (time.time(),)).fetchall()
            targets = [(u[0], None) for u in users if str(u[0]) not in (config.ADMIN_ID, config.CHAT_ID)
                       and any(enabled(db, u[0], n) for n in names)]
        for uid, msg in targets:
            try:
                sent = telegram_bot.send(text, chat=uid, photo=photo, reply=msg)
                if not reply:
                    db.execute("INSERT INTO signal_recipients VALUES(?,?,?)", (main, uid, sent))
            except Exception as ex:
                log.warning("Obunachiga yuborilmadi: %s", type(ex).__name__)
        return main
    return send
