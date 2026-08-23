"""
Duplicate detection: is this new complaint the same real-world issue as an
existing open one? Combines text similarity (Sentence-Transformers, or
difflib fallback) with geo-proximity (haversine distance) and category match.

This also powers the "crowd verification" novelty feature: instead of
creating noisy duplicate rows, a matched duplicate just adds an upvote to
the original complaint, bumping its priority automatically.
"""
import math
from difflib import SequenceMatcher
from AI.config import USE_ML_MODELS

_model = None
_load_attempted = False

TEXT_SIM_THRESHOLD = 0.55
DISTANCE_THRESHOLD_METERS = 500


def _haversine_m(lat1, lon1, lat2, lon2) -> float:
    if None in (lat1, lon1, lat2, lon2):
        return float("inf")
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def _load_ml_model():
    global _model, _load_attempted
    if _load_attempted:
        return _model
    _load_attempted = True
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    except Exception as e:  # noqa: BLE001
        print(f"[duplicate] ML model unavailable, using difflib fallback ({e})")
        _model = None
    return _model


def _text_similarity(a: str, b: str) -> float:
    if USE_ML_MODELS:
        model = _load_ml_model()
        if model is not None:
            try:
                from sentence_transformers import util
                vecs = model.encode([a, b], convert_to_tensor=True)
                return float(util.cos_sim(vecs[0], vecs[1])[0][0])
            except Exception as e:  # noqa: BLE001
                print(f"[duplicate] ML inference failed, falling back ({e})")
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def find_duplicate(new_text: str, new_lat, new_lng, new_category: str, existing_complaints: list) -> dict | None:
    """
    existing_complaints: list of dicts with keys:
        complaint_id, complaint, category, latitude, longitude, status
    Only considers complaints that are not already Resolved and share category.
    Returns the best-matching existing complaint dict, or None.
    """
    best_match, best_score = None, 0.0
    for c in existing_complaints:
        if c.get("status") == "Resolved":
            continue
        if c.get("category") != new_category:
            continue
        dist = _haversine_m(new_lat, new_lng, c.get("latitude"), c.get("longitude"))
        if dist > DISTANCE_THRESHOLD_METERS:
            continue
        sim = _text_similarity(new_text, c.get("complaint", ""))
        if sim >= TEXT_SIM_THRESHOLD and sim > best_score:
            best_score, best_match = sim, c

    return best_match
