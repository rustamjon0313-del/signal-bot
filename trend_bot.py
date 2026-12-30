import time
from concurrent.futures import ThreadPoolExecutor
import config, database, telegram_bot
from market_data import load
from strategies import check
from risk_manager import plan
from signal_manager import create, track

def fetch(job):
    try:
        return job, load(*job), None
    except Exception as ex:
        return job, [], type(ex).__name__

def main():
    if not config.TOKEN or not config.CHAT_ID:
        raise SystemExit("TOKEN va CHAT_ID kerak")
    db = database.connect()
    try:
        telegram_bot.commands(db)
    except Exception as ex:
        print("Buyruqlar:", type(ex).__name__)
    telegram_bot.apply(db)
    track(db, load, telegram_bot.send)
    jobs = [(m, s, tf) for m, syms in (("crypto", config.CRYPTO), ("stock", config.STOCKS))
            for s in syms for tf in config.TIMEFRAMES]
    failed = []
    with ThreadPoolExecutor(config.WORKERS) as pool:
        for (market, sym, tf), bars, error in pool.map(fetch, jobs):
            if error or len(bars) < 210:
                failed.append(f"{sym} {tf}: {error or 'ma`lumot kam'}")
                continue
            # faqat yangi yopilgan sham (dam olish kunlari signal yo'q)
            if time.time() - bars[-1].end > max(config.TIMEFRAMES[tf], 900):
                continue
            for name, side, note in check(bars[-500:]):
                levels = plan(bars[-500:], side)
                if levels:
                    create(db, market, sym, tf, name, side, levels, note, bars[-1].end, telegram_bot.send)
    print(f"So'rovlar: {len(jobs)}, olinmagan: {len(failed)}")
    print("\n".join(failed))
    db.close()

if __name__ == "__main__":
    main()
