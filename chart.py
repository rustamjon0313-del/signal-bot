"""Signal grafigi (qora + oltin): narx, Volume, RSI, MACD. Faqat hisoblangan elementlar."""
import io
import os
from datetime import datetime
from zoneinfo import ZoneInfo
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from strategies import ema
from technical import vwap, bollinger, fibonacci, divergence
from chart_math import rsi_series

SHOW = 90
BG, FG, GOLD, UP, DOWN = "#0b0e11", "#d1d4dc", "#f0b90b", "#26a69a", "#ef5350"
# strategiyalardagi to'q ranglar qora fonda ko'rinadigan ranglarga almashtiriladi
BRIGHT = {"purple": "#c792ea", "brown": "#ffab40", "teal": "#4dd0e1", "navy": "#82b1ff",
          "red": DOWN, "green": UP}

def render(bars, marks, title, levels, analysis):
    view = bars[-SHOW:]
    n = len(view)
    close = [b.c for b in bars]
    fig, (ax, vol, rsi, macd) = plt.subplots(4, 1, figsize=(10, 12), dpi=110, sharex=True,
                                             gridspec_kw={"height_ratios": [5, 1, 1.2, 1.2], "hspace": 0.05})
    try:
        fig.patch.set_facecolor(BG)
        for a in (ax, vol, rsi, macd):
            a.set_facecolor(BG)
            a.grid(color="#1e2329", lw=0.7)
            a.tick_params(colors=FG, labelsize=8)
            for spine in a.spines.values():
                spine.set_color("#2b3139")
        colors = [UP if b.c >= b.o else DOWN for b in view]
        for i, b in enumerate(view):
            ax.vlines(i, b.l, b.h, color=colors[i], lw=0.8)
            ax.bar(i, max(abs(b.c - b.o), (b.h - b.l) * 0.02), bottom=min(b.o, b.c), color=colors[i], width=0.65)
        for period, color in ((20, "#42a5f5"), (50, GOLD), (200, "#9e9e9e")):
            ax.plot(range(n), ema(close, period)[-n:], color=color, lw=1, label=f"EMA{period}")
        side = "BUY" if levels[0] > levels[1] else "SELL"
        if divergence(bars, side, rsi_series(close)):
            ax.text(0.5, 0.97, "RSI divergence", transform=ax.transAxes, color=GOLD, ha="center", va="top")
        level_items = []
        seen = []
        for m in marks:
            if m in seen:
                continue
            seen.append(m)
            if m[0] == "level":
                _, y, label, color = m
                color = BRIGHT.get(color, color)
                ax.axhline(y, color=color, ls="--", lw=1.0, alpha=0.9)
                level_items.append((y, label.upper(), color))
            elif m[0] == "line":
                _, x1, y1, x2, y2, label, color = m
                color = BRIGHT.get(color, color)
                ax.plot([n + x1, n + x2], [y1, y2], color=color, lw=1.5)
                ax.text(n + x2, y2, label, color=color, fontsize=8, ha="right", va="bottom")
            elif m[0] == "point":
                _, x, y, label = m
                side = -28 if levels[0] > levels[1] else 28
                offset = (-95, side * 1.6) if label == "Retest" else (-55, side)
                ax.annotate(label, (n + x, y), xytext=offset, textcoords="offset points", color=GOLD,
                            fontsize=9, fontweight="bold", arrowprops=dict(arrowstyle="->", color=GOLD))
            elif m[0] == "zone":
                _, low, high, label = m
                ax.axhspan(low, high, color="#42a5f5" if label == "Order Block" else "#ab47bc", alpha=0.18)
                ax.text(n * 0.35, high, label, color=FG, fontsize=8, va="bottom")
            else:
                _, x1, x2, low, high, label = m
                ax.add_patch(plt.Rectangle((n + x1 - 0.5, low), x2 - x1 + 1, high - low, fill=False, ec=GOLD, lw=1.6))
                ax.text(n + x1, high, label, color=GOLD, fontsize=9, ha="right", va="bottom")
        entry, sl, tp1, tp2 = levels[:4]
        top = levels[-1]
        for low, high, color in ((min(entry, sl), max(entry, sl), DOWN), (min(entry, top), max(entry, top), UP)):
            ax.add_patch(plt.Rectangle((n - 1, low), 4, high - low, color=color, alpha=0.10, lw=0))
        trade_colors = (GOLD, DOWN, "#9ccc65", UP, "#00e676")
        trade_labels = ("ENTRY", "STOP LOSS", "TAKE PROFIT 1", "TAKE PROFIT 2", "TAKE PROFIT 3")
        for y, label, color in zip(levels, trade_labels, trade_colors):
            ax.hlines(y, n - 1, n + 1, color=color, lw=1.8, ls="-" if label == "ENTRY" else "--")
            level_items.append((y, label, color))

        # Narx darajalari yaqin bo'lsa ham yorliqlar ustma-ust tushmaydi.
        y_low, y_high = ax.get_ylim()
        y_span = max(y_high - y_low, abs(y_high) * 0.001, 1e-9)
        gap = y_span * 0.045
        placed = []
        for y, label, color in sorted(level_items, key=lambda item: item[0]):
            label_y = min(max(y, y_low + gap * 0.5), y_high - gap * 0.5)
            if placed and label_y - placed[-1][0] < gap:
                label_y = placed[-1][0] + gap
            placed.append([label_y, y, label, color])
        if placed and placed[-1][0] > y_high - gap * 0.5:
            shift = placed[-1][0] - (y_high - gap * 0.5)
            for item in placed:
                item[0] -= shift
        for label_y, y, label, color in placed:
            ax.annotate(f"{label}  {y:.6g}", xy=(n - 1, y), xytext=(n + 2, label_y),
                        textcoords="data", color=color, fontsize=7.5, fontweight="bold",
                        va="center", ha="left",
                        arrowprops=dict(arrowstyle="-", color=color, lw=0.7, alpha=0.7),
                        bbox=dict(boxstyle="round,pad=0.2", fc=BG, ec=color, lw=0.5, alpha=0.95))
        ax.set_xlim(-1, n + 30)
        ax.legend(loc="upper left", fontsize=8, facecolor=BG, edgecolor="#2b3139", labelcolor=FG)

        vol.bar(range(n), [b.v for b in view], color=colors, width=0.65)
        vol.set_yticks([])
        vol.text(0.005, 0.82, "Volume", transform=vol.transAxes, color=FG, fontsize=8)

        rsi.plot(range(n), rsi_series(close)[-n:], color="#c792ea", lw=1)
        for y in (30, 70):
            rsi.axhline(y, color="#5e6673", ls=":", lw=0.8)
        rsi.set_ylim(0, 100)
        rsi.set_yticks([30, 70])
        rsi.text(0.005, 0.82, "RSI 14", transform=rsi.transAxes, color=FG, fontsize=8)

        line = [a - b for a, b in zip(ema(close, 12), ema(close, 26))]
        signal = ema(line, 9)
        hist = [a - b for a, b in zip(line, signal)][-n:]
        macd.bar(range(n), hist, color=[UP if h >= 0 else DOWN for h in hist], width=0.65)
        macd.plot(range(n), line[-n:], color="#42a5f5", lw=1)
        macd.plot(range(n), signal[-n:], color=GOLD, lw=1)
        macd.text(0.005, 0.82, "MACD", transform=macd.transAxes, color=FG, fontsize=8)

        zone = ZoneInfo("Asia/Almaty")
        ticks = list(range(0, n, 15))
        macd.set_xticks(ticks, [datetime.fromtimestamp(view[i].start, zone).strftime("%d.%m %H:%M") for i in ticks])
        macd.set_xlim(-1, n + 30)
        if os.path.exists("logo.png"):
            logo = fig.add_axes([0.02, 0.925, 0.09, 0.07])
            logo.imshow(plt.imread("logo.png"))
            logo.axis("off")
        closed = datetime.fromtimestamp(view[-1].end, zone).strftime("%d.%m.%Y %H:%M")
        fig.text(0.5, 0.972, "◆ RUSVINE CAPITAL SIGNALS ◆", color=GOLD, fontsize=15, fontweight="bold", ha="center")
        fig.text(0.5, 0.948, title, color=FG, fontsize=11, ha="center")
        fig.text(0.5, 0.928, f"Sham yopilgan: {closed} (UTC+5)", color="#848e9c", fontsize=8, ha="center")
        fig.text(0.03, 0.012, "ANALYSIS (qoidaga asoslangan)\n" + analysis, color=FG, fontsize=9, va="bottom")
        fig.subplots_adjust(bottom=0.11, top=0.915, left=0.07, right=0.97)
        out = io.BytesIO()
        fig.savefig(out, format="png", facecolor=BG)
        return out.getvalue()
    finally:
        plt.close(fig)
