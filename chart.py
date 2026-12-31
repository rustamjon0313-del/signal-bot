"""Signal grafigi: faqat strategiya haqiqatan aniqlagan elementlar chiziladi."""
import io
from datetime import datetime
from zoneinfo import ZoneInfo
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from strategies import ema

SHOW = 90

def render(bars, marks, title, levels, analysis):
    view = bars[-SHOW:]
    n = len(view)
    fig, ax = plt.subplots(figsize=(10, 8), dpi=110)
    try:
        for i, b in enumerate(view):
            color = "#26a69a" if b.c >= b.o else "#ef5350"
            ax.vlines(i, b.l, b.h, color=color, lw=0.8)
            ax.bar(i, max(abs(b.c - b.o), (b.h - b.l) * 0.02), bottom=min(b.o, b.c), color=color, width=0.65)
        close = [b.c for b in bars]
        for period, color in ((50, "orange"), (200, "gray")):
            ax.plot(range(n), ema(close, period)[-n:], color=color, lw=1, label=f"EMA{period}")
        seen = []
        for m in marks:
            if m in seen:
                continue
            seen.append(m)
            if m[0] == "level":
                _, y, label, color = m
                ax.axhline(y, color=color, ls="--", lw=0.9)
                ax.text(0, y, f" {label}", color=color, fontsize=8, va="bottom")
            elif m[0] == "line":
                _, x1, y1, x2, y2, label, color = m
                ax.plot([n + x1, n + x2], [y1, y2], color=color, lw=1.6)
                ax.text(n + x2, y2, label, color=color, fontsize=8, ha="right", va="bottom")
            elif m[0] == "point":
                _, x, y, label = m
                ax.annotate(label, (n + x, y), xytext=(-55, -28 if levels[0] > levels[1] else 28),
                            textcoords="offset points", fontsize=9, fontweight="bold",
                            arrowprops=dict(arrowstyle="->"))
            else:
                _, x1, x2, low, high, label = m
                ax.add_patch(plt.Rectangle((n + x1 - 0.5, low), x2 - x1 + 1, high - low, fill=False, ec="magenta", lw=1.6))
                ax.text(n + x1, high, label, color="magenta", fontsize=9, ha="right", va="bottom")
        for y, label, color in zip(levels, ("Entry", "SL", "TP1", "TP2"), ("#1565c0", "#d50000", "#7cb342", "#1b5e20")):
            ax.hlines(y, n - 8, n + 9, color=color, lw=2)
            ax.text(n + 9.5, y, f"{label} {y:.6g}", color=color, fontsize=9, va="center")
        zone = ZoneInfo("Asia/Almaty")
        ticks = list(range(0, n, 15))
        ax.set_xticks(ticks, [datetime.fromtimestamp(view[i].start, zone).strftime("%d.%m %H:%M") for i in ticks], fontsize=8)
        ax.set_xlim(-1, n + 22)
        ax.set_title("RUSVINE CAPITAL SIGNALS\n" + title, fontsize=12, fontweight="bold")
        ax.legend(loc="upper left", fontsize=8)
        ax.grid(alpha=0.2)
        fig.text(0.02, 0.02, "ANALYSIS (qoidaga asoslangan)\n" + analysis, fontsize=9, va="bottom")
        fig.subplots_adjust(bottom=0.16, right=0.97, left=0.09, top=0.91)
        out = io.BytesIO()
        fig.savefig(out, format="png")
        return out.getvalue()
    finally:
        plt.close(fig)
