def finbert_sentiment(text: str) -> float:
    if not text:
        return 0.0

    text_low = text.lower()

    positive_words = [
        "good", "great", "strong", "bullish", "gain", "profit",
        "growth", "record", "beat", "up", "surge", "improve"
    ]
    negative_words = [
        "bad", "weak", "bearish", "loss", "drop", "fall",
        "risk", "warning", "miss", "down", "crash", "decline"
    ]

    score = 0
    for w in positive_words:
        if w in text_low:
            score += 1
    for w in negative_words:
        if w in text_low:
            score -= 1

    # map to {-1, 0, 1}
    if score > 0:
        return 1.0
    elif score < 0:
        return -1.0
    else:
        return 0.0
