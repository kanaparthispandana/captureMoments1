"""AI Recommendation, Smart Search, Bio Generator, and Sentiment REST endpoints."""

from flask import Blueprint, current_app, jsonify, request

from models.schemas import sanitize_photographer
from services.auth_service import require_role

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


@ai_bp.route("/recommend", methods=["POST"])
def recommend_photographers():
    """Return personalized photographer matches for the 8-question AI Finder brief."""
    data = request.get_json(silent=True) or {}
    recommender = current_app.extensions["recommender"]

    criteria = {
        "category": data.get("category", ""),
        "city": data.get("city") or data.get("location", ""),
        "event_date": data.get("event_date", ""),
        "budget": data.get("budget"),
        "style": data.get("style", ""),
        "indoor_outdoor": data.get("indoor_outdoor", "Both"),
        "experience_preference": data.get("experience_preference", "Any"),
        "special_requirements": data.get("special_requirements", ""),
    }

    try:
        limit = min(12, max(1, int(data.get("limit", 6))))
    except (TypeError, ValueError):
        limit = 6
    matches = recommender.recommend(criteria, limit=limit)

    return (
        jsonify(
            {
                "heading": "Best Matches For You",
                "criteria": criteria,
                "recommendations": matches,
                "total": len(matches),
                "ai_provider": current_app.config.get("AI_PROVIDER", "local"),
            }
        ),
        200,
    )


@ai_bp.route("/smart-search", methods=["GET", "POST"])
def smart_search():
    """Parse natural language queries and return matching photographers."""
    if request.method == "POST":
        query = ((request.get_json(silent=True) or {}).get("query") or "").strip()
    else:
        query = (request.args.get("q") or "").strip()

    ai = current_app.extensions["ai"]
    db = current_app.extensions["db"]
    parsed = ai.parse_smart_search(query)

    photographers = db.list_photographers(only_approved=True, only_active=True)
    matched = []
    for ph in photographers:
        score = 0
        if parsed["category"]:
            if parsed["category"] in ph.get("categories", []):
                score += 40
            else:
                continue
        if parsed["city"]:
            if parsed["city"].lower() in (ph.get("city") or "").lower():
                score += 25
            else:
                score -= 10
        if parsed["max_budget"] is not None:
            if float(ph.get("starting_price", 0)) <= parsed["max_budget"]:
                score += 20
            else:
                continue
        if parsed["min_experience"] is not None:
            if int(ph.get("experience_years", 0)) >= parsed["min_experience"]:
                score += 10
            else:
                continue
        if parsed["style"]:
            if parsed["style"].lower() in [s.lower() for s in ph.get("styles", [])]:
                score += 15
        if parsed["indoor_outdoor"]:
            setting = (ph.get("indoor_outdoor") or "Both").lower()
            if setting in ("both", parsed["indoor_outdoor"].lower()):
                score += 10

        # Keyword boost
        corpus = " ".join(
            [
                ph.get("full_name", ""),
                ph.get("city", ""),
                ph.get("description", ""),
                " ".join(ph.get("categories", [])),
                " ".join(ph.get("styles", [])),
            ]
        ).lower()
        kw_hits = sum(1 for kw in parsed["keywords"] if kw in corpus)
        score += kw_hits * 5
        if not parsed["category"] and not parsed["city"] and not parsed["max_budget"] and parsed["keywords"] and kw_hits == 0:
            continue

        item = sanitize_photographer(ph)
        item["relevance_score"] = score + float(ph.get("rating", 0)) * 2
        matched.append(item)

    matched.sort(key=lambda x: x["relevance_score"], reverse=True)
    return (
        jsonify(
            {
                "parsed_intent": parsed,
                "photographers": matched,
                "total": len(matched),
            }
        ),
        200,
    )


@ai_bp.route("/generate-bio", methods=["POST"])
@require_role("photographer", "admin")
def generate_bio():
    data = request.get_json(silent=True) or {}
    ai = current_app.extensions["ai"]
    try:
        exp_years = max(0, int(data.get("experience_years", 3) or 3))
    except (TypeError, ValueError):
        exp_years = 3
    bio = ai.generate_photographer_bio(
        full_name=data.get("full_name", "Studio Artist"),
        city=data.get("city", "Bengaluru"),
        categories=data.get("categories", ["Wedding"]),
        experience_years=exp_years,
        styles=data.get("styles", ["Candid"]),
    )
    return jsonify({"bio": bio}), 200


@ai_bp.route("/sentiment", methods=["POST"])
def analyze_sentiment():
    data = request.get_json(silent=True) or {}
    ai = current_app.extensions["ai"]
    try:
        rating_val = max(1, min(5, int(data.get("rating", 5) or 5)))
    except (TypeError, ValueError):
        rating_val = 5
    result = ai.analyze_review_sentiment(
        comment=data.get("comment", ""),
        rating=rating_val,
    )
    return jsonify(result), 200
