import random

def finbert_sentiment(text: str) -> float:
    """
    Dummy FinBERT sentiment.
    - returns a random number between -1 and +1
    Replace with real model later.
    """
    return round(random.uniform(-0.8, 0.8), 2)
