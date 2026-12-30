import config

def stats(rows):
    """rows: yopilgan signallar (dict/Row), yopilish tartibida."""
    net = [r["net"] for r in rows]
    win, loss = sum(x for x in net if x > 0), -sum(x for x in net if x < 0)
    total = peak = dd = 0
    for x in net:
        total += x
        peak = max(peak, total)
        dd = max(dd, peak - total)
    n = len(rows)
    pct = lambda k: 100 * k / n if n else 0
    return dict(n=n, wins=sum(x > 0 for x in net), losses=sum(x < 0 for x in net),
                winrate=pct(sum(x > 0 for x in net)), gross=sum(r["gross"] for r in rows), net=total,
                pf=win / loss if loss else None, tp1=pct(sum(r["tp1_hit"] for r in rows)),
                tp2=pct(sum(r["status"] == "TP2 HIT" for r in rows)), dd=dd,
                rr=sum(abs(r["tp2"] - r["entry"]) / abs(r["entry"] - r["sl"]) for r in rows) / n if n else 0)

def line(name, rows, total):
    x = stats(rows)
    pf = "-" if x["pf"] is None else f"{x['pf']:.2f}"
    return (f"{name}\nJami {total}, yopilgan {x['n']}, yutuq {x['wins']}, zarar {x['losses']}, WR {x['winrate']:.0f}%\n"
            f"Yalpi {x['gross']:+.2f}% | Sof {x['net']:+.2f}% | PF {pf} | R/R 1:{x['rr']:.1f}\n"
            f"TP1 {x['tp1']:.0f}% | TP2 {x['tp2']:.0f}% | Max DD {x['dd']:.2f}%")

def report(db):
    rows = db.execute("SELECT * FROM signals ORDER BY closed").fetchall()
    out = []
    for name in list(config.STRATEGIES) + ["UMUMIY"]:
        sel = [r for r in rows if name in ("UMUMIY", r["strategy"])]
        out.append(line(name, [r for r in sel if r["net"] is not None], len(sel)))
    return "PnL: har signalga teng summa, % yig'indisi\n\n" + "\n\n".join(out)
