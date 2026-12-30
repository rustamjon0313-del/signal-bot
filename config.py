import os
CRYPTO = ("BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK DOT LTC BCH XLM HBAR SUI TON NEAR UNI APT ICP ETC ATOM FIL ARB "
 "OP AAVE INJ SHIB PEPE POL RENDER FET TAO SEI TIA WIF ONDO JUP WLD LDO CRV ALGO VET ZEC").split()
STOCKS = ("AAPL MSFT NVDA GOOGL AMZN META TSLA AVGO BRK-B JPM LLY V MA UNH XOM COST WMT HD PG JNJ ORCL NFLX AMD CRM BAC").split()
TIMEFRAMES = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
STRATEGIES = {  # True = ON
    "FALSE BREAKOUT": True, "BREAKOUT + RETEST": True, "ENGULFING": True,
    "LIQUIDITY SWEEP": True, "SUPPORT / RESISTANCE": True, "TREND PULLBACK": True}
MIN_CONFIRMS = 2    # RSI, MACD, Volume ichidan kamida nechtasi
ATR_BUFFER = 0.25   # Stop: swing darajasi +/- shuncha ATR
MIN_RISK_ATR, MAX_RISK_ATR = 0.3, 4.0
TP1_R, TP2_R = 1, 2
EXPIRE_BARS = 48    # shuncha shamdan keyin EXPIRED
FEE_PCT, SLIPPAGE_PCT = 0.1, 0.05  # har bir tomon uchun, %
WORKERS = 5
DB_FILE = "rusvine.db"
TOKEN = os.getenv("TOKEN", "")
CHAT_ID = os.getenv("CHAT_ID", "")    # kanal: @kanal_nomi
ADMIN_ID = os.getenv("ADMIN_ID", "")  # buyruqlar faqat shu ID'dan
