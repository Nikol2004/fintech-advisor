import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from core.data.prices import get_prices
from core.news.rss import default_feeds, fetch_rss
from core.news.api import fetch_alpha_vantage_news, fetch_finnhub_company_news
from core.news.sentiment import add_sentiment
from core.news.finbert_dummy import finbert_sentiment
from core.logic.risk import compute_risk
from core.logic.portfolio import allocation_for_score, insights_for_label
from core.logic.mood import price_mood_from_prices, blend_mood
from core.logic.adjust import adjust_allocation
from core.logic.explain import explain_portfolio
from core.logic.signals import compute_buy_hold_sell

load_dotenv()
st.set_page_config(page_title="Micro-Investment Advisor", layout="wide")


# ============================================================

# ============================================================
st.markdown("""
<style>

html, body, [class*="css"]  {
    background-color: #000000 !important;
    color: #EAEAEA !important;
}

.main {
    background-color: #000000 !important;
    color: #EAEAEA !important;
    padding-left: 5%;
    padding-right: 5%;
}

h1, h2, h3, h4 {
    color: #ffffff !important;
    text-shadow: 0px 0px 12px rgba(0, 150, 255, 0.45);
    font-weight: 600 !important;
}

[data-testid="stSidebar"] {
    background-color: #0a0a0a !important;
    padding-top: 20px;
    border-right: 1px solid #111;
}

[data-testid="stSidebar"] * {
    color: #D3D3D3 !important;
}

.stRadio > div [aria-checked="true"] div {
    color: #00c2ff !important;
    font-weight: 700 !important;
    text-shadow: 0px 0px 8px rgba(0, 200, 255, 0.4);
}

input, textarea {
    background-color: #111 !important;
    color: white !important;
    border: 1px solid #444 !important;
}

.stSelectbox div {
    background-color: #0f0f0f !important;
    color: #eaeaea !important;
}

.stSlider > div > div > div > div {
    background: linear-gradient(90deg, #009dff, #00ffe7) !important;
}

.stButton>button {
    background: #00aaff !important;
    color: black !important;
    font-weight: 700 !important;
    border-radius: 6px !important;
}
.stButton>button:hover {
    background: #00eaff !important;
}

.dataframe th {
    background-color: #111 !important;
    color: #00c2ff !important;
}
.dataframe td {
    background-color: #000 !important;
    color: #eaeaea !important;
}

</style>
""", unsafe_allow_html=True)


# ============================================================
# SESSION STATE
# ============================================================
for key, default in {
    "user": None,
    "risk": None,
    "tech_sentiment": 0.0,
    "last_market_score": 0.0,
    "last_sector_mood": 0.0,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# user preferences for portfolio
if "preferences" not in st.session_state:
    st.session_state.preferences = {
        "exclude_oil": False,
        "prefer_esg": False,
        "fav_sectors": [],  # e.g. ["Tech", "Healthcare"]
    }


# ============================================================
# HELPER: APPLY PREFERENCES TO ALLOCATION
# ============================================================
def apply_preferences(df_alloc: pd.DataFrame, prefs: dict) -> pd.DataFrame:
    """
    Apply simple preference rules to a portfolio allocation DataFrame.

    Expected structure:
        - column with asset names (e.g. 'Asset')
        - column with weights (e.g. 'Weight' or 'Allocation')

    Returns a new DataFrame with adjusted & renormalized weights.
    """
    df = df_alloc.copy()

    # identify asset name column
    asset_col = None
    for c in df.columns:
        if c.lower() in ("asset", "ticker", "name"):
            asset_col = c
            break
    if asset_col is None:
        # fallback: first object column
        obj_cols = df.select_dtypes(include="object").columns
        asset_col = obj_cols[0] if len(obj_cols) > 0 else df.columns[0]

    # identify weight column
    weight_col = None
    for c in df.columns:
        if c.lower() in ("weight", "weights", "allocation", "alloc", "target"):
            weight_col = c
            break
    if weight_col is None:
        num_cols = df.select_dtypes(include="number").columns
        weight_col = num_cols[-1]  # last numeric col as fallback

    # work on a numeric copy
    df[weight_col] = pd.to_numeric(df[weight_col], errors="coerce").fillna(0.0)

    # ----- 1) exclude oil & gas / energy -----
    if prefs.get("exclude_oil", False):
        mask_oil = df[asset_col].str.contains(
            "oil|energy|gas", case=False, na=False
        )
        df.loc[mask_oil, weight_col] = 0.0

    # ----- 2) prefer ESG -----
    if prefs.get("prefer_esg", False):
        mask_esg = df[asset_col].str.contains("esg|sustain", case=False, na=False)
        df.loc[mask_esg, weight_col] *= 1.3  # boost ESG holdings a bit

    # ----- 3) favour selected sectors -----
    fav_sectors = prefs.get("fav_sectors", [])
    for sector in fav_sectors:
        # simple text match; you can refine with real mapping later
        mask_sector = df[asset_col].str.contains(sector, case=False, na=False)
        df.loc[mask_sector, weight_col] *= 1.2

    # ----- renormalize weights -----
    total = df[weight_col].sum()
    if total > 0:
        df[weight_col] = df[weight_col] / total

    return df


# ============================================================
# HELPER: EXPLAIN TRADING SIGNAL IN HUMAN LANGUAGE
# ============================================================
def explain_trading_signal(label: str, details: dict) -> str:
    """
    Turn the raw indicators from compute_buy_hold_sell into a short explanation.
    """
    lp = details.get("last_price")
    ma50 = details.get("ma50")
    trend_up = details.get("trend_up")
    mom = details.get("momentum_20d")
    rsi = details.get("rsi")
    high_vol = details.get("high_vol")
    news_score = details.get("news_score")
    market_score = details.get("market_mood_score")
    sector_score = details.get("sector_mood_score")
    sentiment_combo = details.get("sentiment_combo")

    lines = []

    # 1) Overall signal
    if label == "BUY":
        lines.append("• We suggest **BUY** because conditions are mostly supportive for the stock.")
    elif label == "SELL":
        lines.append("• We suggest **SELL** because risk looks elevated compared to the upside.")
    else:
        lines.append("• We suggest **HOLD** because signals are mixed or not strong enough to buy or sell.")

    # 2) Trend
    if lp is not None and ma50 is not None:
        if trend_up:
            lines.append(f"• The price (~{lp:.2f}) is **above** the 50-day average (~{ma50:.2f}), which signals an uptrend.")
        else:
            lines.append(f"• The price (~{lp:.2f}) is **below** the 50-day average (~{ma50:.2f}), which signals a downtrend.")

    # 3) Momentum
    if mom is not None:
        if mom > 0.05:
            lines.append(f"• Over the last 20 days, the stock gained about **{mom*100:.1f}%**, showing strong positive momentum.")
        elif mom > 0.0:
            lines.append(f"• Over the last 20 days, the stock gained about **{mom*100:.1f}%**, showing mild positive momentum.")
        elif mom < -0.05:
            lines.append(f"• Over the last 20 days, the stock lost about **{abs(mom)*100:.1f}%**, showing strong negative momentum.")
        elif mom < 0.0:
            lines.append(f"• Over the last 20 days, the stock lost about **{abs(mom)*100:.1f}%**, showing mild negative momentum.")
        else:
            lines.append("• Recent price momentum is flat, with little change over the last 20 days.")

    # 4) RSI
    if rsi is not None:
        if rsi < 30:
            lines.append(f"• RSI is around **{rsi:.0f}**, which is oversold, often a bullish sign if other signals agree.")
        elif rsi > 70:
            lines.append(f"• RSI is around **{rsi:.0f}**, which is overbought, a warning that the stock may be stretched.")
        else:
            lines.append(f"• RSI is around **{rsi:.0f}**, in a neutral zone (not overbought or oversold).")

    # 5) Volatility
    if high_vol is not None:
        if high_vol:
            lines.append("• Recent volatility is **high**, which increases risk and makes moves less predictable.")
        else:
            lines.append("• Recent volatility is **normal**, which makes the signal more reliable.")

    # 6) Sentiment
    def _sent_label(x):
        if x is None:
            return "neutral"
        if x > 0.2:
            return "positive"
        if x < -0.2:
            return "negative"
        return "mixed/neutral"

    lines.append(
        f"• News sentiment looks **{_sent_label(news_score)}**, "
        f"market mood is **{_sent_label(market_score)}**, "
        f"and sector mood is **{_sent_label(sector_score)}**."
    )

    if sentiment_combo is not None:
        if sentiment_combo > 0.4:
            lines.append("• Overall, sentiment slightly **supports taking risk** on this stock.")
        elif sentiment_combo < -0.4:
            lines.append("• Overall, sentiment is **cautious or negative**, which argues against aggressive buying.")
        else:
            lines.append("• Overall sentiment is fairly **balanced**, so price action matters more than headlines.")

    # 7) Closing line
    if label == "BUY":
        lines.append("• In summary, the technicals and sentiment lean more **bullish**, so a BUY signal is triggered.")
    elif label == "SELL":
        lines.append("• In summary, several risk signals line up, so a **SELL** signal is triggered.")
    else:
        lines.append("• In summary, conditions are not clear enough, so we stay with a **HOLD** stance.")

    return "\n".join(lines)


# ============================================================
# DASHBOARD PAGE
# ============================================================
def show_dashboard():
    st.title("📊 Dashboard Overview")

    if not st.session_state.user:
        st.warning("Please log in first.")
        return

    risk_profile = (
        st.session_state.risk.label if st.session_state.risk is not None else "Not set"
    )
    news_sentiment = float(st.session_state.tech_sentiment or 0.0)
    market_mood = float(st.session_state.last_market_score or 0.0)
    sector_mood = float(st.session_state.last_sector_mood or 0.0)

    # ---------- top summary cards ----------
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Market Mood", f"{market_mood:.2f}")

    with col2:
        st.metric("News Sentiment", f"{news_sentiment:.2f}")

    with col3:
        st.metric("Risk Profile", risk_profile)

    with col4:
        ticker = "AAPL"
        try:
            df = get_prices(ticker, 120, "yahoo")
            score, label, details = compute_buy_hold_sell(
                df, news_sentiment, market_mood, sector_mood
            )
            st.metric(f"{ticker} Signal", label)
        except Exception:
            st.metric(f"{ticker} Signal", "N/A")

    st.markdown("---")

    # ---------- details row ----------
    colA, colB = st.columns(2)

    with colA:
        st.subheader("📰 News Sentiment")
        st.write("Average sentiment from recent financial headlines.")
        st.progress((news_sentiment + 1) / 2)

    with colB:
        st.subheader("📈 Sample Portfolio Snapshot")
        st.write("This will show your real allocation once computed.")
        demo = pd.Series({"Tech": 0.4, "Health": 0.2, "Energy": 0.15, "Finance": 0.25})
        st.bar_chart(demo)

    st.markdown("---")
    st.info(
        "This dashboard summarizes your risk profile, market mood, news sentiment, and AI signal."
    )


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================
st.sidebar.title("Navigation")
step = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Login",
        "Risk profile",
        "Insights",
        "Dynamic portfolio",
        "Prices",
        "News",
        "Sentiment test",
        "Market mood",
        "AI Trading Signal",
    ],
)


# ============================================================
# PAGE ROUTING
# ============================================================
if step == "Dashboard":
    show_dashboard()

# ------------------------------------------------------------
# LOGIN
# ------------------------------------------------------------
elif step == "Login":
    st.title("Micro-Investment Advisor")
    st.subheader("Welcome to the platform.")

    name = st.text_input("Your name")
    agree = st.checkbox("I understand this is a demo.")

    if st.button("Start"):
        if name and agree:
            st.session_state.user = name
            st.success(f"Welcome, {name}!")
        else:
            st.warning("Enter name + accept disclaimer.")


# ------------------------------------------------------------
# RISK PROFILE
# ------------------------------------------------------------
elif step == "Risk profile":
    st.title("Risk Profile")

    if not st.session_state.user:
        st.warning("Please log in first.")
        st.stop()

    col1, col2 = st.columns(2)

    with col1:
        horizon = st.slider("Investment horizon (years)", 0, 30, 5)
        horizon_pts = min(10, round(horizon / 3))

        drawdown = st.select_slider(
            "Max drop tolerated", ["5%", "10%", "20%", "30%+"], "10%"
        )
        drawdown_pts = {"5%": 2, "10%": 4, "20%": 7, "30%+": 10}[drawdown]

        experience = st.select_slider(
            "Experience level", ["None", "Basic", "Intermediate", "Advanced"], "Basic"
        )
        experience_pts = {"None": 1, "Basic": 3, "Intermediate": 7, "Advanced": 10}[
            experience
        ]

    with col2:
        income = st.select_slider("Income stability", ["Low", "Medium", "High"], "Medium")
        income_pts = {"Low": 3, "Medium": 6, "High": 10}[income]

        goal = st.select_slider(
            "Main goal",
            ["Capital preservation", "Balanced growth", "Max growth"],
            "Balanced growth",
        )
        goal_pts = {
            "Capital preservation": 2,
            "Balanced growth": 6,
            "Max growth": 10,
        }[goal]

    if st.button("Compute risk"):
        answers = {
            "horizon": horizon_pts,
            "drawdown": drawdown_pts,
            "experience": experience_pts,
            "income_stability": income_pts,
            "goal_focus":goal_pts,
        }

        rp = compute_risk(answers)
        st.session_state.risk = rp

        st.success(f"Risk Score: **{rp.score} → {rp.label}**")


# ------------------------------------------------------------
# INSIGHTS
# ------------------------------------------------------------
elif step == "Insights":
    st.title("Investor Insights")
    rp = st.session_state.risk

    if not rp:
        st.warning("Complete risk profile first.")
    else:
        for line in insights_for_label(rp.label):
            st.write(f"• {line}")


# ------------------------------------------------------------
# DYNAMIC PORTFOLIO (with preferences)
# ------------------------------------------------------------
elif step == "Dynamic portfolio":
    st.title("Dynamic Portfolio (AI Adjusted)")

    rp = st.session_state.risk
    if not rp:
        st.info("Complete risk profile first.")
    else:
        # ---------- preferences UI ----------
        st.subheader("Personal Preferences")

        pref_col1, pref_col2 = st.columns(2)
        with pref_col1:
            exclude_oil = st.checkbox(
                "Exclude Oil & Gas",
                value=st.session_state.preferences.get("exclude_oil", False),
            )
            prefer_esg = st.checkbox(
                "Prefer ESG / Sustainable funds",
                value=st.session_state.preferences.get("prefer_esg", False),
            )

        with pref_col2:
            fav_sectors = st.multiselect(
                "Overweight sectors",
                ["Tech", "Technology", "Healthcare", "Health", "Energy",
                 "Financials", "Finance", "Consumer", "Utilities"],
                default=st.session_state.preferences.get("fav_sectors", []),
            )

        # store preferences in session
        st.session_state.preferences = {
            "exclude_oil": exclude_oil,
            "prefer_esg": prefer_esg,
            "fav_sectors": fav_sectors,
        }

        st.markdown("---")

        # ---------- base & adjusted allocation ----------
        base_alloc = allocation_for_score(rp.score)

        mood = st.session_state.last_market_score
        sector = st.session_state.last_sector_mood

        adjusted = adjust_allocation(base_alloc, mood, sector)
        pref_adjusted = apply_preferences(adjusted, st.session_state.preferences)

        st.subheader("Suggested Allocation (after preferences)")
        st.dataframe(pref_adjusted)

        # choose weight column for chart
        weight_col = None
        for c in pref_adjusted.columns:
            if c.lower() in ("weight", "weights", "allocation", "alloc", "target"):
                weight_col = c
                break
        if weight_col is None:
            num_cols = pref_adjusted.select_dtypes(include="number").columns
            weight_col = num_cols[-1]

        asset_col = None
        for c in pref_adjusted.columns:
            if c.lower() in ("asset", "ticker", "name"):
                asset_col = c
                break
        if asset_col is None:
            obj_cols = pref_adjusted.select_dtypes(include="object").columns
            asset_col = obj_cols[0] if len(obj_cols) > 0 else pref_adjusted.columns[0]

        chart_df = pref_adjusted[[asset_col, weight_col]].set_index(asset_col)
        st.bar_chart(chart_df)

        explanation = explain_portfolio(
            rp.label,
            base_alloc.to_dict(orient="records"),
            pref_adjusted.to_dict(orient="records"),
            mood,
            sector,
            st.session_state.tech_sentiment,
        )

        st.subheader("📘 Why this Portfolio (with preferences)?")
        st.write(explanation)


# ------------------------------------------------------------
# PRICES
# ------------------------------------------------------------
elif step == "Prices":
    st.title("Price Analysis")

    ticker = st.text_input("Ticker", "AAPL")
    days = st.slider("History (days)", 30, 365, 120)

    if st.button("Run"):
        try:
            df = get_prices(ticker, days, "yahoo")
            st.line_chart(df["Close"])
            st.dataframe(df.tail(10))
        except Exception as e:
            st.error(str(e))


# ------------------------------------------------------------
# NEWS
# ------------------------------------------------------------
elif step == "News":
    st.title("Market News")

    ticker = st.text_input("Ticker", "AAPL")
    sources = st.multiselect(
        "Sources",
        ["RSS (Google/Yahoo)", "Alpha Vantage", "Finnhub"],
        ["RSS (Google/Yahoo)"],
    )

    if st.button("Fetch"):
        frames = []

        if "RSS (Google/Yahoo)" in sources:
            frames.append(
                fetch_rss(default_feeds(ticker), limit=15, query=ticker)
            )

        if "Alpha Vantage" in sources:
            try:
                frames.append(fetch_alpha_vantage_news(ticker, 20))
            except Exception as e:
                st.warning(e)

        if "Finnhub" in sources:
            try:
                frames.append(fetch_finnhub_company_news(ticker, 14, 20))
            except Exception as e:
                st.warning(e)

        if frames:
            news = pd.concat(frames, ignore_index=True)

            # fix dates
            def fix_dt(x):
                for fmt in ("s", None):
                    try:
                        return (
                            pd.to_datetime(x, unit=fmt)
                            if fmt == "s"
                            else pd.to_datetime(x)
                        )
                    except Exception:
                        pass
                return x

            if "published" in news.columns:
                news["published"] = news["published"].map(fix_dt)

            news = add_sentiment(news)
            st.session_state.tech_sentiment = float(
                news["sentiment_score"].mean()
            )

            st.dataframe(
                news[["source", "published", "title", "sentiment_score", "link"]]
            )
            st.caption(
                f"Avg sentiment: {st.session_state.tech_sentiment:.2f}"
            )


# ------------------------------------------------------------
# SENTIMENT TEST
# ------------------------------------------------------------
elif step == "Sentiment test":
    st.title("FinBERT Test (Dummy Model)")

    txt = st.text_area("Text to analyze", "Apple stock is doing great!")
    if st.button("Analyze"):
        score = finbert_sentiment(txt)
        if score > 0:
            label = "Positive"
        elif score < 0:
            label = "Negative"
        else:
            label = "Neutral"

        st.write(f"Sentiment score = {score}")
        st.write(f"Label: **{label}**")


# ------------------------------------------------------------
# MARKET MOOD ENGINE
# ------------------------------------------------------------
elif step == "Market mood":
    st.title("Market Mood Engine")

    ticker = st.text_input("Ticker", "AAPL")
    days = st.slider("History (days)", 30, 365, 120)

    st.caption(
        "Tip: for better news mood, first go to the **News** page and fetch headlines "
        "for this ticker so sentiment is up-to-date."
    )

    if st.button("Compute mood"):
        try:
            df = get_prices(ticker, days, "yahoo")

            # ---- choose lookback window based on slider ----
            # we don't want it too tiny or too huge
            lookback = max(10, min(days - 5, 60))  # between 10 and 60 days
            st.caption(f"Price mood computed over last {lookback} days.")

            # --- price-based mood ---
            price_score = price_mood_from_prices(df, lookback=lookback)

            # --- news-based mood (already stored when you fetched news) ---
            news_sent = float(st.session_state.tech_sentiment or 0.0)

            combined, label = blend_mood(price_score, news_sent)

            # store for other pages (portfolio, signals, etc.)
            st.session_state.last_market_score = combined
            st.session_state.last_sector_mood = news_sent

            # ---------- Top metrics ----------
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Price mood", f"{price_score:.2f}")
            with col2:
                st.metric("News sentiment", f"{news_sent:.2f}")
            with col3:
                st.metric("Combined mood", f"{combined:.2f}", help=f"Label: {label}")

            st.subheader(f"Overall label: **{label}**")

            if news_sent == 0.0:
                st.info(
                    "News sentiment is 0.0 (neutral). This usually means you haven't "
                    "fetched news yet, or the headlines were mixed."
                )

            # ---------- Price chart ----------
            st.markdown("### Price history")
            st.line_chart(df["Close"])

        except Exception as e:
            st.error(str(e))


# ------------------------------------------------------------
# AI TRADING SIGNAL
# ------------------------------------------------------------
elif step == "AI Trading Signal":
    st.title("AI Trading Signal")

    ticker = st.text_input("Ticker", "AAPL")
    days = st.slider("History", 30, 200, 120)

    st.caption(
        "Tip: for better signals, first fetch **News** and compute **Market mood** "
        "so sentiment values are up-to-date."
    )

    if st.button("Generate Signal"):
        try:
            df = get_prices(ticker, days, "yahoo")

            final_score, label, details = compute_buy_hold_sell(
                df,
                st.session_state.tech_sentiment,
                st.session_state.last_market_score,
                st.session_state.last_sector_mood,
            )

            st.markdown(f"## Signal: **{label}**")
            st.markdown(f"### Score: {final_score:.3f}")

            st.subheader("🧠 Why this signal?")
            explanation = explain_trading_signal(label, details)
            st.markdown(explanation)

            st.subheader("🔍 Raw indicators")
            st.json(details)

            st.subheader("📈 Price history")
            st.line_chart(df["Close"])

        except Exception as e:
            st.error(str(e))
