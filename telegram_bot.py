import json, time, urllib.parse, urllib.request
import config
from performance import report

def api(method, **data):
    url = f"https://api.telegram.org/bot{config.TOKEN}/{method}"
    with urllib.request.urlopen(url, urllib.parse.urlencode(data).encode(), timeout=20) as r:
        return json.load(r)

def send(text, chat=None, reply=None):
    extra = {"reply_to_message_id": reply, "allow_sending_without_reply": "true"} if reply else {}
    sent = api("sendMessage", chat_id=chat or config.CHAT_ID, text=text, **extra)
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
        if len(p) == 2 and p[0] in ("/on", "/off") and p[1] in "123456" and len(p[1]) == 1:
            db.execute("REPLACE INTO settings VALUES(?,?)", (names[int(p[1]) - 1], p[0][1:]))
        if p and p[0] == "/stats":
            send(report(db), config.ADMIN_ID)
        elif p and p[0] in ("/list", "/on", "/off"):
            apply(db)
            send("\n".join(f"{i}. {n}: {'ON' if config.STRATEGIES[n] else 'OFF'}"
                           for i, n in enumerate(names, 1)), config.ADMIN_ID)
    db.commit()

def apply(db):
    for key, value in db.execute("SELECT key, value FROM settings"):
        if key in config.STRATEGIES:
            config.STRATEGIES[key] = value == "on"
