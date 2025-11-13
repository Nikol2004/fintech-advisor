import pandas as pd

# Very simple keyword lists just for MVP sentiment
POS_WORDS = ["beat", "surge", "rally", "gain", "record", "strong", "upgrade", "outperform"]
NEG_WORDS = ["miss", "plunge", "drop", "loss", "weak", "lawsuit", "fraud", "downgrade"]


def simple_sentiment(title: str) -> float:
    """Very simple keyword-based sentiment score for a news title."""
    if not isinstance(title, str):
        return 0.0
    t = title.lower()
    score = 0
    for w in POS_WORDS:
        if w in t:
            score += 1
    for w in NEG_WORDS:
        if w in t:
            score -= 1
    return float(score)


def add_sentiment(df: pd.DataFrame) -> pd.DataFrame:
    """Add a sentiment_score column to a news DataFrame (if it has 'title')."""
    if "title" not in df.columns:
        return df
    df = df.copy()
    df["sentiment_score"] = df["title"].map(simple_sentiment)
    return df
