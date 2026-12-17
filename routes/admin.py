"""Admin dashboard, approvals, moderation, reports, and system settings endpoints."""

from collections import Counter
from flask import Blueprint, current_app, g, jsonify, request

from models.schemas import sanitize_photographer, sanitize_user
from services.auth_service import require_role

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/dashboard", methods=["GET"])
@require_role("admin")
def dashboard_stats():
    db = current_app.extensions["db"]
    customers = db.list_users(role="customer")
    photographers = db.list_photographers()
    bookings = db.list_all_bookings()
    reviews = db.list_all_reviews()

    pending_ph = sum(1 for p in photographers if p.get("verification_status") == "pending")
    approved_ph = sum(1 for p in photographers if p.get("verification_status") == "approved")
    completed_bk = sum(1 for b in bookings if b.get("status") == "Completed")
    cancelled_bk = sum(1 for b in bookings if b.get("status") == "Cancelled")
    confirmed_bk = sum(1 for b in bookings if b.get("status") == "Confirmed")
    pending_bk = sum(1 for b in bookings if b.get("status") == "Pending")

    completed_rev = sum(
        float(b.get("price", 0)) for b in bookings if b.get("status") == "Completed"
    )
    pipeline_rev = sum(
        float(b.get("price", 0))
        for b in bookings
        if b.get("status") in ("Accepted", "Confirmed", "Completed")
    )

    cat_counts = Counter(b.get("category", "Other") for b in bookings)
    status_counts = Counter(b.get("status", "Pending") for b in bookings)

    return (
        jsonify(
            {
                "kpis": {
                    "total_customers": len(customers),
                    "total_photographers": len(photographers),
                    "pending_photographers": pending_ph,
                    "approved_photographers": approved_ph,
                    "total_bookings": len(bookings),
                    "pending_bookings": pending_bk,
                    "confirmed_bookings": confirmed_bk,
                    "completed_bookings": completed_bk,
                    "cancelled_bookings": cancelled_bk,
                    "completed_revenue": completed_rev,
                    "pipeline_revenue": pipeline_rev,
                    "total_reviews": len(reviews),
                },
                "category_breakdown": dict(cat_counts),
                "status_breakdown": dict(status_counts),
                "recent_bookings": bookings[:8],
            }
        ),
        200,
    )


@admin_bp.route("/customers", methods=["GET"])
@require_role("admin")
def list_customers():
    db = current_app.extensions["db"]
    customers = db.list_users(role="customer")
    bookings = db.list_all_bookings()
    bk_counts = Counter(b.get("customer_id") for b in bookings)
    enriched = []
    for c in customers:
        safe = sanitize_user(c)
        safe["booking_count"] = bk_counts.get(c["user_id"], 0)
        enriched.append(safe)
    return jsonify({"customers": enriched, "total": len(enriched)}), 200


@admin_bp.route("/users/<user_id>/status", methods=["PATCH"])
@require_role("admin")
def update_user_status(user_id: str):
    db = current_app.extensions["db"]
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    if new_status not in ("active", "suspended"):
        return jsonify({"error": "Status must be 'active' or 'suspended'"}), 400

    if user_id == g.current_user["user_id"]:
        return jsonify({"error": "Cannot suspend your own admin account"}), 400

    user = db.get_user_by_id(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    updated = db.update_user(user_id, {"status": new_status})
    if user.get("role") == "photographer" and user.get("photographer_id"):
        db.update_photographer(user["photographer_id"], {"account_status": new_status})

    return jsonify({"message": f"Account updated to {new_status}.", "user": sanitize_user(updated)}), 200


@admin_bp.route("/photographers", methods=["GET"])
@require_role("admin")
def list_all_photographers():
    db = current_app.extensions["db"]
    status_filter = (request.args.get("status") or "").strip().lower()
    items = db.list_photographers()
    if status_filter and status_filter != "all":
        items = [p for p in items if p.get("verification_status", "").lower() == status_filter]
    return (
        jsonify(
            {
                "photographers": [sanitize_photographer(p, include_private=True) for p in items],
                "total": len(items),
            }
        ),
        200,
    )


@admin_bp.route("/photographers/<photographer_id>/verify", methods=["PATCH"])
@require_role("admin")
def verify_photographer(photographer_id: str):
    db = current_app.extensions["db"]
    notifier = current_app.extensions["notifier"]
    data = request.get_json(silent=True) or {}
    status = (data.get("verification_status") or data.get("status") or "").strip().lower()
    reason = (data.get("reason") or "").strip()

    if status not in ("approved", "rejected", "pending"):
        return jsonify({"error": "verification_status must be approved, rejected, or pending"}), 400

    ph = db.get_photographer_by_id(photographer_id)
    if not ph:
        return jsonify({"error": "Photographer not found"}), 404

    updates = {"verification_status": status, "rejection_reason": reason}
    if "featured" in data:
        updates["featured"] = bool(data["featured"])
    updated = db.update_photographer(photographer_id, updates)

    notifier.notify_photographer_verification(ph["user_id"], status, reason)
    return (
        jsonify(
            {
                "message": f"Photographer verification updated to {status}.",
                "photographer": sanitize_photographer(updated, include_private=True),
            }
        ),
        200,
    )


@admin_bp.route("/photographers/<photographer_id>/featured", methods=["PATCH"])
@require_role("admin")
def toggle_featured(photographer_id: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_id(photographer_id)
    if not ph:
        return jsonify({"error": "Photographer not found"}), 404
    data = request.get_json(silent=True) or {}
    featured = bool(data.get("featured", not ph.get("featured", False)))
    updated = db.update_photographer(photographer_id, {"featured": featured})
    return (
        jsonify(
            {
                "message": "Featured status updated.",
                "photographer": sanitize_photographer(updated, include_private=True),
            }
        ),
        200,
    )


@admin_bp.route("/bookings", methods=["GET"])
@require_role("admin")
def admin_list_bookings():
    db = current_app.extensions["db"]
    status = (request.args.get("status") or "").strip()
    items = db.list_all_bookings()
    if status and status.lower() != "all":
        items = [b for b in items if b.get("status", "").lower() == status.lower()]
    return jsonify({"bookings": items, "total": len(items)}), 200


@admin_bp.route("/reviews", methods=["GET"])
@require_role("admin")
def admin_list_reviews():
    db = current_app.extensions["db"]
    reviews = db.list_all_reviews()
    return jsonify({"reviews": reviews, "total": len(reviews)}), 200


@admin_bp.route("/reviews/<photographer_id>/<review_id>", methods=["DELETE"])
@require_role("admin")
def admin_delete_review(photographer_id: str, review_id: str):
    db = current_app.extensions["db"]
    ok = db.delete_review(photographer_id, review_id)
    if not ok:
        return jsonify({"error": "Review not found"}), 404
    return jsonify({"message": "Review removed and photographer rating recalculated."}), 200


@admin_bp.route("/services", methods=["GET"])
@require_role("admin")
def admin_list_services():
    db = current_app.extensions["db"]
    services = db.list_all_services()
    ph_map = {p["photographer_id"]: p["full_name"] for p in db.list_photographers()}
    enriched = [
        {**s, "photographer_name": ph_map.get(s.get("photographer_id"), "Photographer")}
        for s in services
    ]
    return jsonify({"services": enriched, "total": len(enriched)}), 200


@admin_bp.route("/settings", methods=["GET", "PUT"])
@require_role("admin")
def admin_settings():
    db = current_app.extensions["db"]
    if request.method == "GET":
        return jsonify({"settings": db.get_system_settings()}), 200

    data = request.get_json(silent=True) or {}
    allowed_keys = {
        "platform_name",
        "support_email",
        "support_phone",
        "default_currency",
        "currency_symbol",
        "platform_commission_pct",
        "auto_approve_photographers",
        "ai_recommendations_enabled",
        "sns_notifications_enabled",
        "maintenance_mode",
        "categories",
    }
    updates = {k: v for k, v in data.items() if k in allowed_keys}
    updated = db.update_system_settings(updates)
    return jsonify({"message": "System settings updated.", "settings": updated}), 200


@admin_bp.route("/reports", methods=["GET"])
@require_role("admin")
def admin_reports():
    db = current_app.extensions["db"]
    photographers = db.list_photographers()
    bookings = db.list_all_bookings()
    reviews = db.list_all_reviews()
    settings = db.get_system_settings()
    commission_pct = float(settings.get("platform_commission_pct", 10)) / 100.0

    # Revenue by category
    rev_by_cat = {}
    for b in bookings:
        if b.get("status") in ("Confirmed", "Completed"):
            cat = b.get("category", "Other")
            rev_by_cat[cat] = rev_by_cat.get(cat, 0.0) + float(b.get("price", 0))

    # Top photographers
    bk_by_ph = Counter(b.get("photographer_id") for b in bookings)
    top_photographers = sorted(
        [
            {
                "photographer_id": p["photographer_id"],
                "full_name": p["full_name"],
                "city": p["city"],
                "rating": p.get("rating", 0),
                "review_count": p.get("review_count", 0),
                "booking_count": bk_by_ph.get(p["photographer_id"], 0),
            }
            for p in photographers
            if p.get("verification_status") == "approved"
        ],
        key=lambda x: (x["booking_count"], x["rating"]),
        reverse=True,
    )[:6]

    sentiment_counts = Counter(
        (r.get("sentiment") or {}).get("sentiment", "Positive") for r in reviews
    )
    completed_rev = sum(
        float(b.get("price", 0)) for b in bookings if b.get("status") == "Completed"
    )

    return (
        jsonify(
            {
                "revenue_by_category": rev_by_cat,
                "top_photographers": top_photographers,
                "sentiment_summary": dict(sentiment_counts),
                "total_completed_revenue": completed_rev,
                "estimated_platform_commission": round(completed_rev * commission_pct, 2),
                "conversion_rate_pct": round(
                    (
                        sum(1 for b in bookings if b.get("status") in ("Confirmed", "Completed"))
                        / max(1, len(bookings))
                    )
                    * 100,
                    1,
                ),
            }
        ),
        200,
    )
