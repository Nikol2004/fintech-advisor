# core/news/sentiment.py

import pandas as pd
from .finbert_dummy import finbert_sentiment


def add_sentiment(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add a sentiment_score column to a news DataFrame (if it has 'title').

    Uses finbert_sentiment(title) which returns a score in [-1, 1].
    This makes sentiment consistent between:
      - the News page (headline sentiment)
      - the Sentiment test page (manual text)
    """
    if "title" not in df.columns:
        return df

    df = df.copy()
    # make sure we always pass a string to the sentiment function
    df["sentiment_score"] = df["title"].fillna("").map(finbert_sentiment)
    return df
