import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import json
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from core.data.prices import get_prices
from core.news.rss import default_feeds, fetch_rss
from core.news.api import fetch_alpha_vantage_news, fetch_finnhub_company_news
from core.news.sentiment import add_sentiment
from core.logic.risk import compute_risk
from core.logic.portfolio import (
    allocation_for_score,
    insights_for_label,
    adjust_allocation_with_mood,
)
from core.logic.mood import price_mood_from_prices

load_dotenv()
st.set_page_config(page_title="Micro-Investment Advisor (MVP)", layout="centered")

# ---------------- Sidebar navigation (MVP wizard)
st.sidebar.title("MVP Wizard")
step = st.sidebar.radio(
    "Go to:",
    [
        "👤 Login",
        "🧭 Risk profile",
        "💡 Insights",
        "📊 Mock portfolio",
        "📈 Prices",
        "🗞 News",
        "🧪 Sentiment test",
        "🌡 Market mood",
    ],
    index=0
)

# ---------------- Session state
if "user" not in st.session_state:
    st.session_state.user = None
if "risk" not in st.session_state:
    st.session_state.risk = None
if "allocation" not in st.session_state:
    st.session_state.allocation = None
if "tech_sentiment" not in st.session_state:
    st.session_state.tech_sentiment = 0.0
if "combined_mood_score" not in st.session_state:
    st.session_state.combined_mood_score = 0.0

# ----------------------------------------------------- LOGIN
if step == "👤 Login":
    st.title("🐝 Micro-Investment Advisor (MVP)")
    st.header("Login (demo)")
    name = st.text_input("Your name", value=st.session_state.user or "")
    agree = st.checkbox("I understand this is a demo (no real investing).")

    if st.button("Start session"):
        if name and agree:
            st.session_state.user = name
            st.success(f"Welcome, {name}! Go to **Risk profile** in the sidebar.")
        else:
            st.warning("Please enter your name and accept the checkbox.")

# ----------------------------------------------------- RISK PROFILE
elif step == "🧭 Risk profile":
    st.title("🧭 Risk profile")

    if not st.session_state.user:
        st.info("Please login first in the sidebar.")

    col1, col2 = st.columns(2)
    with col1:
        horizon = st.slider("Investment horizon (years)", 0, 30, 5)
        horizon_pts = min(10, round(horizon / 3))
        drawdown = st.select_slider(
            "Max drop you can tolerate",
            options=["5%", "10%", "20%", "30%+"],
            value="10%",
        )
        drawdown_pts = {"5%": 2, "10%": 4, "20%": 7, "30%+": 10}[drawdown]

        experience = st.select_slider(
            "Investing experience",
            options=["None", "Basic", "Intermediate", "Advanced"],
            value="Basic",
        )
        experience_pts = {"None": 1, "Basic": 3, "Intermediate": 7, "Advanced": 10}[experience]

    with col2:
        income = st.select_slider(
            "Income stability",
            options=["Low", "Medium", "High"],
            value="Medium",
        )
        income_pts = {"Low": 3, "Medium": 6, "High": 10}[income]

        goal = st.select_slider(
            "Main goal",
            options=["Capital preservation", "Balanced growth", "Max growth"],
            value="Balanced growth",
        )
        goal_pts = {"Capital preservation": 2, "Balanced growth": 6, "Max growth": 10}[goal]

    if st.button("Compute risk"):
        answers = {
            "horizon": horizon_pts,
            "drawdown": drawdown_pts,
            "experience": experience_pts,
            "income_stability": income_pts,
            "goal_focus": goal_pts,
        }
        rp = compute_risk(answers)
        st.session_state.risk = rp

        st.success(f"Risk score: **{rp.score}** → **{rp.label}**")
        st.caption(f"Answers (pts): {answers}")

# ----------------------------------------------------- INSIGHTS
elif step == "💡 Insights":
    st.title("💡 Insights")
    rp = st.session_state.risk

    if not rp:
        st.info("Please fill the risk profile first.")
    else:
        bullets = insights_for_label(rp.label)
        st.subheader(f"{rp.label} profile — what it means")
        for b in bullets:
            st.write(f"• {b}")
        st.info("Tip: Market mood & news sentiment influence the portfolio step.")

# ----------------------------------------------------- MOCK PORTFOLIO
elif step == "📊 Mock portfolio":
    st.title("📊 Mock portfolio")

    rp = st.session_state.risk
    if not rp:
        st.info("Please fill the risk profile first.")
    else:
        base_alloc = allocation_for_score(rp.score)
        st.session_state.allocation = base_alloc

        st.subheader("Base allocation (risk-only)")
        st.dataframe(base_alloc, use_container_width=True)
        st.bar_chart(base_alloc.set_index("Asset"))

        st.markdown("### Mood-aware allocation")

        mood = st.session_state.get("combined_mood_score", 0.0)
        st.caption(f"Current market mood score stored: **{mood:.2f}**")

        if mood == 0.0:
            st.info("Tip: Go to 🌡 Market mood and compute it to see the adjustment.")
        else:
            if st.button("Apply market mood adjustment"):
                adjusted = adjust_allocation_with_mood(base_alloc, mood)

                st.subheader("Adjusted allocation (Risk + Mood)")
                st.dataframe(adjusted, use_container_width=True)
                st.bar_chart(adjusted.set_index("Asset"))

        export = {
            "user": st.session_state.user,
            "risk": {"score": rp.score, "label": rp.label, "answers": rp.answers},
            "mood_score": mood,
            "base_allocation": base_alloc.to_dict(orient="records"),
        }
        st.download_button(
            "Download plan (JSON)",
            data=json.dumps(export, indent=2),
            file_name="mvp_plan.json",
            mime="application/json",
        )

# ----------------------------------------------------- PRICES
elif step == "📈 Prices":
    st.title("📈 Prices")

    ticker = st.text_input("Enter a stock/ETF ticker:", "AAPL")
    days = st.slider("Days of history", 30, 365, 120)
    source = st.selectbox("Price source", ["yahoo", "alpha", "finnhub"])

    if st.button("Run analysis"):
        try:
            df = get_prices(ticker, days, source=source)
            st.line_chart(df["Close"])
            st.caption("Last 10 rows")
            st.dataframe(df.tail(10))
        except Exception as e:
            st.error(str(e))

# ----------------------------------------------------- NEWS
elif step == "🗞 News":
    st.title("🗞 News")

    news_ticker = st.text_input("Ticker for news", "AAPL", key="news_ticker")
    sources = st.multiselect(
        "News sources",
        ["RSS (Google/Yahoo)", "Alpha Vantage", "Finnhub"],
        default=["RSS (Google/Yahoo)"],
    )

    if st.button("Fetch news"):
        frames = []

        if "RSS (Google/Yahoo)" in sources:
            frames.append(fetch_rss(default_feeds(news_ticker), limit=15))

        if "Alpha Vantage" in sources:
            try:
                frames.append(fetch_alpha_vantage_news(news_ticker, limit=20))
            except Exception as e:
                st.warning(f"Alpha Vantage: {e}")

        if "Finnhub" in sources:
            try:
                frames.append(fetch_finnhub_company_news(news_ticker, days=14, max_items=20))
            except Exception as e:
                st.warning(f"Finnhub: {e}")

        if not frames:
            st.info("No news returned.")
        else:
            news = pd.concat(frames, ignore_index=True)

            def as_dt(x):
                for fmt in ("s", None):
                    try:
                        return pd.to_datetime(x, unit=fmt) if fmt == "s" else pd.to_datetime(x)
                    except Exception:
                        pass
                return x

            if "published" in news.columns:
                news["published"] = news["published"].map(as_dt)

            news = add_sentiment(news)

            if "sentiment_score" in news.columns:
                st.session_state.tech_sentiment = float(news["sentiment_score"].mean())
            else:
                st.session_state.tech_sentiment = 0.0

            st.subheader("News with sentiment")
            st.dataframe(
                news[["source", "published", "title", "sentiment_score", "link"]],
                use_container_width=True,
            )

            st.caption(
                f"Average sentiment score: {st.session_state.tech_sentiment:.2f} "
                "(>0 bullish, <0 bearish, ≈0 neutral)"
            )

# ----------------------------------------------------- SENTIMENT TEST
elif step == "🧪 Sentiment test":
    st.title("🧪 FinBERT Sentiment Test (dummy)")
    from core.news.finbert_dummy import finbert_sentiment

    text = st.text_area("Enter text to analyze", "Apple stock is doing great!")
    if st.button("Analyze sentiment"):
        score = finbert_sentiment(text)
        st.write(f"Predicted sentiment (dummy): **{score}**")

# ----------------------------------------------------- MARKET MOOD
elif step == "🌡 Market mood":
    st.title("🌡 Market mood")

    from core.data.sectors import get_sector
    from core.logic.sector_mood import sector_price_mood

    ticker = st.text_input("Ticker for mood analysis", "AAPL", key="mood_ticker")
    days = st.slider("Days of history for mood", 30, 365, 120, key="mood_days")

    st.write(
        "This combines:\n"
        "- Ticker momentum (last 5 days)\n"
        "- Sector momentum\n"
        "- News sentiment (from News tab)"
    )

    if st.button("Compute market mood"):
        try:
            df = get_prices(ticker, days, source="yahoo")
            price_score = price_mood_from_prices(df)

            news_sent = st.session_state.get("tech_sentiment", 0.0)

            sector = get_sector(ticker)
            sector_score = sector_price_mood(sector, days=days)

            # simple average of the three components
            combined = (price_score + news_sent + sector_score) / 3.0
            combined = round(float(combined), 3)

            # save for portfolio page
            st.session_state.combined_mood_score = combined

            if combined > 0.1:
                label = "Bullish"
            elif combined < -0.1:
                label = "Bearish"
            else:
                label = "Neutral"

            st.subheader(f"Overall mood for {ticker}: **{label}**")
            st.write(f"- Price momentum: **{price_score:.2f}**")
            st.write(f"- Sector ({sector}) momentum: **{sector_score:.2f}**")
            st.write(f"- News sentiment: **{news_sent:.2f}**")
            st.write(f"- Combined score: **{combined:.2f}**")

            st.line_chart(df["Close"])
        except Exception as e:
            st.error(str(e))
