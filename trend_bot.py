"""python trend_bot.py          — bir marta (GitHub Actions)
python trend_bot.py --loop   — doimiy ishlash (server)"""
import asyncio, logging, sys, time
from functools import partial
import config, database, telegram_bot
from market_data import load
from strategies import check
from risk_manager import plan
from signal_manager import create, track
from scoring import score
from filters import spread_pct, news_blocked, daily_loss_hit

log = logging.getLogger("rusvine")

async def fetch(job, gate, cache):
    market, sym, tf = job
    # keyingi sham yopilmaguncha qayta so'ramaydi (server rejimida limitni tejaydi)
    old = cache.get(job)
    if old and time.time() < old[-1].end + config.TIMEFRAMES[tf]:
        return job, old, None
    async with gate:
        try:
            cache[job] = await asyncio.to_thread(load, *job)
            return job, cache[job], None
        except Exception as ex:
            return job, [], type(ex).__name__

def draw_for(bars, marks):
    def draw(title, levels, analysis):
        from chart import render
        return render(bars, marks, title, levels, analysis)
    return draw

async def scan(db, cache):
    started = int(time.time())
    try:
        telegram_bot.commands(db)
    except Exception as ex:
        log.warning("Buyruqlar: %s", type(ex).__name__)
    telegram_bot.apply(db)
    track(db, load, telegram_bot.send)
    # Har timeframe faqat yangi sham yopilgandan keyingi birinchi 5 daqiqalik oynada skan qilinadi.
    higher_tf = {"15m": "1h", "30m": "1h", "1h": "4h", "4h": "1d"}
    scan_jobs = [(m, sym, tf) for m, syms in (("crypto", config.CRYPTO), ("stock", config.STOCKS))
                 for sym in syms for tf in config.SCAN_TIMEFRAMES
                 if (started // config.TIMEFRAMES[tf]) % max(1, config.TIMEFRAMES[tf] // 300) == 0]
    job_set = set(scan_jobs)
    job_set.update((m, sym, higher_tf[tf]) for m, sym, tf in scan_jobs if tf in higher_tf)
    jobs = sorted(job_set)
    gate, failed, found = asyncio.Semaphore(config.WORKERS), [], []
    results = await asyncio.gather(*(fetch(j, gate, cache) for j in jobs))
    result_map = {job: (bars, error) for job, bars, error in results}
    data = {job: bars for job, bars, error in results if not error}
    for market, sym, tf in scan_jobs:
        bars, error = result_map[(market, sym, tf)]
        if error or len(bars) < 210:
            failed.append(f"{sym} {tf}: {error or 'malumot kam'}")
            continue
        if time.time() - bars[-1].end > max(config.TIMEFRAMES[tf], 900):
            continue
        bars = bars[-500:]
        hits = check(bars)
        higher = data.get((market, sym, higher_tf.get(tf)))
        for side in ("BUY", "SELL"):
            same = [h for h in hits if h[1] == side]
            levels = same and plan(bars, side)
            if not levels:
                continue
            points = score(bars, side, len(same), higher)
            if not points or points[0] < config.MIN_SCORE:
                continue
            name, _, info, _ = same[0]
            label = " + ".join(h[0] for h in same)
            marks = [m for h in same for m in h[3]]
            found.append(((points[0], config.TIMEFRAMES[tf]),
                          (market, sym, tf, name, side, levels, info, bars[-1].end),
                          draw_for(bars, marks), len(same), points))
    one = lambda sql, *a: db.execute(sql, a).fetchone()[0]
    is_open = "status IN ('ACTIVE','TP1 HIT','TP2 RUN')"
    blocked_news = news_blocked()
    blocked_loss = daily_loss_hit(db)
    if blocked_news or blocked_loss:
        log.info("Yangi signal to'xtatilgan: news=%s daily_loss=%s", blocked_news, blocked_loss)
        found = []
    spread_warned = spread_unknown = sent_count = send_failed = duplicate_count = open_blocked = cap_blocked = 0
    ordered = sorted(found, key=lambda x: x[0], reverse=True)
    for idx, (_, item, draw, confluence, points) in enumerate(ordered):
        if (one("SELECT COUNT(*) FROM signals WHERE created>=?", started) >= config.MAX_PER_RUN
                or one("SELECT COUNT(*) FROM signals WHERE created>=?", started - 86400) >= config.MAX_PER_DAY
                or one(f"SELECT COUNT(*) FROM signals WHERE {is_open}") >= config.MAX_OPEN):
            cap_blocked = len(ordered) - idx
            break
        # bitta aktiv + yo'nalish bo'yicha bitta ochiq signal
        if one(f"SELECT COUNT(*) FROM signals WHERE symbol=? AND market=? AND side=? AND {is_open}",
               item[1], item[0], item[4]):
            open_blocked += 1
            continue
        current_spread = spread_pct(item[0], item[1])
        if current_spread is None:
            spread_unknown += 1
        elif current_spread > config.MAX_SPREAD_PCT:
            spread_warned += 1
        outcome = create(db, *item, telegram_bot.send, draw=draw, confluence=confluence, points=points,
                         spread_value=current_spread)
        if outcome == "sent":
            sent_count += 1
        elif outcome == "failed":
            send_failed += 1
        else:
            duplicate_count += 1
    log.info("So'rovlar %d, olinmagan %d, nomzodlar %d | yuborildi %d, yuborish xatosi %d, "
             "spread ogohlantirish %d, spread aniqlanmadi %d, takror %d, ochiq pozitsiya %d, limitda qolgan %d",
             len(jobs), len(failed), len(found), sent_count, send_failed, spread_warned, spread_unknown,
             duplicate_count, open_blocked, cap_blocked)
    for line in failed:
        log.warning(line)

async def main(loop=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not config.TOKEN or not config.CHAT_ID:
        raise SystemExit("TOKEN va CHAT_ID kerak")
    cache = {}
    while True:
        try:
            db = database.connect()
            try:
                await scan(db, cache)
            finally:
                db.close()
        except Exception:
            if not loop:
                raise
            log.exception("Xato, qayta uriniladi")
        if not loop:
            return
        await asyncio.sleep(config.LOOP_SECONDS)

if __name__ == "__main__":
    asyncio.run(main("--loop" in sys.argv))
