import pandas as pd

def allocation_for_score(score: int) -> pd.DataFrame:
    """
    Base allocation purely from risk score.
    Percent column sums to 100.
    """
    # Example UCITS-friendly tickers are illustrative only
    if score < 35:
        rows = [
            {"Asset": "Global Equity (e.g., VWCE)", "Weight": 20},
            {"Asset": "Global Bonds (e.g., AGGH/EUNA)", "Weight": 60},
            {"Asset": "Cash / T-Bills (e.g., BIL/EU cash)", "Weight": 20},
        ]
    elif score < 70:
        rows = [
            {"Asset": "Global Equity (e.g., VWCE)", "Weight": 50},
            {"Asset": "AI/Tech Tilt (e.g., IUIT/NDX ETF)", "Weight": 10},
            {"Asset": "Global Bonds (e.g., AGGH/EUNA)", "Weight": 30},
            {"Asset": "Cash / T-Bills", "Weight": 10},
        ]
    else:
        rows = [
            {"Asset": "Global Equity (e.g., VWCE)", "Weight": 70},
            {"Asset": "AI/Tech Tilt (e.g., IUIT/NDX ETF)", "Weight": 15},
            {"Asset": "Global Bonds (e.g., AGGH/EUNA)", "Weight": 10},
            {"Asset": "Cash / T-Bills", "Weight": 5},
        ]
    return pd.DataFrame(rows)


def insights_for_label(label: str) -> list[str]:
    """
    Short bullet-point explanation for each risk label.
    """
    if label == "Conservative":
        return [
            "Prioritize stability and low drawdowns.",
            "Use broad bond exposure; keep a cash buffer.",
            "Smaller equity slice for long-term growth.",
        ]
    if label == "Balanced":
        return [
            "Mix growth and stability; rebalance annually.",
            "Add a small theme tilt (e.g., AI/Tech).",
            "Diversify across regions and durations.",
        ]
    # Growth
    return [
        "Maximize long-term equity growth; accept volatility.",
        "Keep a modest bond/cash ballast for liquidity.",
        "Use disciplined rebalancing to control risk.",
    ]


def adjust_allocation_with_mood(allocation_df: pd.DataFrame, mood_score: float) -> pd.DataFrame:
    """
    Adjusts portfolio allocations based on market mood.

    - mood_score is expected roughly in [-1, 1]
    - positive mood → tilt toward equities
    - negative mood → tilt toward bonds
    - tilt is small (max ±5% of total portfolio)

    The function returns a new DataFrame with a 'Weight' column
    summing to 100.
    """
    df = allocation_df.copy()

    # Make sure we have a Weight column (in case older code still uses 'Percent')
    if "Weight" not in df.columns and "Percent" in df.columns:
        df["Weight"] = df["Percent"]
        df.drop(columns=["Percent"], inplace=True)

    # Clamp mood_score so it can't explode
    mood_score = max(min(mood_score, 1.0), -1.0)

    # Max tilt = 5% of portfolio
    tilt = mood_score * 5.0  # => -5 .. +5

    # Identify stocks vs bonds by name (very rough, but fine for MVP)
    stock_mask = df["Asset"].str.contains("Equity|Stock|ETF|AI/Tech", case=False)
    bond_mask = df["Asset"].str.contains("Bond", case=False)

    # Apply tilts
    df.loc[stock_mask, "Weight"] = df.loc[stock_mask, "Weight"] + tilt
    df.loc[bond_mask, "Weight"] = df.loc[bond_mask, "Weight"] - tilt

    # Ensure no negative weights
    df["Weight"] = df["Weight"].clip(lower=0)

    # Renormalize so weights sum to 100
    total = df["Weight"].sum()
    if total > 0:
        df["Weight"] = df["Weight"] / total * 100

    return df.round(2)
