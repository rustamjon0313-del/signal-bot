"""python trend_bot.py          — bir marta (GitHub Actions)
python trend_bot.py --loop   — doimiy ishlash (server)"""
import asyncio, logging, sys, time
from functools import partial
import config, database, telegram_bot
from market_data import load
from strategies import check
from risk_manager import plan
from signal_manager import create, track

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
    jobs = [(m, s, tf) for m, syms in (("crypto", config.CRYPTO), ("stock", config.STOCKS))
            for s in syms for tf in config.SCAN_TIMEFRAMES]
    gate, failed, found = asyncio.Semaphore(config.WORKERS), [], []
    for (market, sym, tf), bars, error in await asyncio.gather(*(fetch(j, gate, cache) for j in jobs)):
        if error or len(bars) < 210:
            failed.append(f"{sym} {tf}: {error or 'malumot kam'}")
            continue
        if time.time() - bars[-1].end > max(config.TIMEFRAMES[tf], 900):
            continue
        bars = bars[-500:]
        hits = check(bars)
        for name, side, info, marks in hits:
            levels = plan(bars, side)
            if not levels:
                continue
            same = [h for h in hits if h[1] == side]  # confluence: shu tomonni tasdiqlagan strategiyalar
            drawn = [m for h in same for m in h[3]]
            avg = sum(b.v for b in bars[-21:-1]) / 20
            score = (len(same), config.TIMEFRAMES[tf], bars[-1].v / avg if avg else 0)
            found.append((score, (market, sym, tf, name, side, levels, info, bars[-1].end),
                          draw_for(bars, drawn), len(same)))
    count = lambda since: db.execute("SELECT COUNT(*) FROM signals WHERE created>=?", (since,)).fetchone()[0]
    for _, item, draw, confluence in sorted(found, key=lambda x: x[0], reverse=True):
        if count(started) >= config.MAX_PER_RUN or count(started - 86400) >= config.MAX_PER_DAY:
            break
        create(db, *item, telegram_bot.send, draw=draw, confluence=confluence)
    log.info("So'rovlar %d, olinmagan %d, nomzodlar %d", len(jobs), len(failed), len(found))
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
