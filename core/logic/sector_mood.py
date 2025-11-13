import pandas as pd

from core.data.prices import get_prices
from core.data.sectors import SECTOR_MAP


# Example members per sector for MVP – you can adjust or expand later.
SECTOR_MEMBERS = {
    "Technology": ["AAPL", "MSFT", "NVDA", "GOOGL", "META"],
    "Financials": ["JPM", "BAC", "WFC"],
    "Energy": ["XOM", "CVX"],
    "Consumer Discretionary": ["AMZN", "TSLA"],
    "Healthcare": ["UNH", "PFE"],
    "Consumer Staples": ["KO", "PEP"],
}


def sector_price_mood(sector: str, days: int = 60) -> float:
    """
    Compute a simple sector momentum score based on average 5-day returns
    of a few representative tickers in that sector.

    Returns a float (can be positive, negative, or 0 if unknown).
    """
    tickers = SECTOR_MEMBERS.get(sector, [])

    # If we don't have a list for this sector, try to infer from SECTOR_MAP
    if not tickers:
        tickers = [t for t, s in SECTOR_MAP.items() if s == sector]

    if not tickers:
        return 0.0

    returns = []

    for t in tickers:
        try:
            df = get_prices(t, days)
            close = df["Close"].dropna()
            if len(close) >= 6:
                # average 5-day return
                r_5 = close.pct_change().tail(5).mean()
                returns.append(float(r_5))
        except Exception:
            # ignore tickers that fail
            continue

    if not returns:
        return 0.0

    # Average of all 5-day returns for the sector
    avg_ret = float(pd.Series(returns).mean())

    # You can leave it as is, or lightly scale it if you want
    return round(avg_ret, 3)
