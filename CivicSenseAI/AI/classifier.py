"""
Category classification (+ department routing + priority scoring).
Uses Sentence-Transformers semantic similarity when USE_ML_MODELS is on,
falls back to a keyword/lexicon matcher otherwise.
"""
from AI.config import USE_ML_MODELS, CATEGORY_MAP, PRIORITY_LEVELS
from AI.sentiment import analyze_sentiment

_model = None
_load_attempted = False
_category_embeddings = None

KEYWORDS = {
    "Water Supply": ["water", "pipe", "leak", "tap", "supply", "tanker", "borewell", "drainage", "sewage", "drink"],
    "Electricity": ["electric", "power", "voltage", "transformer", "wire", "current", "streetlight", "light pole", "outage", "shock"],
    "Roads & Potholes": ["road", "pothole", "street", "pavement", "footpath", "bridge", "traffic", "signal", "asphalt"],
    "Garbage & Sanitation": ["garbage", "trash", "waste", "dump", "sanitation", "toilet", "sewer", "dirty", "smell", "sweeping"],
    "Public Safety": ["safety", "crime", "theft", "harassment", "accident", "fire", "stray dog", "danger", "unsafe", "assault"],
    "Noise Pollution": ["noise", "loud", "horn", "construction sound", "speaker", "music blasting"],
}


def _keyword_classify(text: str) -> str:
    t = text.lower()
    best_cat, best_hits = "Other", 0
    for cat, words in KEYWORDS.items():
        hits = sum(1 for w in words if w in t)
        if hits > best_hits:
            best_hits, best_cat = hits, cat
    return best_cat


def _load_ml_model():
    global _model, _load_attempted, _category_embeddings
    if _load_attempted:
        return _model
    _load_attempted = True
    try:
        from sentence_transformers import SentenceTransformer, util
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        cats = list(CATEGORY_MAP.keys())
        _category_embeddings = {
            "labels": cats,
            "vecs": _model.encode(cats, convert_to_tensor=True),
            "util": util,
        }
    except Exception as e:  # noqa: BLE001
        print(f"[classifier] ML model unavailable, using keyword fallback ({e})")
        _model = None
    return _model


def classify_category(text: str) -> str:
    if USE_ML_MODELS:
        model = _load_ml_model()
        if model is not None and _category_embeddings is not None:
            try:
                util = _category_embeddings["util"]
                q_vec = model.encode(text, convert_to_tensor=True)
                sims = util.cos_sim(q_vec, _category_embeddings["vecs"])[0]
                best_idx = int(sims.argmax())
                return _category_embeddings["labels"][best_idx]
            except Exception as e:  # noqa: BLE001
                print(f"[classifier] ML inference failed, falling back ({e})")
    return _keyword_classify(text)


def compute_priority(category: str, sentiment: dict, upvotes: int = 0) -> dict:
    """
    Combines category base weight + sentiment negativity + urgency keyword
    hits + crowd upvotes into a single 0-10 priority_score and a label.
    """
    meta = CATEGORY_MAP.get(category, CATEGORY_MAP["Other"])
    base = meta["base_weight"]  # 1-4

    sentiment_penalty = 0
    if sentiment["label"] == "NEGATIVE":
        sentiment_penalty = (0.5 - sentiment["score"]) * 6  # more negative -> higher
        sentiment_penalty = max(0, sentiment_penalty)

    urgency_boost = sentiment.get("urgency_hits", 0) * 1.2
    upvote_boost = min(upvotes * 0.4, 3.0)  # crowd verification, capped

    score = base + sentiment_penalty + urgency_boost + upvote_boost
    score = round(min(score, 10), 2)

    if score >= 7.5:
        label = "Critical"
    elif score >= 5:
        label = "High"
    elif score >= 2.5:
        label = "Medium"
    else:
        label = "Low"

    return {"priority_score": score, "priority": label, "department": meta["department"],
            "sla_hours": meta["sla_hours"]}


def classify_complaint(text: str, upvotes: int = 0) -> dict:
    """One-shot helper: category + department + sentiment + priority."""
    category = classify_category(text)
    sentiment = analyze_sentiment(text)
    priority_info = compute_priority(category, sentiment, upvotes)
    return {
        "category": category,
        "sentiment": sentiment["label"],
        "sentiment_score": sentiment["score"],
        **priority_info,
    }
