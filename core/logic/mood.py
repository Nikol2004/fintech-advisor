import pandas as pd

def price_mood_from_prices(df: pd.DataFrame) -> float:
    """
    Compute a simple price-based mood in [-1, 1].
    Uses last 5-day return and 20-day volatility.
    """
    if df is None or df.empty or "Close" not in df.columns:
        return 0.0

    close = df["Close"].dropna()
    if len(close) < 6:
        return 0.0

    # 5-day return (scalar float)
    r_5 = float(close.iloc[-1] / close.iloc[-6] - 1.0)

    # daily returns
    daily_ret = close.pct_change().dropna()
    if len(daily_ret) == 0:
        return 0.0

    # 20-day volatility (scalar float)
    if len(daily_ret) >= 20:
        vol_20 = float(daily_ret.tail(20).std())
    else:
        vol_20 = float(daily_ret.std())

    # map 5-day return to roughly [-1, 1]
    # about -10% -> -1, +10% -> +1
    price_score = r_5 / 0.10
    if price_score > 1.0:
        price_score = 1.0
    if price_score < -1.0:
        price_score = -1.0

    # penalize if volatility is very high (very jumpy market)
    if vol_20 > 0.05:
        price_score *= 0.7

    return float(round(price_score, 2))


def blend_mood(price_score: float, news_sentiment: float):
    """
    Blend price mood and news sentiment into a single mood score and label.
    Both inputs expected in about [-1, 1].
    """
    combined = (price_score + news_sentiment) / 2.0

    if combined > 0.3:
        label = "Bullish"
    elif combined < -0.3:
        label = "Bearish"
    else:
        label = "Neutral"

    return float(round(combined, 2)), label

SECTOR_TICKERS = {
    "Technology": ["AAPL", "MSFT", "NVDA"],
    "Finance": ["JPM", "BAC", "GS"],
    "Energy": ["XOM", "CVX", "BP"],
    "Healthcare": ["JNJ", "PFE", "UNH"],
}


def compute_sector_mood(days: int = 120, news_sentiment: float = 0.0) -> dict:
    """
    Returns a dictionary: sector -> mood_score (0-100 scale)
    Combines: average sector price trend + global news sentiment.
    """
    from core.data.prices import get_prices
    import numpy as np

    sector_scores = {}

    for sector, tickers in SECTOR_TICKERS.items():
        trends = []

        for t in tickers:
            try:
                df = get_prices(t, days)
                trend = df["Close"][-5:].pct_change().mean()
                trends.append(trend)
            except Exception:
                continue

        if not trends:
            score = 50  # neutral if no data
        else:
            avg_trend = np.mean(trends)
            score = 50 + avg_trend * 400 + news_sentiment * 20
            score = max(0, min(100, score))

        sector_scores[sector] = round(score, 1)

    return sector_scores
