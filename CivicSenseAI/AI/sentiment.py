"""
Sentiment analysis: DistilBERT (sst-2) when USE_ML_MODELS is on,
with an automatic lexicon-based fallback (no internet / no torch needed).
"""
from AI.config import USE_ML_MODELS

_pipeline = None
_load_attempted = False

NEG_WORDS = {
    "no", "not", "never", "broken", "leak", "leaking", "overflow", "overflowing",
    "smell", "stink", "garbage", "trash", "dirty", "unsafe", "danger", "dangerous",
    "urgent", "emergency", "accident", "injured", "injury", "dead", "died", "dying",
    "flood", "flooding", "collapse", "collapsed", "fire", "electrocut", "shock",
    "sewage", "contaminated", "disease", "outbreak", "months", "weeks", "again",
    "still", "worst", "terrible", "horrible", "disgusting", "angry", "furious",
    "fed up", "ignored", "no response", "useless", "pathetic", "shameful",
}
POS_WORDS = {
    "thank", "thanks", "good", "great", "resolved", "fixed", "fast", "quick",
    "appreciate", "happy", "satisfied", "excellent", "well done", "improved",
}
URGENCY_WORDS = {
    "urgent", "emergency", "immediately", "asap", "danger", "dangerous", "life",
    "children", "child", "hospital", "accident", "fire", "electrocut", "collapse",
}


def _lexicon_sentiment(text: str):
    t = text.lower()
    neg = sum(1 for w in NEG_WORDS if w in t)
    pos = sum(1 for w in POS_WORDS if w in t)
    urgency_hits = sum(1 for w in URGENCY_WORDS if w in t)

    if neg == 0 and pos == 0:
        label, score = "NEUTRAL", 0.5
    elif neg >= pos:
        # more negative signal -> lower (worse) score
        score = max(0.05, 0.5 - 0.08 * neg)
        label = "NEGATIVE"
    else:
        score = min(0.95, 0.5 + 0.08 * pos)
        label = "POSITIVE"

    return {
        "label": label,
        "score": round(score, 3),
        "urgency_hits": urgency_hits,
    }


def _load_ml_pipeline():
    global _pipeline, _load_attempted
    if _load_attempted:
        return _pipeline
    _load_attempted = True
    try:
        from transformers import pipeline
        _pipeline = pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english",
        )
    except Exception as e:  # noqa: BLE001 - any failure -> fallback silently
        print(f"[sentiment] ML model unavailable, using lexicon fallback ({e})")
        _pipeline = None
    return _pipeline


def analyze_sentiment(text: str) -> dict:
    """Returns {label, score, urgency_hits}. Never raises."""
    if not text or not text.strip():
        return {"label": "NEUTRAL", "score": 0.5, "urgency_hits": 0}

    if USE_ML_MODELS:
        pipe = _load_ml_pipeline()
        if pipe is not None:
            try:
                result = pipe(text[:512])[0]
                lex = _lexicon_sentiment(text)  # still get urgency_hits from lexicon
                return {
                    "label": result["label"],
                    "score": round(float(result["score"]), 3),
                    "urgency_hits": lex["urgency_hits"],
                }
            except Exception as e:  # noqa: BLE001
                print(f"[sentiment] ML inference failed, falling back ({e})")

    return _lexicon_sentiment(text)
