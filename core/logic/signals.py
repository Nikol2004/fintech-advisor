import numpy as np
import pandas as pd


# ---------------------------
# Helper: convert any pandas Series to float safely
# ---------------------------
def _to_float(x):
    if isinstance(x, pd.Series):
        return float(x.iloc[-1])
    return float(x)


# ---------------------------
# RSI
# ---------------------------
def compute_rsi(series: pd.Series, period: int = 14):
    delta = series.diff()

    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)

    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()

    # avoid division by zero
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    # fill initial NaNs (first periods) with 50 = neutral
    rsi = rsi.fillna(50.0)
    return rsi


# ---------------------------
# AI TRADING SIGNAL (rule-based BUY / HOLD / SELL)
# ---------------------------
def compute_buy_hold_sell(
    df: pd.DataFrame,
    news_sentiment: float,
    market_mood: float,
    sector_mood: float,
):
    """
    Rule-based BUY / HOLD / SELL model.

    Uses:
      - 20-day momentum
      - MA50 trend
      - RSI (14)
      - Volatility
      - Sentiment (news + mood) as tie-breaker

    Returns:
        final_score (float) in [-1, 1]
        label (str): BUY / HOLD / SELL
        details (dict): for explanation in the UI
    """

    close = df["Close"].dropna()
    if len(close) < 60:
        # not enough data → default to HOLD with neutral score
        return 0.0, "HOLD", {
            "reason": "Not enough price history",
        }

    # --------------------------------------------------
    # BASIC INDICATORS
    # --------------------------------------------------
    last_price = float(close.iloc[-1])

    # Moving averages
    ma20 = _to_float(close.rolling(20).mean().iloc[-1])
    ma50 = _to_float(close.rolling(50).mean().iloc[-1])

    trend_up = last_price > ma50
    trend_score = 1.0 if trend_up else -1.0

    # Momentum over last 20 days
    past_price_20 = float(close.iloc[-20])
    momentum_20d = (last_price - past_price_20) / past_price_20  # e.g. +0.10 = +10%

    # Normalize momentum into [-1, 1] via tanh
    momentum_score = float(np.tanh(momentum_20d * 5.0))

    # RSI
    rsi_series = compute_rsi(close)
    rsi_val = float(rsi_series.iloc[-1])

    if rsi_val < 30:
        rsi_signal = 1.0    # oversold → bullish
    elif rsi_val > 70:
        rsi_signal = -1.0   # overbought → bearish
    else:
        rsi_signal = 0.0

    # Volatility (20-day standard deviation of returns)
    returns = close.pct_change()
    vol_20d = float(returns.rolling(20).std().iloc[-1])

    # Simple threshold: above 3% daily volatility = high
    high_vol = vol_20d > 0.03

    # --------------------------------------------------
    # SENTIMENT (already normalized in [-1, 1])
    # --------------------------------------------------
    news_score = float(news_sentiment or 0.0)
    market_score = float(market_mood or 0.0)
    sector_score = float(sector_mood or 0.0)

    sentiment_combo = (news_score + market_score + sector_score) / 3.0
    # clamp to [-1, 1]
    sentiment_combo = max(-1.0, min(1.0, sentiment_combo))

    # --------------------------------------------------
    # RULE-BASED DECISION
    # --------------------------------------------------
    # 1) Initial label from pure price action
    label = "HOLD"

    # Strong BUY conditions:
    # - Uptrend (price > MA50)
    # - Positive momentum
    # - RSI not overbought
    # - Volatility not crazy high
    if trend_up and momentum_20d > 0 and rsi_val < 65 and not high_vol:
        label = "BUY"

    # Strong SELL conditions:
    # - Downtrend (price < MA50) and RSI high (overbought in a downtrend)
    #   OR
    # - Negative momentum and high volatility
    if (not trend_up and rsi_val > 60) or (momentum_20d < 0 and high_vol):
        label = "SELL"

    # 2) Sentiment can upgrade a HOLD to BUY/SELL in extreme cases
    if label == "HOLD":
        if sentiment_combo >= 0.6 and trend_up and momentum_20d > 0:
            label = "BUY"
        elif sentiment_combo <= -0.6 and (not trend_up) and momentum_20d < 0:
            label = "SELL"

    # --------------------------------------------------
    # FINAL SCORE (for display, not for decision)
    # --------------------------------------------------
    final_score = (
        0.35 * momentum_score +
        0.30 * trend_score +
        0.20 * rsi_signal +
        0.15 * sentiment_combo
    )
    final_score = max(-1.0, min(1.0, final_score))

    # --------------------------------------------------
    # DETAILS for UI
    # --------------------------------------------------
    details = {
        "last_price": last_price,
        "ma20": ma20,
        "ma50": ma50,
        "trend_up": bool(trend_up),
        "momentum_20d": float(momentum_20d),
        "momentum_score": float(momentum_score),
        "rsi": float(rsi_val),
        "rsi_signal": float(rsi_signal),
        "vol_20d": float(vol_20d),
        "high_vol": bool(high_vol),
        "news_score": news_score,
        "market_mood_score": market_score,
        "sector_mood_score": sector_score,
        "sentiment_combo": float(sentiment_combo),
    }

    return float(final_score), label, details
