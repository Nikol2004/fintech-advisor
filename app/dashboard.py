# app/dashboard.py

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# --- Optional market data (yfinance) ---
try:
    import yfinance as yf
except ImportError:
    yf = None

# --- Import your own logic (wrapped in try/except so it still runs if names differ) ---
try:
    from core.logic.signals import compute_buy_hold_sell
except Exception:
    compute_buy_hold_sell = None


# ---------------------------
# Data helpers
# ---------------------------
@st.cache_data(ttl=3600)
def fetch_price_history(ticker: str, days: int = 120) -> pd.DataFrame:
    """Fetch price history for ticker. Uses yfinance as a default."""
    if yf is None:
        # Fallback: fake data if yfinance not available
        dates = pd.date_range(end=datetime.today(), periods=days, freq="B")
        prices = np.cumprod(1 + np.random.normal(0, 0.01, size=len(dates))) * 100
        return pd.DataFrame({"Close": prices}, index=dates)

    end = datetime.today()
    start = end - timedelta(days=int(days * 1.6))  # extra buffer for weekends/holidays
    data = yf.download(ticker, start=start, end=end, progress=False)
    if "Close" not in data.columns:
        raise ValueError("No 'Close' prices returned for ticker.")
    return data[["Close"]].copy()


def _safe_get_session(key, default=None):
    return st.session_state.get(key, default)


# ---------------------------
# Core dashboard view
# ---------------------------
def show_dashboard():
    st.title("Fintech Advisor – Dashboard")

    # --- User context (from your other pages, if you store them) ---
    risk_profile = _safe_get_session("risk_profile", "Not set")
    fav_ticker = _safe_get_session("fav_ticker", "AAPL")  # you can set this from your other pages
    sentiment_news = _safe_get_session("news_sentiment_score", 0.0)
    sentiment_market = _safe_get_session("market_mood_score", 0.0)
    sentiment_sector = _safe_get_session("sector_mood_score", 0.0)

    st.markdown("### Today at a glance")

    col1, col2, col3, col4 = st.columns(4)

    # --------- Market Mood (simple blend of stored scores, if any) ----------
    with col1:
        # Simple heuristic blend – you can replace with your real function
        market_mood = float(sentiment_market or 0.0)
        st.metric(
            "Market Mood",
            f"{market_mood: .2f}",
            help="Overall market mood based on your internal model."
        )

    # --------- News Sentiment ----------
    with col2:
        news_score = float(sentiment_news or 0.0)
        st.metric(
            "News Sentiment",
            f"{news_score: .2f}",
            help="Aggregated sentiment from recent financial news."
        )

    # --------- Risk Profile ----------
    with col3:
        st.metric(
            "Risk Profile",
            risk_profile,
            help="Your current risk profile from the questionnaire."
        )

    # --------- Ticker Signal (AAPL or favourite) ----------
    with col4:
        signal_label = "N/A"
        try:
            df_prices = fetch_price_history(fav_ticker, days=120)
            if compute_buy_hold_sell is not None:
                final_score, label, _ = compute_buy_hold_sell(
                    df_prices,
                    news_sentiment=news_score,
                    market_mood=market_mood,
                    sector_mood=float(sentiment_sector or 0.0),
                )
                signal_label = label
            else:
                signal_label = "HOLD"
        except Exception:
            signal_label = "Error"

        st.metric(
            f"{fav_ticker} Signal",
            signal_label,
            help="Trading signal from your AI model."
        )

    st.markdown("---")

    # ---------------------------
    # Details section
    # ---------------------------
    st.markdown("### Details")

    # Row 1: Market mood + News
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Market Mood")
        st.write(
            """
            This is a quick snapshot combining price action and sentiment.
            You can wire this card to your `mood.py` / `sector_mood.py` logic
            (e.g., per-sector scores) and show more details here.
            """
        )
        st.progress(min(max((market_mood + 1) / 2, 0), 1))  # map [-1,1] → [0,1]

    with c2:
        st.subheader("News Sentiment")
        st.write(
            """
            Display the average sentiment of the latest news headlines,
            or even list the top 3 stories affecting your portfolio.
            """
        )
        st.slider(
            "Average news sentiment (debug view)",
            min_value=-1.0,
            max_value=1.0,
            value=float(news_score),
            disabled=True,
        )

    # Row 2: Portfolio summary + Signal explanation
    c3, c4 = st.columns(2)

    with c3:
        st.subheader("Portfolio Snapshot")
        st.write(
            """
            Once your dynamic portfolio logic is wired, you can show:
            - Top 3 holdings  
            - Cash vs. stocks  
            - Main sector exposure  
            """
        )
        # Placeholder pie values — replace with real weights from portfolio.py
        demo_weights = pd.Series(
            {"Tech": 0.4, "Health": 0.2, "Energy": 0.15, "Finance": 0.25}
        )
        st.plotly_chart(
            demo_weights.plot.pie(
                autopct="%1.0f%%",
                ylabel="",
                title="Example allocation",
            ).figure,
            use_container_width=True,
        )

    with c4:
        st.subheader("Today’s Signal")
        st.write(
            f"""
            **{fav_ticker}** is currently classified as **{signal_label}** by your model.  
            Here you can add a natural-language explanation from your `explain.py`
            or via GPT (e.g., “We suggest HOLD because volatility is high but
            sentiment remains neutral.”).
            """
        )
