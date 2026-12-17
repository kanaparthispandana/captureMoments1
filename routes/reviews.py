"""Customer reviews & ratings REST endpoints."""

from flask import Blueprint, current_app, g, jsonify, request

from services.auth_service import require_role

reviews_bp = Blueprint("reviews", __name__, url_prefix="/api/reviews")


@reviews_bp.route("", methods=["GET"])
def list_reviews():
    db = current_app.extensions["db"]
    photographer_id = (request.args.get("photographer_id") or "").strip()
    if photographer_id:
        reviews = db.list_reviews_by_photographer(photographer_id)
    else:
        reviews = db.list_all_reviews()
    return jsonify({"reviews": reviews, "total": len(reviews)}), 200


@reviews_bp.route("", methods=["POST"])
@require_role("customer")
def create_review():
    db = current_app.extensions["db"]
    ai = current_app.extensions["ai"]
    notifier = current_app.extensions["notifier"]

    data = request.get_json(silent=True) or {}
    booking_id = (data.get("booking_id") or "").strip()
    comment = (data.get("comment") or "").strip()

    try:
        rating = int(data.get("rating", 0))
    except (TypeError, ValueError):
        rating = 0

    if not booking_id:
        return jsonify({"error": "booking_id is required"}), 400
    if rating < 1 or rating > 5:
        return jsonify({"error": "Rating must be between 1 and 5 stars"}), 400
    if len(comment) < 5:
        return jsonify({"error": "Review comment must be at least 5 characters"}), 400

    booking = db.get_booking(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found"}), 404
    if booking["customer_id"] != g.current_user["user_id"]:
        return jsonify({"error": "You can only review your own bookings"}), 403
    if booking.get("status") != "Completed":
        return (
            jsonify(
                {
                    "error": "Booking not completed",
                    "message": "Reviews can only be submitted after a booking is Completed.",
                }
            ),
            400,
        )

    existing = db.get_review_by_booking(booking_id)
    if existing:
        return (
            jsonify(
                {
                    "error": "Duplicate review",
                    "message": "You have already submitted a review for this booking.",
                }
            ),
            409,
        )

    sentiment = ai.analyze_review_sentiment(comment, rating)
    review = db.create_review(
        {
            "booking_id": booking_id,
            "photographer_id": booking["photographer_id"],
            "customer_id": g.current_user["user_id"],
            "customer_name": g.current_user["full_name"],
            "category": booking.get("category", ""),
            "rating": rating,
            "comment": comment,
            "sentiment": sentiment,
        }
    )

    ph = db.get_photographer_by_id(booking["photographer_id"])
    if ph:
        notifier.send(
            user_id=ph["user_id"],
            title="New Client Review",
            message=f"{g.current_user['full_name']} rated your {booking.get('category')} shoot {rating}/5 stars.",
            event_type="review_received",
            booking_id=booking_id,
        )

    return jsonify({"message": "Review submitted successfully.", "review": review}), 201
