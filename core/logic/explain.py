import os
import json
from openai import OpenAI
from dotenv import load_dotenv

# ----------------------------------------------------
# Load .env from project root (…/.. relative to this file)
# ----------------------------------------------------
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ENV_PATH = os.path.join(ROOT_DIR, ".env")
load_dotenv(ENV_PATH)


def _simple_fallback_explanation(
    risk_label: str,
    base_allocation: list,
    adjusted_allocation: list,
    market_mood: float,
    sector_mood: float,
    news_sent: float,
) -> str:
    """
    Used when no OpenAI key is available or the API call fails.
    Gives a basic, deterministic explanation.
    """
    mood_comment = (
        "Markets look optimistic overall."
        if market_mood > 0.2
        else "Markets look slightly negative."
        if market_mood < -0.2
        else "Markets are relatively neutral right now."
    )

    news_comment = (
        "News flow is mostly positive."
        if news_sent > 0.2
        else "News flow is mostly negative."
        if news_sent < -0.2
        else "News flow is mixed."
    )

    return (
        f"- Your risk profile is **{risk_label}**, so the portfolio keeps a balance between risk and safety.\n"
        f"- The **base allocation** reflects this profile, using more stable assets and some growth exposure.\n"
        f"- The **adjusted allocation** slightly tilts the weights based on current market mood and sentiment.\n"
        f"- {mood_comment} {news_comment}\n"
        f"- Overall, the portfolio tries to stay aligned with your risk level while reacting a bit to recent market signals."
    )


def explain_portfolio(
    risk_label: str,
    base_allocation: list,
    adjusted_allocation: list,
    market_mood: float,
    sector_mood: float,
    news_sent: float,
) -> str:
    """
    Calls GPT to produce a user-friendly explanation.
    Falls back to a simple handcrafted explanation if no API key
    or if the API call fails.
    """

    api_key = os.getenv("OPENAI_API_KEY")

    # No key → fallback explanation, do NOT crash the app
    if not api_key:
        return _simple_fallback_explanation(
            risk_label,
            base_allocation,
            adjusted_allocation,
            market_mood,
            sector_mood,
            news_sent,
        )

    client = OpenAI(api_key=api_key)

    prompt = f"""
You are a financial assistant explaining a portfolio to a beginner.
Keep language simple, friendly, and concise.

User risk profile: {risk_label}

Base allocation:
{json.dumps(base_allocation, indent=2)}

Adjusted allocation (after sentiment + market mood):
{json.dumps(adjusted_allocation, indent=2)}

Market mood score (−1 to +1): {market_mood}
Sector mood score (−1 to +1): {sector_mood}
Average news sentiment (−1 to +1): {news_sent}

Write a short explanation covering:
1. Why this portfolio fits their risk profile
2. How market conditions adjusted the weights
3. What the overall takeaway is for the user

Use bullet points and simple English.
Do NOT include disclaimers like “this is not advice”.
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=250,
            temperature=0.5,
        )
        return response.choices[0].message.content.strip()

    except Exception:
        # If the API call fails for any reason, use the deterministic fallback
        return _simple_fallback_explanation(
            risk_label,
            base_allocation,
            adjusted_allocation,
            market_mood,
            sector_mood,
            news_sent,
        )
