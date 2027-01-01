"""python trend_bot.py          — bir marta (GitHub Actions)
python trend_bot.py --loop   — doimiy ishlash (server)"""
import asyncio, logging, sys, time
from functools import partial
import config, database, telegram_bot
from market_data import load
from strategies import check
from risk_manager import plan
from signal_manager import create, track, step
from scoring import score
from quality_filters import trend_alignment, volume_confirmation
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

    higher_tf = {"15m": "1h", "30m": "1h", "1h": "4h", "4h": "1d"}
    due_tfs = [tf for tf in config.SCAN_TIMEFRAMES if database.scan_due(db, tf, started)]
    scan_jobs = [(m, sym, tf) for m, syms in (("crypto", config.CRYPTO), ("stock", config.STOCKS))
                 for sym in syms for tf in due_tfs]
    job_set = set(scan_jobs)
    job_set.update((m, sym, higher_tf[tf]) for m, sym, tf in scan_jobs if tf in higher_tf)
    if "15m" in due_tfs:
        job_set.update((m, sym, config.ENTRY_CONFIRM_TF)
                       for m, syms in (("crypto", config.CRYPTO), ("stock", config.STOCKS))
                       for sym in syms)
    jobs = sorted(job_set)
    gate, failed, found = asyncio.Semaphore(config.WORKERS), [], []
    bad_jobs, processed_end = set(), {}
    results = await asyncio.gather(*(fetch(j, gate, cache) for j in jobs))
    result_map = {job: (bars, error) for job, bars, error in results}
    data = {job: bars for job, bars, error in results if not error}

    for market, sym, tf in scan_jobs:
        job = (market, sym, tf)
        bars, error = result_map[job]
        if error or len(bars) < 210:
            failed.append(f"{sym} {tf}: {error or 'malumot kam'}")
            bad_jobs.add(job)
            continue
        if time.time() - bars[-1].end > max(config.TIMEFRAMES[tf], 900):
            failed.append(f"{sym} {tf}: sham ma'lumoti eskirgan")
            if market == "crypto":
                bad_jobs.add(job)
            continue

        cursor = database.get_scan_cursor(db, market, sym, tf)
        indices = database.bars_to_scan(bars, cursor)
        if cursor is not None and cursor < bars[0].end:
            indices = [i for i in indices if i >= 209]
        if not indices:
            continue
        higher_all = data.get((market, sym, higher_tf.get(tf)), [])
        for idx in indices:
            window = bars[max(0, idx - 499):idx + 1]
            if len(window) < 210:
                continue
            signal_bar = window[-1]
            hits = check(window)
            higher = [b for b in higher_all if b.end <= signal_bar.end]
            for side in ("BUY", "SELL"):
                same = [h for h in hits if h[1] == side]
                if not same:
                    continue
                points = score(window, side, len(same), higher)
                if not points or points[0] < config.MIN_SCORE:
                    continue

                entry_window = window
                entry_marks = [m for h in same for m in h[3]]
                entry_bar = signal_bar
                if tf == "15m":
                    entry_bars = data.get((market, sym, config.ENTRY_CONFIRM_TF), [])
                    candidates = [(j, b) for j, b in enumerate(entry_bars)
                                  if b.start >= signal_bar.end
                                  and b.end <= signal_bar.end + config.ENTRY_CONFIRM_BARS * config.TIMEFRAMES[config.ENTRY_CONFIRM_TF]]
                    confirmed = None
                    for j, confirm_bar in candidates:
                        confirm_window = entry_bars[max(0, j - 499):j + 1]
                        if len(confirm_window) < 210:
                            continue
                        # Faqat yopilgan 5M ENGULFING sham kirish tasdig‘i bo‘ladi.
                        confirm_hits = [h for h in check(confirm_window) if h[0] == "ENGULFING" and h[1] == side]
                        confirm_levels = plan(confirm_window, side) if confirm_hits else None
                        if confirm_levels:
                            confirmed = (j, confirm_window, confirm_hits, confirm_levels, confirm_bar)
                            break
                    if not confirmed:
                        continue
                    j, entry_window, confirm_hits, levels, entry_bar = confirmed
                    # Sifat filtrlari faqat 15M setup + 5M entry uchun; boshqa timeframe oqimi o'zgarmaydi.
                    if not trend_alignment(higher, side):
                        continue
                    if not volume_confirmation(entry_window):
                        continue
                    entry_marks = [m for h in confirm_hits for m in h[3]]
                    state = {"side": side, "entry": levels[0], "sl": levels[1],
                             "tp1": levels[2], "tp2": levels[3],
                             "tp3": levels[4] if len(levels) > 4 else None, "tp1_hit": 0}
                    later_bars = entry_bars[j + 1:]
                    touched = any(step(state, later)[0] for later in later_bars)
                    risk = abs(levels[0] - levels[1])
                    movement = (entry_bars[-1].c - levels[0]) * (1 if side == "BUY" else -1)
                    if touched or risk <= 0 or movement < -0.10 * risk or movement > 0.25 * risk:
                        continue
                    info = dict(same[0][2], entry_confirmation="5M tasdig‘i")
                else:
                    levels = plan(window, side)
                    if not levels:
                        continue
                    if idx < len(bars) - 1:
                        state = {"side": side, "entry": levels[0], "sl": levels[1],
                                 "tp1": levels[2], "tp2": levels[3],
                                 "tp3": levels[4] if len(levels) > 4 else None, "tp1_hit": 0}
                        touched = any(step(state, later)[0] for later in bars[idx + 1:])
                        risk = abs(levels[0] - levels[1])
                        movement = (bars[-1].c - levels[0]) * (1 if side == "BUY" else -1)
                        if touched or risk <= 0 or movement < -0.10 * risk or movement > 0.25 * risk:
                            continue
                    # Other timeframes use their mapped higher-TF trend and own-TF volume.
                    trend_reference = higher if higher else (window if tf == "1d" else [])
                    if not trend_alignment(trend_reference, side):
                        continue
                    if not volume_confirmation(window):
                        continue
                    info = same[0][2]

                name = same[0][0]
                found.append(((points[0], config.TIMEFRAMES[tf]),
                              (market, sym, tf, name, side, levels, info, entry_bar.end),
                              draw_for(entry_window, entry_marks), len(same), points, job))
                # ENGULFING boshqa strategiya bilan bir shamda chiqsa ham mustaqil signalini yo‘qotmasin.
                if name != "ENGULFING":
                    engulf = next((h for h in same if h[0] == "ENGULFING"), None)
                    if engulf:
                        found.append(((points[0], config.TIMEFRAMES[tf]),
                                      (market, sym, tf, "ENGULFING", side, levels, info, entry_bar.end),
                                      draw_for(entry_window, engulf[3]), len(same), points, job))
        processed_end[job] = bars[indices[-1]].end

    one = lambda sql, *a: db.execute(sql, a).fetchone()[0]
    is_open = "status IN ('ACTIVE','TP1 HIT','TP2 RUN')"
    blocked_news = news_blocked()
    blocked_loss = daily_loss_hit(db)
    filter_blocked = blocked_news or blocked_loss
    if filter_blocked:
        log.info("Yangi signal to'xtatilgan: news=%s daily_loss=%s", blocked_news, blocked_loss)
        found = []

    if telegram_bot.is_paused(db):
        log.warning("Admin favqulodda pauzasi faol: yangi signallar yuborilmaydi")
        found = []

    spread_warned = spread_unknown = sent_count = send_failed = duplicate_count = open_blocked = cap_blocked = 0
    failed_jobs, blocked_jobs = set(bad_jobs), set()
    ordered = sorted(found, key=lambda x: x[0], reverse=True)
    for idx, (_, item, draw, confluence, points, job) in enumerate(ordered):
        if (one("SELECT COUNT(*) FROM signals WHERE created>=?", started) >= config.MAX_PER_RUN
                or one("SELECT COUNT(*) FROM signals WHERE created>=?", started - 86400) >= config.MAX_PER_DAY
                or one(f"SELECT COUNT(*) FROM signals WHERE {is_open}") >= config.MAX_OPEN):
            cap_blocked = len(ordered) - idx
            blocked_jobs.update(x[5] for x in ordered[idx:])
            break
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
            failed_jobs.add(job)
        else:
            duplicate_count += 1

    if not filter_blocked:
        for (market, sym, tf), bar_end in processed_end.items():
            job = (market, sym, tf)
            if job not in failed_jobs and job not in blocked_jobs:
                database.set_scan_cursor(db, market, sym, tf, bar_end)
        for tf in due_tfs:
            tf_jobs = [j for j in scan_jobs if j[2] == tf]
            if all(j not in failed_jobs and j not in blocked_jobs for j in tf_jobs):
                database.mark_scan(db, tf, started)
        db.commit()

    log.info("So'rovlar %d, olinmagan %d, nomzodlar %d | yuborildi %d, yuborish xatosi %d, "
             "spread ogohlantirish %d, spread aniqlanmadi %d, takror %d, ochiq pozitsiya %d, "
             "limitda qolgan %d | catch-up timeframe: %s",
             len(jobs), len(failed), len(found), sent_count, send_failed, spread_warned, spread_unknown,
             duplicate_count, open_blocked, cap_blocked, ",".join(due_tfs))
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
