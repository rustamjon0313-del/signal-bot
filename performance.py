import time
import config

def r_value(x):
    """Sof natija R birligida (R = Entry va boshlang'ich Stop orasi)."""
    return x["net"] / (abs(x["entry"] - x["sl"]) / x["entry"] * 100)

def stats(rows):
    """rows: yopilgan signallar, yopilish tartibida."""
    n = len(rows)
    net = [r["net"] for r in rows]
    R = [r_value(r) for r in rows]
    win, loss = sum(x for x in net if x > 0), -sum(x for x in net if x < 0)
    total = peak = dd = 0
    for x in R:
        total += x
        peak = max(peak, total)
        dd = max(dd, peak - total)
    pct = lambda k: 100 * k / n if n else 0
    return dict(n=n, wins=sum(x > 0 for x in net), losses=sum(x < 0 for x in net),
                winrate=pct(sum(x > 0 for x in net)), net=sum(net), pf=win / loss if loss else None,
                tp1=pct(sum(r["tp1_hit"] > 0 for r in rows)), tp2=pct(sum(r["tp1_hit"] >= 2 or r["status"] == "TP2 HIT" for r in rows)),
                tp3=pct(sum(r["status"] == "TP3 HIT" for r in rows)),
                sl=pct(sum(r["status"] in ("SL HIT", "STOP LOSS HIT") for r in rows)),
                unclear=sum(r["status"] == "AMBIGUOUS" for r in rows), total_r=total,
                avg_r=total / n if n else 0, dd=dd,
                rr=sum(abs(r["tp2"] - r["entry"]) / abs(r["entry"] - r["sl"]) for r in rows) / n if n else 0)

def line(name, rows, total):
    x = stats(rows)
    pf = "-" if x["pf"] is None else f"{x['pf']:.2f}"
    return (f"{name}\nJami {total}, yopilgan {x['n']}, yutuq {x['wins']}, zarar {x['losses']}, noaniq {x['unclear']}\n"
            f"WR {x['winrate']:.0f}% | TP1 {x['tp1']:.0f}% | TP2 {x['tp2']:.0f}% | TP3 {x['tp3']:.0f}% | SL {x['sl']:.0f}%\n"
            f"Sof {x['net']:+.2f}% | PF {pf} | Total R {x['total_r']:+.2f} | Avg R {x['avg_r']:+.2f} | "
            f"R/R 1:{x['rr']:.1f} | Max DD {x['dd']:.2f}R")

def group(rows, title, key):
    out = []
    for name in sorted({key(r) for r in rows}):
        sel = [r for r in rows if key(r) == name]
        x = stats(sel)
        out.append(f"{name}: {x['n']} ta, WR {x['winrate']:.0f}%, {x['total_r']:+.2f}R")
    return f"{title}\n" + "\n".join(out or ["ma'lumot yo'q"])

def report(db):
    start_row = db.execute("SELECT value FROM settings WHERE key='stats_start'").fetchone()
    start = int(start_row["value"]) if start_row else 0
    rows = db.execute("SELECT * FROM signals WHERE created>=? ORDER BY closed", (start,)).fetchall()
    closed = [r for r in rows if r["net"] is not None]
    started = time.strftime("%d.%m.%Y %H:%M UTC+5", time.gmtime(start + 5 * 3600))
    out = ["🏛 RUSVINE CAPITAL | YANGI STATISTIKA",
           "━━━━━━━━━━━━━━━━━━━━",
           f"🗓 Boshlanish: {started}",
           "📌 Hisob 0 dan. Eski signallar tarixi saqlangan."]
    out.extend(line(name, [r for r in closed if name in ("UMUMIY", r["strategy"])],
                    sum(name in ("UMUMIY", r["strategy"]) for r in rows))
               for name in list(config.STRATEGIES) + ["UMUMIY"])
    out.append(group(closed, "⏱ TIMEFRAME", lambda r: r["tf"]))
    out.append(group(closed, "📊 AKTIV", lambda r: r["symbol"]))
    scored = [r for r in closed if "score" in r.keys() and r["score"]]
    out.append(group(scored, "⭐ BALL", lambda r: "A+ (85+)" if r["score"] >= 85 else "A (75-84)" if r["score"] >= 75 else "B (50-74)"))
    for title, days in (("KUNLIK (24 soat)", 1), ("HAFTALIK", 7), ("OYLIK (30 kun)", 30)):
        sel = [r for r in closed if r["closed"] >= time.time() - days * 86400]
        out.append(line("📅 " + title, sel, len(sel)))
    return "\n\n".join(out)

def advice(db, minimum=30):
    """Faqat maslahat: hech narsani o'zi o'zgartirmaydi."""
    start_row = db.execute("SELECT value FROM settings WHERE key='stats_start'").fetchone()
    start = int(start_row["value"]) if start_row else 0
    rows = db.execute("SELECT * FROM signals WHERE net IS NOT NULL AND created>=? ORDER BY closed", (start,)).fetchall()
    out = []
    for name in config.STRATEGIES:
        x = stats([r for r in rows if r["strategy"] == name])
        if x["n"] < minimum:
            verdict = f"ma'lumot yetarli emas ({x['n']}/{minimum})"
        elif x["total_r"] < 0:
            verdict = f"zaif ({x['total_r']:+.1f}R): vaqtincha OFF qilishni o'ylab ko'ring"
        else:
            verdict = f"hozircha musbat ({x['total_r']:+.1f}R)"
        out.append(f"{name}: {verdict}")
    return "TAHLIL (qoidaga asoslangan, AI emas)\n" + "\n".join(out)
