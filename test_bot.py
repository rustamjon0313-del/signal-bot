import random, unittest
import database, signal_manager as sm
from market_data import Bar
from risk_manager import plan
from backtest import run

def sig(side="BUY", hit=0):
    if side == "BUY":
        return dict(side=side, entry=100, sl=90, tp1=110, tp2=120, tp1_hit=hit)
    return dict(side=side, entry=100, sl=110, tp1=90, tp2=80, tp1_hit=hit)

def bar(o, h, l, c, i=0):
    return Bar(i * 300, i * 300 + 300, o, h, l, c, 1000)

def walk(n):
    random.seed(1)
    p, out = 100, []
    for i in range(n):
        c = p * (1 + random.gauss(0, .01))
        out.append(Bar(i * 900, i * 900 + 900, p, max(p, c) * 1.004, min(p, c) * .996, c, random.randint(500, 1500)))
        p = c
    return out

class T(unittest.TestCase):
    def test_result_colors(self):
        self.assertTrue(sm.outcome_label("TP3 HIT", 2.5).startswith("🟢"))
        self.assertTrue(sm.outcome_label("SL HIT", -1.2).startswith("🔴"))
        self.assertTrue(sm.outcome_label("BREAKEVEN", -0.3).startswith("🟡"))
        self.assertTrue(sm.outcome_label("EXPIRED", 0.01).startswith("🟡"))
    def test_states(self):
        self.assertEqual(sm.step(sig(), bar(100, 125, 85, 100))[0], "AMBIGUOUS")
        self.assertEqual(sm.step(sig(), bar(100, 101, 85, 88))[0], "SL HIT")
        self.assertEqual(sm.step(sig(), bar(100, 111, 99, 105))[0], "TP1 HIT")
        self.assertEqual(sm.step(sig(hit=1), bar(105, 106, 99, 101)), ("BREAKEVEN", 100))
        self.assertEqual(sm.step(sig(hit=1), bar(115, 121, 112, 119))[0], "TP2 HIT")
        self.assertEqual(sm.step(sig("SELL"), bar(100, 111, 95, 100))[0], "SL HIT")
    def test_duplicate_and_single_result(self):
        db, sent = database.connect(":memory:"), []
        for _ in range(2):
            sm.create(db, "crypto", "BTC", "15m", "ENGULFING", "BUY", (100, 90, 110, 120), "t", 1, sent.append)
        self.assertEqual(len(sent), 1)
        db.execute("UPDATE signals SET created=0, checked=0")
        load = lambda *a: [bar(100, 101, 85, 88, 1)]
        sm.track(db, load, sent.append)
        sm.track(db, load, sent.append)
        self.assertEqual(len(sent), 2)
    def test_chart_png(self):
        from chart import render
        bars = walk(300)
        png = render(bars, [], "BTC/USDT 15M LONG | TEST", (100, 90, 110, 120, 130), "Chart smoke test")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_random_data(self):
        bars = walk(1500)
        trades = run(bars, "15m")
        self.assertTrue(trades)
        print("\nSinov savdolari:", len(trades), sorted({t["strategy"] for t in trades}))
        lv = plan(bars[:500], "BUY")
        if lv:
            self.assertTrue(lv[1] < lv[0] < lv[2] < lv[3])

class T2(unittest.TestCase):
    def test_tp3_path(self):
        x = dict(sig(), tp3=130)
        self.assertEqual(sm.step(x, bar(100, 121, 99.5, 119, 0))[0], "TP2 RUN")
        self.assertEqual(sm.step(x, bar(115, 116, 109, 112, 1)), ("TRAIL STOP", 110))
        self.assertEqual(sm.step(dict(sig(hit=2), tp3=130), bar(120, 131, 118, 129))[0], "TP3 HIT")
    def test_score(self):
        from scoring import score
        bars = walk(600)
        total, parts = score(bars, "BUY", 2)
        self.assertEqual(total, sum(parts.values()))
        self.assertTrue(0 <= total <= 100)

class T3(unittest.TestCase):
    def test_daily_loss_stop_is_disabled(self):
        import config, filters
        self.assertIsNone(config.MAX_DAILY_LOSS_R)
        db = database.connect(":memory:")
        import time
        for i in range(10):
            db.execute("INSERT INTO signals(entry,sl,net,closed,bar_end) VALUES(100,90,-10,?,?)", (time.time(), i))
        self.assertFalse(filters.daily_loss_hit(db))

    def test_filters(self):
        import config, filters, time
        from walkforward import walk_forward
        db = database.connect(":memory:")
        self.assertFalse(filters.daily_loss_hit(db))
        for i in range(6):
            db.execute("INSERT INTO signals(entry,sl,net,closed,bar_end) VALUES(100,90,-10,?,?)", (time.time(), i))
        self.assertFalse(filters.daily_loss_hit(db))
        config.NEWS_EVENTS = ["2027-01-08 18:30"]
        from datetime import datetime
        from zoneinfo import ZoneInfo
        t = datetime(2027, 1, 8, 19, 0, tzinfo=ZoneInfo("Asia/Almaty")).timestamp()
        self.assertTrue(filters.news_blocked(t))
        self.assertFalse(filters.news_blocked(t + 7200))
        config.NEWS_EVENTS = []
        fake = [dict(closed=i, net=1, score=75 + i % 15) for i in range(100)]
        self.assertTrue(walk_forward(fake))


    def test_scan_cursor_catches_up(self):
        db = database.connect(":memory:")
        bars = [bar(100, 101, 99, 100, i) for i in range(5)]
        self.assertEqual(database.bars_to_scan(bars, None), [4])
        database.set_scan_cursor(db, "crypto", "BTC", "5m", bars[1].end)
        self.assertEqual(database.bars_to_scan(
            bars, database.get_scan_cursor(db, "crypto", "BTC", "5m")), [2, 3, 4])
        self.assertTrue(database.scan_due(db, "5m", 1000))
        database.mark_scan(db, "15m", 900)
        self.assertFalse(database.scan_due(db, "15m", 1000))
        self.assertTrue(database.scan_due(db, "15m", 1800))

    def test_fresh_stats_baseline_setting(self):
        import time
        db = database.connect(":memory:")
        row = db.execute("SELECT value FROM settings WHERE key='stats_start'").fetchone()
        self.assertIsNotNone(row)
        self.assertLessEqual(abs(int(row["value"]) - int(time.time())), 2)

    def test_delayed_signal_tracking_uses_bar_end(self):
        db, sent = database.connect(":memory:"), []
        sm.create(db, "crypto", "BTC", "15m", "ENGULFING", "BUY",
                  (100, 90, 110, 120), "test", 300, sent.append)
        load = lambda *a: [bar(100, 101, 85, 88, 1)]
        sm.track(db, load, sent.append)
        row = db.execute("SELECT status FROM signals").fetchone()
        self.assertEqual(row["status"], "SL HIT")

class ScoreGradeTests(unittest.TestCase):
    def test_score_groups_do_not_mislabel_low_scores(self):
        import performance
        db = database.connect(":memory:")
        db.execute("INSERT INTO signals(symbol,market,strategy,tf,side,entry,sl,tp1,tp2,created,closed,net,score) "
                   "VALUES('POL','crypto','SMC','30m','SELL',0.05464,0.05511,0.05417,0.05369,1,2,-1,69)")
        db.execute("UPDATE settings SET value='0' WHERE key='stats_start'")
        report = performance.report(db)
        self.assertIn("B (50-74): 1 ta", report)
        self.assertNotIn("A (75-84): 1 ta", report)


class QualityFilterTests(unittest.TestCase):
    def test_one_hour_trend_alignment(self):
        from quality_filters import trend_alignment
        rising = [Bar(i * 3600, (i + 1) * 3600, 100+i, 101+i, 99+i, 100+i, 1000)
                  for i in range(70)]
        falling = [Bar(i * 3600, (i + 1) * 3600, 200-i, 201-i, 199-i, 200-i, 1000)
                   for i in range(70)]
        self.assertTrue(trend_alignment(rising, "BUY"))
        self.assertFalse(trend_alignment(rising, "SELL"))
        self.assertTrue(trend_alignment(falling, "SELL"))
        self.assertFalse(trend_alignment(falling, "BUY"))
        self.assertFalse(trend_alignment(rising[:40], "BUY"))

    def test_volume_filter_is_timeframe_agnostic(self):
        from quality_filters import volume_confirmation
        for seconds in (300, 900, 1800, 3600, 14400, 86400):
            bars = [Bar(i*seconds, (i+1)*seconds, 100, 101, 99, 100, 1000)
                    for i in range(21)]
            bars[-1] = Bar(20*seconds, 21*seconds, 100, 102, 99, 101, 1200)
            self.assertTrue(volume_confirmation(bars), f"tf={seconds}")

    def test_five_minute_volume_confirmation(self):
        from quality_filters import volume_confirmation
        bars = [Bar(i * 300, (i + 1) * 300, 100, 101, 99, 100, 1000)
                for i in range(21)]
        self.assertFalse(volume_confirmation(bars))
        bars[-1] = Bar(6000, 6300, 100, 102, 99, 101, 1200)
        self.assertTrue(volume_confirmation(bars))
        bars[-1] = Bar(6000, 6300, 100, 102, 99, 101, 1199)
        self.assertFalse(volume_confirmation(bars))

if __name__ == "__main__":
    unittest.main()
