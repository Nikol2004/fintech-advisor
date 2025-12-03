# core/logic/mood.py

import numpy as np
import pandas as pd


def price_mood_from_prices(df: pd.DataFrame, lookback: int = 20) -> float:
    """
    Compute a simple 'price mood' score in [-1, 1] based on:
      - recent momentum
      - moving-average trend
      - volatility (high vol = more negative)

    df must contain a 'Close' column.
    """
    if "Close" not in df.columns:
        return 0.0

    close = df["Close"].dropna()
    if len(close) < lookback + 5:
        # not enough data → neutral
        return 0.0

    # --- Momentum (last lookback days) ---
    last_price = float(close.iloc[-1])
    past_price = float(close.iloc[-lookback])
    momentum = (last_price - past_price) / past_price  # e.g. +0.10 = +10%
    # scale with tanh so extreme moves don't explode
    momentum_score = float(np.tanh(momentum * 5.0))  # in approx [-1, 1]

    # --- Trend via moving averages ---
    ma_short = float(close.rolling(lookback).mean().iloc[-1])
    if len(close) >= lookback * 2:
        ma_long = float(close.rolling(lookback * 2).mean().iloc[-1])
    else:
        ma_long = ma_short

    # small buffer to avoid noise
    if ma_short > ma_long * 1.01:
        trend_score = 1.0    # clear uptrend
    elif ma_short < ma_long * 0.99:
        trend_score = -1.0   # clear downtrend
    else:
        trend_score = 0.0    # sideways / unclear

    # --- Volatility (last lookback returns std) ---
    returns = close.pct_change()
    vol = float(returns.rolling(lookback).std().iloc[-1])

    # assume "normal" daily vol ~ 2%; higher → negative mood
    target_vol = 0.02
    if vol <= 0:
        vol_score = 0.0
    else:
        vol_score = (target_vol - vol) / target_vol
        # clamp to [-1, 1]
        vol_score = max(-1.0, min(1.0, vol_score))

    # --- Final price mood score ---
    final = 0.5 * momentum_score + 0.3 * trend_score + 0.2 * vol_score
    final = max(-1.0, min(1.0, final))  # clamp

    return float(final)


def _label_from_score(score: float) -> str:
    """
    Convert any mood score in [-1, 1] to a human-readable label.
    """
    if score <= -0.5:
        return "Bearish"
    elif score <= -0.1:
        return "Cautious"
    elif score < 0.1:
        return "Neutral"
    elif score < 0.5:
        return "Optimistic"
    else:
        return "Bullish"


def blend_mood(price_score: float, news_score: float):
    """
    Blend price-based score and news sentiment score into:
        combined_score in [-1, 1] and a label.

    We trust prices slightly more than news; weights can be tuned later.
    """
    p = max(-1.0, min(1.0, float(price_score)))
    n = max(-1.0, min(1.0, float(news_score)))

    combined = 0.6 * p + 0.4 * n
    combined = max(-1.0, min(1.0, combined))

    label = _label_from_score(combined)
    return float(combined), label
