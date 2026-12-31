def rsi_series(close, n=14):
    diff = [y - x for x, y in zip(close, close[1:])]
    up = sum(max(d, 0) for d in diff[:n]) / n
    down = sum(max(-d, 0) for d in diff[:n]) / n
    out = [float("nan")] * n
    for i in range(n - 1, len(diff)):
        if i >= n:
            up = (up * (n - 1) + max(diff[i], 0)) / n
            down = (down * (n - 1) + max(-diff[i], 0)) / n
        out.append(100 * up / (up + down) if up + down else 50)
    return out
