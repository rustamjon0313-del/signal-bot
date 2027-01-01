import json, time, uuid, urllib.parse, urllib.request, logging

log = logging.getLogger('rusvine.telegram')
import config
from performance import report, advice

def api(method, **data):
    url = f"https://api.telegram.org/bot{config.TOKEN}/{method}"
    with urllib.request.urlopen(url, urllib.parse.urlencode(data).encode(), timeout=20) as r:
        return json.load(r)

def _admin(chat_id):
    return str(chat_id) == str(config.ADMIN_ID) and bool(config.ADMIN_ID)

def _active(db, chat_id):
    row = db.execute("SELECT active_until FROM users WHERE chat_id=?", (str(chat_id),)).fetchone()
    return bool(row and int(row["active_until"] or 0) > int(time.time()))

def _keyboard(rows):
    return json.dumps({"inline_keyboard": rows}, ensure_ascii=False)

def _menu_keyboard(is_admin, opened=False):
    # Telegram botlarida ekran burchagiga maxsus suzuvchi tugma qo'yib bo'lmaydi.
    # Shu sababli xabar ostida ixcham 4-katakli inline tugma ishlatiladi.
    if not opened:
        return _keyboard([[{"text":"▦", "callback_data":"m:open"}]])
    rows = json.loads(_admin_keyboard() if is_admin else _subscriber_keyboard())["inline_keyboard"]
    rows.append([{"text":"✖️ Menyuni yopish", "callback_data":"m:close"}])
    return _keyboard(rows)

def _send_text(chat, text, keyboard=None, reply=None):
    data = {"chat_id": str(chat), "text": text}
    if keyboard:
        data["reply_markup"] = keyboard
    if reply:
        data["reply_to_message_id"] = reply
    return api("sendMessage", **data)["result"]["message_id"]

def send(text, chat=None, reply=None, photo=None, strategy=None, db=None, signal_id=None):
    # Umumiy kanalga yuborish saqlanadi. Shaxsiy nusxalar har bir obunachining tanloviga bog'liq.
    target = chat or config.CHAT_ID
    data = {"chat_id": target}
    if reply:
        data.update(reply_to_message_id=reply, allow_sending_without_reply="true")
    if not photo:
        sent = api("sendMessage", text=text, **data)
    else:
        data["caption"] = text[:1024]
        edge = uuid.uuid4().hex
        body = b"".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                        for k, v in data.items())
        body += (f'--{edge}\r\nContent-Disposition: form-data; name="photo"; filename="chart.png"\r\n'
                 "Content-Type: image/png\r\n\r\n").encode() + photo + f"\r\n--{edge}--\r\n".encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{config.TOKEN}/sendPhoto", body,
                                     {"Content-Type": f"multipart/form-data; boundary={edge}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            sent = json.load(r)
        if len(text) > 1024:
            try:
                api("sendMessage", text=text[1024:], chat_id=data["chat_id"],
                    reply_to_message_id=sent["result"]["message_id"], allow_sending_without_reply="true")
            except Exception:
                pass
    # Faqat yangi signal yaratilganda, shaxsiy obunachilarga nusxa yuboriladi.
    if strategy and db is not None and signal_id is not None and not chat:
        users = db.execute("SELECT chat_id FROM users WHERE active_until>?", (int(time.time()),)).fetchall()
        for user in users:
            cid = user["chat_id"]
            pref = db.execute("SELECT enabled FROM user_strategies WHERE chat_id=? AND strategy=?",
                              (cid, strategy)).fetchone()
            if pref and not pref["enabled"]:
                continue
            try:
                mid = _send_text(cid, text)
                db.execute("INSERT OR REPLACE INTO signal_recipients(signal_id,chat_id,msg_id) VALUES(?,?,?)",
                           (signal_id, cid, mid))
            except Exception:
                # Bloklangan yoki botni ochmagan foydalanuvchi boshqalarga xalaqit bermaydi.
                continue
        db.commit()
    time.sleep(1)
    return sent["result"]["message_id"]

def _set_commands():
    # Pastki chapdagi Telegram Menu (4 kvadrat) uchun buyruqlar.
    # Oddiy foydalanuvchilarga admin buyrug'i ko'rsatilmaydi.
    public_commands = [
        {"command":"start","description":"Bosh menyu"},
        {"command":"strategiyalar","description":"Shaxsiy strategiyalar"},
        {"command":"signal","description":"Oxirgi signal holati"},
        {"command":"stats","description":"Statistika"},
        {"command":"analysis","description":"Bozor va strategiya tahlili"},
        {"command":"obuna","description":"Obuna holati"},
        {"command":"yordam","description":"Yordam va aloqa"}
    ]
    api("setMyCommands", commands=json.dumps(public_commands, ensure_ascii=False))
    # Admin uchun aynan o'z chatida alohida kengaytirilgan Menu.
    if config.ADMIN_ID:
        admin_commands = public_commands + [
            {"command":"admin","description":"Admin boshqaruv paneli"},
            {"command":"admin_pending","description":"Yangi obuna arizalari"},
            {"command":"admin_users","description":"Obunachilar"},
            {"command":"admin_subs","description":"Obunalarni boshqarish"},
            {"command":"admin_signals","description":"Signal nazorati"},
            {"command":"admin_stats","description":"Statistika"},
            {"command":"admin_analysis","description":"Tahlil"},
            {"command":"admin_risk","description":"Risk nazorati"},
            {"command":"admin_settings","description":"Sozlamalar"},
            {"command":"admin_monitor","description":"Bot monitoring"},
            {"command":"admin_reports","description":"Hisobotlar"},
            {"command":"admin_pause","description":"Yangi signallarni to‘xtatish"},
            {"command":"admin_resume","description":"Signallarni davom ettirish"}
        ]
        scope = json.dumps({"type":"chat","chat_id":int(config.ADMIN_ID)})
        api("setMyCommands", commands=json.dumps(admin_commands, ensure_ascii=False), scope=scope)
        api("setChatMenuButton", chat_id=config.ADMIN_ID,
            menu_button=json.dumps({"type":"commands"}, ensure_ascii=False))
    api("setChatMenuButton", menu_button=json.dumps({"type":"commands"}, ensure_ascii=False))

def _strategy_keyboard(db, chat_id):
    rows = []
    for i, name in enumerate(config.STRATEGIES):
        pref = db.execute("SELECT enabled FROM user_strategies WHERE chat_id=? AND strategy=?",
                          (str(chat_id), name)).fetchone()
        enabled = bool(pref["enabled"]) if pref else bool(config.STRATEGIES[name])
        rows.append([{"text":("🟢 " if enabled else "⚪ ") + name,
                      "callback_data":f"s:{i}"}])
    return _keyboard(rows)

def _admin_keyboard():
    return _keyboard([
        [{"text":"📊 Statistika","callback_data":"a:stats"},{"text":"🧠 Analysis","callback_data":"a:analysis"}],
        [{"text":"🎛 Strategiyalar","callback_data":"a:strategies"},{"text":"📡 Signal nazorati","callback_data":"a:signals"}],
        [{"text":"👥 Obunachilar","callback_data":"a:users"},{"text":"🕓 Yangi arizalar","callback_data":"a:pending"}],
        [{"text":"💳 Obuna boshqaruvi","callback_data":"a:subs"}],
        [{"text":"🛡 Risk nazorati","callback_data":"a:risk"},{"text":"⚙️ Sozlamalar","callback_data":"a:settings"}],
        [{"text":"🖥 Bot monitoring","callback_data":"a:monitor"},{"text":"📑 Hisobotlar","callback_data":"a:reports"}],
        [{"text":"⛔ Yangi signallarni to‘xtatish","callback_data":"a:pause"}],
        [{"text":"▶️ Signallarni davom ettirish","callback_data":"a:resume"}]
    ])

def _admin_strategy_keyboard():
    rows = []
    for i, (name, enabled) in enumerate(config.STRATEGIES.items()):
        rows.append([{"text":("🟢 " if enabled else "⚪ ") + name,
                      "callback_data":f"a:s:{i}"}])
    return _keyboard(rows)

def _reply_keyboard(rows):
    # Klaviatura pastda kichraytirib/yashirib qo‘yilishi mumkin; tugmalar saqlanadi.
    return json.dumps({"keyboard": rows, "resize_keyboard": True,
                       "is_persistent": False, "one_time_keyboard": False}, ensure_ascii=False)

def _subscriber_keyboard():
    # Inline tugmalar yozish klaviaturasini almashtirmaydi.
    return _keyboard([
        [{"text":"🎛 Strategiyalar", "callback_data":"u:strategies"},
         {"text":"📡 Signal holati", "callback_data":"u:signal"}],
        [{"text":"📊 Statistika", "callback_data":"u:stats"},
         {"text":"🧠 Analysis", "callback_data":"u:analysis"}],
        [{"text":"💳 Obunam", "callback_data":"u:subscription"},
         {"text":"❓ Yordam", "callback_data":"u:help"}]
    ])

def _admin_reply_keyboard():
    return _reply_keyboard([
        [{"text":"📊 Statistika"}, {"text":"🧠 Analysis"}],
        [{"text":"🎛 Strategiyalar"}, {"text":"📡 Signal nazorati"}],
        [{"text":"👥 Obunachilar"}, {"text":"🕓 Yangi arizalar"}],
        [{"text":"💳 Obuna boshqaruvi"}, {"text":"🛡 Risk nazorati"}],
        [{"text":"⚙️ Sozlamalar"}, {"text":"🖥 Bot monitoring"}],
        [{"text":"📑 Hisobotlar"}, {"text":"⛔ Pauza"}],
        [{"text":"▶️ Davom ettirish"}]
    ])

def _approval_keyboard(chat_id):
    return _keyboard([[
        {"text":"✅ Qabul qilish — 30 kun","callback_data":f"p:approve:{chat_id}"},
        {"text":"❌ Rad etish","callback_data":f"p:reject:{chat_id}"}
    ]])

def _pending_users(db):
    rows = db.execute("SELECT chat_id,username,first_name,joined FROM users WHERE status='pending' ORDER BY joined ASC LIMIT 30").fetchall()
    if not rows:
        return "📭 Hozircha kutilayotgan obuna arizasi yo‘q.", None
    out = ["🕓 KUTILAYOTGAN OBUNA ARIZALARI"]
    buttons = []
    for r in rows:
        label = (r["first_name"] or r["username"] or r["chat_id"])[:24]
        uname = "@" + r["username"] if r["username"] else "username yo‘q"
        out.append(f"👤 {label} | {uname} | ID: {r['chat_id']}")
        buttons.append([
            {"text":f"✅ Qabul: {label}"[:50],"callback_data":f"p:approve:{r['chat_id']}"},
            {"text":f"❌ Rad: {label}"[:50],"callback_data":f"p:reject:{r['chat_id']}"}
        ])
    return "\n".join(out), _keyboard(buttons)

def _admin_users(db):
    rows = db.execute("SELECT chat_id,username,first_name,active_until,status FROM users ORDER BY joined DESC LIMIT 20").fetchall()
    out = ["👥 OBUNACHILAR — OXIRGI 20 TA"]
    buttons = []
    for r in rows:
        active = int(r["active_until"] or 0) > int(time.time())
        label = (r["first_name"] or r["username"] or r["chat_id"])[:24]
        expiry = time.strftime("%d.%m.%Y", time.localtime(r["active_until"])) if active else r["status"].upper()
        out.append(f"{'🟢' if active else '🟡'} {label} | {r['chat_id']} | {expiry}")
        if active:
            buttons.append([{"text":f"➕ 30 kun: {label}"[:60],"callback_data":f"g:{r['chat_id']}:30"},
                            {"text":"🚫 Bekor qilish","callback_data":f"r:{r['chat_id']}"}])
        elif r["status"] == "pending":
            buttons.append([{"text":f"✅ Qabul: {label}"[:50],"callback_data":f"p:approve:{r['chat_id']}"},
                            {"text":f"❌ Rad: {label}"[:50],"callback_data":f"p:reject:{r['chat_id']}"}])
    return "\n".join(out), _keyboard(buttons) if buttons else None

def _handle_callback(db, q):
    data = q.get("data", "")
    chat = str(q.get("message", {}).get("chat", {}).get("id", ""))
    mid = q.get("message", {}).get("message_id")
    # GitHub Actions polling intervali sabab callback eskirib qolishi mumkin.
    # Javob berish xatosi tasdiqlash jarayonini to‘xtatmasin.
    try:
        api("answerCallbackQuery", callback_query_id=q["id"])
    except Exception as ex:
        log.warning("Callback javobi kechikdi: %s", type(ex).__name__)
    if data in ("m:open", "m:close"):
        return api("editMessageReplyMarkup", chat_id=chat, message_id=mid,
                   reply_markup=_menu_keyboard(_admin(chat), data == "m:open"))
    if data.startswith("s:"):
        if not _active(db, chat):
            return _send_text(chat, "Obunangiz faol emas. /obuna orqali holatni tekshiring.")
        idx = int(data.split(":")[1])
        names = list(config.STRATEGIES)
        if 0 <= idx < len(names):
            name = names[idx]
            old = db.execute("SELECT enabled FROM user_strategies WHERE chat_id=? AND strategy=?",
                             (chat, name)).fetchone()
            enabled = not (bool(old["enabled"]) if old else bool(config.STRATEGIES[name]))
            db.execute("INSERT OR REPLACE INTO user_strategies(chat_id,strategy,enabled) VALUES(?,?,?)",
                       (chat, name, int(enabled)))
            db.commit()
            api("editMessageText", chat_id=chat, message_id=mid,
                text="🎛 Sizning shaxsiy strategiya tanlovingiz. Bu o‘zgarish boshqa obunachilarga ta’sir qilmaydi.",
                reply_markup=_strategy_keyboard(db, chat))
    elif data.startswith("u:"):
        action = data[2:]
        # Obuna holati va yordam barcha foydalanuvchilar uchun ochiq.
        if action not in ("subscription", "help") and not _active(db, chat):
            return _send_text(chat, "Obunangiz faol emas. /obuna orqali holatni tekshiring.")
        if action == "strategies":
            return _send_text(chat, "🎛 Strategiyalar — faqat sizning profilingiz uchun:", _strategy_keyboard(db, chat))
        if action == "subscription":
            return _subscription(db, chat)
        if action == "signal":
            return _signal_status(db, chat)
        if action == "stats":
            return _send_text(chat, report(db)[:3900])
        if action == "analysis":
            return _send_text(chat, advice(db))
        if action == "help":
            return _send_text(chat, "Buyruqlar: /strategiyalar, /signal, /stats, /analysis, /obuna. Strategiya tanlovingiz faqat shaxsiy signallaringizga ta’sir qiladi.")
    elif data.startswith("a:s:") and _admin(chat):
        idx = int(data.split(":")[2])
        names = list(config.STRATEGIES)
        if 0 <= idx < len(names):
            name = names[idx]
            enabled = not config.STRATEGIES[name]
            config.STRATEGIES[name] = enabled
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
                       (name, "on" if enabled else "off"))
            db.commit()
            return _send_text(chat, f"{name}: {'ON' if enabled else 'OFF'}", _admin_strategy_keyboard())
    elif data.startswith("p:") and _admin(chat):
        _, decision, cid = data.split(":", 2)
        user_row = db.execute("SELECT status,active_until FROM users WHERE chat_id=?", (cid,)).fetchone()
        if not user_row or user_row["status"] != "pending":
            return _send_text(chat, "Bu ariza avval ko‘rib chiqilgan yoki topilmadi.")
        if decision == "approve":
            until = max(int(user_row["active_until"] or 0), int(time.time())) + 30 * 86400
            db.execute("UPDATE users SET active_until=?,status='active' WHERE chat_id=?", (until, cid))
            db.commit()
            try:
                _send_text(cid, "🎉 RUSVINE CAPITAL SIGNALS\nTo‘lovingiz tasdiqlandi. Obunangiz 30 kunga faollashtirildi.\n/start — menyuni ochish.")
            except Exception as ex:
                log.warning("Obuna faollashdi, foydalanuvchiga xabar yuborilmadi: %s", type(ex).__name__)
            log.info("Obuna tasdiqlandi; admin_action=approve; status=active")
            return _send_text(chat, f"✅ {cid} qabul qilindi. Obuna 30 kunga faollashtirildi.")
        if decision == "reject":
            db.execute("UPDATE users SET active_until=0,status='rejected' WHERE chat_id=?", (cid,))
            db.commit()
            try:
                _send_text(cid, "❌ Obuna arizangiz tasdiqlanmadi. Agar to‘lov qilgan bo‘lsangiz, @rusv1ne bilan bog‘laning.")
            except Exception:
                pass
            return _send_text(chat, f"❌ {cid} arizasi rad etildi. Obuna berilmadi.")
    elif data.startswith("a:") and _admin(chat):
        action = data[2:]
        if action == "stats" or action == "reports":
            return _send_text(chat, report(db)[:3900])
        if action == "analysis":
            return _send_text(chat, advice(db))
        if action == "strategies":
            return _send_text(chat, "🌐 GLOBAL STRATEGIYALAR — barcha oqim uchun", _admin_strategy_keyboard())
        if action == "signals":
            return _send_text(chat, _signal_status(db))
        if action == "pending":
            msg, kb = _pending_users(db)
            return _send_text(chat, msg, kb)
        if action == "users" or action == "subs":
            msg, kb = _admin_users(db)
            return _send_text(chat, msg, kb)
        if action == "risk":
            return _send_text(chat, f"RISK: {config.RISK_PCT}% | MAX_OPEN: {config.MAX_OPEN} | MIN_SCORE: {config.MIN_SCORE} | MAX/DAY: {config.MAX_PER_DAY}")
        if action == "settings":
            return _send_text(chat, f"Timeframes: {', '.join(config.SCAN_TIMEFRAMES)}\nStrategiyalar: {len(config.STRATEGIES)}\nGlobal pauza: {is_paused(db)}")
        if action == "monitor":
            total = db.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
            active = db.execute("SELECT COUNT(*) FROM signals WHERE status IN ('ACTIVE','TP1 HIT','TP2 RUN')").fetchone()[0]
            users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            return _send_text(chat, f"🖥 BOT MONITORING\nBazadagi signallar: {total}\nOchiq signallar: {active}\nRo‘yxatdan o‘tganlar: {users}\nDB: ishlayapti. GitHub Actions holati bu yerda jonli tekshirilmaydi.")
        if action == "pause" or action == "resume":
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('global_pause',?)", ("1" if action=="pause" else "0",))
            db.commit()
            return _send_text(chat, "⛔ Yangi signallar to‘xtatildi." if action=="pause" else "▶️ Yangi signallar davom ettirildi.")
    elif data.startswith("r:") and _admin(chat):
        cid = data.split(":", 1)[1]
        db.execute("UPDATE users SET active_until=0,status='revoked' WHERE chat_id=?", (cid,))
        db.commit()
        return _send_text(chat, f"🚫 {cid} obunasi bekor qilindi.")
    elif data.startswith("g:") and _admin(chat):
        _, cid, days = data.split(":")
        user = db.execute("SELECT active_until FROM users WHERE chat_id=?", (cid,)).fetchone()
        if user:
            base = max(int(user["active_until"] or 0), int(time.time()))
            until = base + int(days) * 86400
            db.execute("UPDATE users SET active_until=?,status='active' WHERE chat_id=?", (until,cid))
            db.commit()
            return _send_text(chat, f"✅ {cid} obunasi {days} kunga uzaytirildi.")
    return None

def is_paused(db):
    row = db.execute("SELECT value FROM settings WHERE key='global_pause'").fetchone()
    return bool(row and row["value"] == "1")

def _subscription(db, chat):
    row = db.execute("SELECT active_until FROM users WHERE chat_id=?", (str(chat),)).fetchone()
    until = int(row["active_until"] or 0) if row else 0
    if until > int(time.time()):
        return _send_text(chat, "🟢 Obunangiz faol. Tugash vaqti: " + time.strftime("%d.%m.%Y %H:%M", time.localtime(until)))
    return _send_text(chat, "🟡 Obunangiz faol emas yoki muddati tugagan. Admin bilan bog‘laning.")

def _signal_status(db, chat=None):
    if chat:
        row = db.execute("SELECT s.symbol,s.tf,s.strategy,s.side,s.status,s.created FROM signals s "
                         "JOIN signal_recipients r ON r.signal_id=s.id WHERE r.chat_id=? "
                         "ORDER BY s.id DESC LIMIT 1", (str(chat),)).fetchone()
    else:
        row = db.execute("SELECT symbol,tf,strategy,side,status,created FROM signals ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return _send_text(chat, "Hozircha signal yo‘q.") if chat else "Hozircha signal yo‘q."
    text = f"📡 Oxirgi signal: {row['symbol']} {row['tf']} {row['side']} | {row['strategy']} | {row['status']}"
    return _send_text(chat, text) if chat else text

def commands(db):
    """Telegram Menu buyruqlari, shaxsiy strategiya tanlovi va admin panel."""
    try:
        _set_commands()
    except Exception:
        pass
    row = db.execute("SELECT value FROM settings WHERE key='offset'").fetchone()
    updates = api("getUpdates", offset=int(row[0]) if row else 0, timeout=1)["result"]
    for u in updates:
        db.execute("REPLACE INTO settings VALUES('offset',?)", (str(u["update_id"] + 1),))
        if "callback_query" in u:
            try:
                _handle_callback(db, u["callback_query"])
            except Exception:
                log.exception("Callback ishlamadi")
                try:
                    _send_text(config.ADMIN_ID, "⚠️ Tugmani qayta ishlashda xato yuz berdi. Log tekshirilyapti.")
                except Exception:
                    log.exception("Admin xato xabarini yuborib bo‘lmadi")
            continue
        m = u.get("message", {})
        chat = str(m.get("chat", {}).get("id", ""))
        if not chat:
            continue
        user = m.get("from", {})
        inserted = db.execute("INSERT OR IGNORE INTO users(chat_id,username,first_name,joined) VALUES(?,?,?,?)",
                              (chat, user.get("username"), user.get("first_name"), int(time.time()))).rowcount
        if inserted and not _admin(chat):
            uname = ("@" + user["username"]) if user.get("username") else "username yo‘q"
            try:
                _send_text(config.ADMIN_ID,
                    "🆕 YANGI OBUNA ARIZASI\n━━━━━━━━━━━━━━━━━━\n"
                    f"👤 Ism: {user.get('first_name') or 'Noma’lum'}\n"
                    f"🔗 Profil: {uname}\n🆔 ID: {chat}\n"
                    "💳 To‘lovni tekshiring va qaror qiling:",
                    _approval_keyboard(chat))
            except Exception:
                pass
        for name, enabled in config.STRATEGIES.items():
            db.execute("INSERT OR IGNORE INTO user_strategies(chat_id,strategy,enabled) VALUES(?,?,?)",
                       (chat, name, int(enabled)))
        db.commit()
        raw_text = (m.get("text") or "").strip()
        p = raw_text.split()
        cmd = p[0].split("@")[0].lower() if p else ""
        aliases = {
            "📊 Statistika": "/stats", "🧠 Analysis": "/analysis",
            "🎛 Strategiyalar": "/strategiyalar", "📡 Signal holati": "/signal",
            "💳 Obunam": "/obuna", "❓ Yordam": "/yordam",
            "📡 Signal nazorati": "/admin_signals", "👥 Obunachilar": "/admin_users",
            "🕓 Yangi arizalar": "/admin_pending", "💳 Obuna boshqaruvi": "/admin_subs",
            "🛡 Risk nazorati": "/admin_risk", "⚙️ Sozlamalar": "/admin_settings",
            "🖥 Bot monitoring": "/admin_monitor", "📑 Hisobotlar": "/admin_reports",
            "⛔ Pauza": "/admin_pause", "▶️ Davom ettirish": "/admin_resume"
        }
        cmd = aliases.get(raw_text, cmd)
        if cmd == "/start":
            if _admin(chat):
                _send_text(chat, "👑 RUSVINE CAPITAL — ADMIN\nMenyuni ochish uchun ▦ tugmasini bosing.",
                           _menu_keyboard(True, False))
            else:
                active = _active(db, chat)
                status = "FAOL" if active else "ARIZANGIZ QABUL QILINDI — TASDIQ KUTILMOQDA"
                waiting_note = "" if active else (
                    "\n\n⏳ Iltimos, kutib turing. Arizangiz tez orada admin tomonidan ko‘rib chiqiladi. "
                    "Tasdiqlash biroz vaqt olishi mumkin."
                )
                _send_text(chat,
                    "🏛 RUSVINE CAPITAL SIGNALS\n━━━━━━━━━━━━━━━━━━\n"
                    "📈 Professional trading signal platformasi\n"
                    "🔔 Shaxsiy signallar va strategiya sozlamalari\n"
                    "🛡 Har bir obuna admin tomonidan tekshiriladi\n"
                    "━━━━━━━━━━━━━━━━━━\n"
                    f"📌 Holat: {status}{waiting_note}\n\n"
                    "💳 Obunani faollashtirish uchun admin bilan bog‘laning:\n"
                    "👉 @rusv1ne\n\n"
                    "To‘liq menyu uchun ▦ tugmasini bosing.\n"
                    "To‘lov tasdiqlanmaguncha premium signallar ochilmaydi.",
                    _menu_keyboard(False, False))
        elif cmd in ("/strategiyalar", "/strategies"):
            if _admin(chat):
                _send_text(chat, "🌐 GLOBAL STRATEGIYALAR — barcha oqim uchun", _admin_strategy_keyboard())
            elif _active(db, chat):
                _send_text(chat, "🎛 Strategiyalar — faqat siz uchun:", _strategy_keyboard(db, chat))
            else:
                _subscription(db, chat)
        elif cmd in ("/obuna", "/subscription"):
            _subscription(db, chat)
        elif cmd in ("/yordam", "/help"):
            _send_text(chat, "Buyruqlar: /strategiyalar, /signal, /stats, /analysis, /obuna. Obuna uchun admin bilan bog‘laning.")
        elif cmd == "/signal":
            if _admin(chat) or _active(db, chat):
                _signal_status(db, chat)
            else:
                _subscription(db, chat)
        elif cmd in ("/stats", "/analysis"):
            if _admin(chat) or _active(db, chat):
                result = report(db) if cmd == "/stats" else advice(db)
                _send_text(chat, result[:3900])
            else:
                _subscription(db, chat)
        elif cmd == "/admin" and _admin(chat):
            _send_text(chat, "👑 RUSVINE CAPITAL — ADMIN\nMenyuni ochish uchun ▦ tugmasini bosing.",
                       _menu_keyboard(True, False))
        elif cmd.startswith("/admin_") and _admin(chat):
            action = cmd[7:]
            if action in ("stats", "reports"):
                _send_text(chat, report(db)[:3900])
            elif action == "analysis":
                _send_text(chat, advice(db))
            elif action == "signals":
                _send_text(chat, _signal_status(db))
            elif action == "pending":
                msg, kb = _pending_users(db)
                _send_text(chat, msg, kb)
            elif action in ("users", "subs"):
                msg, kb = _admin_users(db)
                _send_text(chat, msg, kb)
            elif action == "risk":
                _send_text(chat, f"RISK: {config.RISK_PCT}% | MAX_OPEN: {config.MAX_OPEN} | MIN_SCORE: {config.MIN_SCORE} | MAX/DAY: {config.MAX_PER_DAY}")
            elif action == "settings":
                _send_text(chat, f"Timeframes: {', '.join(config.SCAN_TIMEFRAMES)}\\nStrategiyalar: {len(config.STRATEGIES)}\\nGlobal pauza: {is_paused(db)}")
            elif action == "monitor":
                total = db.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
                active = db.execute("SELECT COUNT(*) FROM signals WHERE status IN ('ACTIVE','TP1 HIT','TP2 RUN')").fetchone()[0]
                users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                _send_text(chat, f"🖥 BOT MONITORING\\nBazadagi signallar: {total}\\nOchiq signallar: {active}\\nRo‘yxatdan o‘tganlar: {users}")
            elif action in ("pause", "resume"):
                db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('global_pause',?)", ("1" if action=="pause" else "0",))
                db.commit()
                _send_text(chat, "⛔ Yangi signallar to‘xtatildi." if action=="pause" else "▶️ Yangi signallar davom ettirildi.")
    db.commit()
    apply(db)

def apply(db):
    # Global strategiya sozlamalari faqat admin tomonidan config.py orqali boshqariladi.
    for key, value in db.execute("SELECT key,value FROM settings"):
        if key in config.STRATEGIES:
            config.STRATEGIES[key] = value == "on"
