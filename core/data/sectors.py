# Very small static sector map for MVP.
# You can expand this list later if you want.

SECTOR_MAP = {
    "AAPL": "Technology",
    "MSFT": "Technology",
    "GOOGL": "Technology",
    "AMZN": "Consumer Discretionary",
    "TSLA": "Consumer Discretionary",
    "META": "Technology",
    "NVDA": "Technology",

    "JPM": "Financials",
    "BAC": "Financials",
    "WFC": "Financials",

    "XOM": "Energy",
    "CVX": "Energy",

    "KO": "Consumer Staples",
    "PEP": "Consumer Staples",

    "UNH": "Healthcare",
    "PFE": "Healthcare",
}


def get_sector(ticker: str) -> str:
    """
    Return the sector name for a given ticker.
    If we don't know it, return 'Unknown'.
    """
    ticker = ticker.upper()
    return SECTOR_MAP.get(ticker, "Unknown")
