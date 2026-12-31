import json, time, uuid, urllib.parse, urllib.request
import config
from performance import report, advice

def api(method, **data):
    url = f"https://api.telegram.org/bot{config.TOKEN}/{method}"
    with urllib.request.urlopen(url, urllib.parse.urlencode(data).encode(), timeout=20) as r:
        return json.load(r)

def send(text, chat=None, reply=None, photo=None):
    data = {"chat_id": chat or config.CHAT_ID}
    if reply:
        data.update(reply_to_message_id=reply, allow_sending_without_reply="true")
    if not photo:
        sent = api("sendMessage", text=text, **data)
    else:  # bitta xabar: rasm + ostida matn (caption 1024 belgigacha)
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
        # Telegram caption limiti 1024 belgi; qolgan tahlilni rasmga javob qilib yuboramiz.
        if len(text) > 1024:
            try:
                api("sendMessage", text=text[1024:], chat_id=data["chat_id"],
                    reply_to_message_id=sent["result"]["message_id"],
                    allow_sending_without_reply="true")
            except Exception:
                # Rasm yetib bordi; qo'shimcha matn xatosi rasm yuborilganini bekor qilmasin.
                pass
    time.sleep(3)  # Telegram limiti
    return sent["result"]["message_id"]

def commands(db):
    """/list, /stats, /on N, /off N. Faqat ADMIN_ID; keyingi ishga tushishda bajariladi."""
    names = list(config.STRATEGIES)
    row = db.execute("SELECT value FROM settings WHERE key='offset'").fetchone()
    for u in api("getUpdates", offset=row[0] if row else 0)["result"]:
        db.execute("REPLACE INTO settings VALUES('offset',?)", (u["update_id"] + 1,))
        m = u.get("message", {})
        if str(m.get("from", {}).get("id")) != config.ADMIN_ID:
            continue
        p = m.get("text", "").split()
        if len(p) == 2 and p[0] in ("/on", "/off") and p[1].isdigit() and 1 <= int(p[1]) <= len(names):
            db.execute("REPLACE INTO settings VALUES(?,?)", (names[int(p[1]) - 1], p[0][1:]))
        if p and p[0] == "/analysis":
            send(advice(db), config.ADMIN_ID)
        if p and p[0] == "/stats":
            text = report(db)
            for i in range(0, len(text), 4000):
                send(text[i:i + 4000], config.ADMIN_ID)
        elif p and p[0] in ("/list", "/on", "/off"):
            apply(db)
            send("\n".join(f"{i}. {n}: {'ON' if config.STRATEGIES[n] else 'OFF'}"
                           for i, n in enumerate(names, 1)), config.ADMIN_ID)
    db.commit()

def apply(db):
    for key, value in db.execute("SELECT key, value FROM settings"):
        if key in config.STRATEGIES:
            config.STRATEGIES[key] = value == "on"
