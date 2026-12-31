# RUSVINE CAPITAL SIGNALS
Faqat signal va kuzatuv. Avtomatik savdo yo'q.

## O'rnatish (iPhone, Safari)
1. zip faylni Files ilovasida oching.
2. Repository'da Add file > Upload files: barcha .py va README.md ni yuklang.
3. .github/workflows/Rustambot.yml mazmunini yangi Rustambot.yml bilan almashtiring.
4. Settings > Secrets: TOKEN, CHAT_ID (shaxsiy ID yoki @kanal; bot kanalda admin bo'lsin), ADMIN_ID (o'z ID raqamingiz).
5. Actions > signal > Run workflow.

## Buyruqlar (botga shaxsiy chatda; keyingi ishga tushishda bajariladi)
/list, /off 3, /on 3, /stats

## Sozlamalar (config.py)
CRYPTO, STOCKS: aktivlar. TIMEFRAMES: grafiklar. STRATEGIES: ON/OFF. MIN_CONFIRMS: RSI/MACD/Volume tasdiqlari soni.
ATR_BUFFER: stop zaxirasi. MIN/MAX_RISK_ATR: stop chegaralari. TP1_R, TP2_R: maqsadlar. EXPIRE_BARS: signal muddati.
FEE_PCT, SLIPPAGE_PCT: bir tomon xarajati. WORKERS: parallel so'rovlar. DB_FILE: baza fayli.

## Sinov
python test_bot.py (avtomatik testlar), python backtest.py crypto BTC ETH, python backtest.py stock AAPL

## Cheklovlar
- Binance/Yahoo/Telegram bilan jonli sinov va real tarixiy backtest hali qilinmagan.
- GitHub jadvali kechikishi mumkin, 15m signallari ba'zan o'tkazib yuboriladi.
- Baza GitHub cache'da: o'chib ketishi mumkin, kafolatli saqlash emas.
- Support/Resistance strategiyasi zonadan qaytishni topadi; yorilish + retest alohida strategiyada.
- Signal yuborilgan 5m shami kuzatuvda hisobga olinmaydi. Bir shamda stop va target bo'lsa, stop hisoblanadi.
- Aksiyalarda dividend/split va qisqartirilgan sessiya alohida hisobga olinmagan. SELL short imkoni bor-yo'qligini brokerdan tekshiring.

## Grafik va server
Har signal PNG grafik bilan keladi (matplotlib). Buyruqlar: /analysis (statistik maslahat).
Server (VPS): pip install matplotlib==3.9.2; export TOKEN=... CHAT_ID=... ADMIN_ID=...; python trend_bot.py --loop
Server o'chib yonsa davom etishi uchun systemd (Restart=always) kerak. Forex/Gold va PostgreSQL hali qo'shilmagan.
