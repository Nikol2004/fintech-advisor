import pandas as pd

def adjust_allocation(df: pd.DataFrame, market_mood: float, sector_mood: float):
    """
    Adjusts portfolio weights based on market conditions.
    Ensures column name is always 'Percent'.
    """

    # --- Standardize column name ---
    df = df.copy()
    if "Weight" in df.columns and "Percent" not in df.columns:
        df = df.rename(columns={"Weight": "Percent"})

    if "Percent" not in df.columns:
        raise KeyError("Portfolio table must contain a 'Percent' column.")

    # --- Normalize before adjusting ---
    df["Percent"] = df["Percent"].astype(float)
    total = df["Percent"].sum()
    if total > 0:
        df["Percent"] = df["Percent"] / total * 100

    # --- Apply adjustments ---
    for i in df.index:
        asset = df.loc[i, "Asset"].lower()

        # Stretch stocks when mood is positive
        if "equity" in asset or "tech" in asset:
            df.loc[i, "Percent"] *= (1 + market_mood * 0.15)

        # Reduce bonds if market is strong
        if "bond" in asset:
            df.loc[i, "Percent"] *= (1 - market_mood * 0.10)

        # Sector-based tilt
        if "tech" in asset:
            df.loc[i, "Percent"] *= (1 + sector_mood * 0.15)

    # Normalize again
    total = df["Percent"].sum()
    if total > 0:
        df["Percent"] = df["Percent"] / total * 100

    return df
