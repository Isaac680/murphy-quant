import pandas as pd


def market_structure(df):
    ema50 = df["close"].ewm(span=50, adjust=False).mean()
    ema200 = df["close"].ewm(span=200, adjust=False).mean()

    if pd.isna(ema50.iloc[-1]) or pd.isna(ema200.iloc[-1]):
        return "LATERAL"

    if ema50.iloc[-1] > ema200.iloc[-1]:
        return "ALCISTA"
    if ema50.iloc[-1] < ema200.iloc[-1]:
        return "BAJISTA"
    return "LATERAL"


def atr(df, period=14):
    high = df["high"]
    low = df["low"]
    close = df["close"]

    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()

    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    value = tr.rolling(window=period).mean().iloc[-1]

    if pd.isna(value):
        return None
    return float(value)


def ema_score(df, direction):
    ema20 = df["close"].ewm(span=20, adjust=False).mean().iloc[-1]
    ema50 = df["close"].ewm(span=50, adjust=False).mean().iloc[-1]
    ema200 = df["close"].ewm(span=200, adjust=False).mean().iloc[-1]
    price = df["close"].iloc[-1]

    score = 0
    if direction == "LARGO":
        if price > ema20: score += 10
        if price > ema50: score += 8
        if price > ema200: score += 7
    else:
        if price < ema20: score += 10
        if price < ema50: score += 8
        if price < ema200: score += 7
    return score


def rsi_score(df, direction):
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()

    rs = gain / loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))
    latest = rsi.iloc[-1]

    if pd.isna(latest):
        return 0, None

    latest = float(latest)

    if direction == "LARGO":
        if 45 <= latest <= 65: return 25, latest
        if 40 <= latest <= 70: return 15, latest
        return 0, latest

    if 35 <= latest <= 55: return 25, latest
    if 30 <= latest <= 60: return 15, latest
    return 0, latest


def macd_score(df, direction):
    exp1 = df["close"].ewm(span=12, adjust=False).mean()
    exp2 = df["close"].ewm(span=26, adjust=False).mean()

    macd_line = exp1 - exp2
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    hist = macd_line - signal_line

    latest_macd = macd_line.iloc[-1]
    latest_signal = signal_line.iloc[-1]
    latest_hist = hist.iloc[-1]
    prev_hist = hist.iloc[-2]

    if pd.isna(latest_macd) or pd.isna(latest_signal) or pd.isna(latest_hist):
        return 0

    if direction == "LARGO":
        if latest_macd > latest_signal and latest_hist > prev_hist and latest_hist > 0:
            return 25
        if latest_macd > latest_signal:
            return 15
        return 0

    if latest_macd < latest_signal and latest_hist < prev_hist and latest_hist < 0:
        return 25
    if latest_macd < latest_signal:
        return 15
    return 0


def volume_score(df):
    volume_sma = df["volume"].rolling(20).mean().iloc[-1]
    if pd.isna(volume_sma) or volume_sma <= 0:
        return 0, None

    ratio = float(df["volume"].iloc[-1] / volume_sma)

    if ratio > 1.5: return 25, ratio
    if ratio > 1.2: return 20, ratio
    if ratio > 1.0: return 10, ratio
    return 5, ratio
