import os
CRYPTO = ("BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK DOT LTC BCH XLM HBAR SUI TON NEAR UNI APT ICP ETC ATOM FIL ARB "
 "OP AAVE INJ SHIB PEPE POL RENDER FET TAO SEI TIA WIF ONDO JUP WLD LDO CRV ALGO VET ZEC").split()
STOCKS = ("AAPL MSFT NVDA GOOGL AMZN META TSLA AVGO BRK-B JPM LLY V MA UNH XOM COST WMT HD PG JNJ ORCL NFLX AMD CRM BAC").split()
TIMEFRAMES = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}
SCAN_TIMEFRAMES = ["15m", "30m", "1h", "4h", "1d"]  # 5m faqat 15m setup uchun entry tasdig‘i
ENTRY_CONFIRM_TF = "5m"  # 15m yo‘nalishidan keyin 5m entry tasdig‘i
ENTRY_CONFIRM_BARS = 3
LOOP_SECONDS = 60   # --loop (server) rejimida tekshirish oralig'i
MAX_PER_RUN = 15     # bir ishga tushishda ko'pi bilan
MAX_PER_DAY = 250     # 24 soatda ko'pi bilan
STRATEGIES = {  # 4 ta asosiy strategiya + ENGULFING (mustaqil va 5M tasdiq)
    "FALSE BREAKOUT": True,
    "BREAKOUT + RETEST": True,
    "TREND PULLBACK": True,
    "RSI2_REVERSION": True,
    "ENGULFING": True,
    "LIQUIDITY SWEEP": False,
    "SUPPORT / RESISTANCE": False,
    "SMC": False,
    "VOLUME PROFILE": False,
}
MIN_CONFIRMS = 2    # RSI, MACD, Volume ichidan kamida nechtasi
ATR_BUFFER = 0.25   # Stop: swing darajasi +/- shuncha ATR
MIN_RISK_ATR, MAX_RISK_ATR = 0.3, 4.0
TP1_R, TP2_R = 1, 2
TP3_R = 3
MIN_SCORE = 50     # 50 dan past yuborilmaydi; 50-74 ogohlantirish, 75+ kuchli
MAX_SPREAD_PCT = 0.15       # kripto uchun eng katta bid/ask farqi, %
MAX_DAILY_LOSS_R = 1000000        # 24 soatda shuncha R zarar bo'lsa yangi signal to'xtaydi
NEWS_EVENTS = []            # masalan: ["2027-01-08 18:30"] (UTC+5)
NEWS_MINUTES = 60           # yangilikdan oldin va keyin
STOP_LOSS_PCT = 2.0  # signal narxiga nisbatan qat'iy stop-loss\nRISK_PCT = 1.0      # bitta savdoda hisobning necha foizi xavfda
MAX_OPEN = 1000       # bir vaqtda ochiq signallar
EXPIRE_BARS = 48    # shuncha shamdan keyin EXPIRED
FEE_PCT, SLIPPAGE_PCT = 0.1, 0.05  # har bir tomon uchun, %
WORKERS = 5
DB_FILE = "rusvine.db"
TOKEN = os.getenv("TOKEN", "")
CHAT_ID = os.getenv("CHAT_ID", "")    # kanal: @kanal_nomi
ADMIN_ID = os.getenv("ADMIN_ID", "")  # buyruqlar faqat shu ID'dan
