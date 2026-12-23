"""Photographer search, profile, portfolio, and service management REST endpoints."""

import uuid
from flask import Blueprint, current_app, g, jsonify, request

from models.constants import ACTIVE_BOOKING_STATUSES, PHOTOGRAPHY_CATEGORIES
from models.schemas import normalize_categories, sanitize_photographer, validate_phone
from services.auth_service import require_role

photographers_bp = Blueprint("photographers", __name__, url_prefix="/api/photographers")


@photographers_bp.route("", methods=["GET"])
def search_photographers():
    """Search, filter, and sort verified active photographers."""
    db = current_app.extensions["db"]
    recommender = current_app.extensions["recommender"]

    q = (request.args.get("q") or "").strip().lower()
    location = (request.args.get("location") or request.args.get("city") or "").strip().lower()
    category = (request.args.get("category") or request.args.get("type") or "").strip()
    sort_by = (request.args.get("sort") or "recommended").strip().lower()
    available_date = (request.args.get("date") or request.args.get("available_date") or "").strip()
    featured_only = request.args.get("featured", "").lower() in ("1", "true", "yes")

    try:
        min_price = float(request.args.get("min_price")) if request.args.get("min_price") else None
    except ValueError:
        min_price = None
    try:
        max_price_raw = request.args.get("max_price") or request.args.get("budget")
        max_price = float(max_price_raw) if max_price_raw else None
    except ValueError:
        max_price = None
    try:
        min_rating_raw = request.args.get("min_rating") or request.args.get("rating")
        min_rating = float(min_rating_raw) if min_rating_raw else None
    except ValueError:
        min_rating = None
    try:
        min_exp_raw = request.args.get("min_experience") or request.args.get("experience")
        min_exp = int(min_exp_raw) if min_exp_raw else None
    except ValueError:
        min_exp = None

    items = db.list_photographers(only_approved=True, only_active=True)
    filtered = []

    for ph in items:
        if featured_only and not ph.get("featured"):
            continue
        if location and location not in (ph.get("city") or "").lower():
            continue
        if category and category.lower() != "all":
            ph_cats = [c.lower() for c in ph.get("categories", [])]
            if category.lower() not in ph_cats:
                continue
        price = float(ph.get("starting_price", 0) or 0)
        if min_price is not None and price < min_price:
            continue
        if max_price is not None and price > max_price:
            continue
        rating = float(ph.get("rating", 0) or 0)
        if min_rating is not None and rating < min_rating:
            continue
        exp = int(ph.get("experience_years", 0) or 0)
        if min_exp is not None and exp < min_exp:
            continue
        if q:
            haystack = " ".join(
                [
                    ph.get("full_name", ""),
                    ph.get("city", ""),
                    ph.get("description", ""),
                    " ".join(ph.get("categories", [])),
                    " ".join(ph.get("styles", [])),
                ]
            ).lower()
            if not all(tok in haystack for tok in q.split()):
                continue

        clean = sanitize_photographer(ph)
        if available_date:
            avail = recommender.check_real_availability(ph["photographer_id"], available_date)
            if avail.get("checked") and avail.get("is_available") is False:
                continue
            clean["availability_on_date"] = avail
        filtered.append(clean)

    if sort_by == "highest_rated":
        filtered.sort(key=lambda x: (x["rating"], x["review_count"]), reverse=True)
    elif sort_by == "lowest_price":
        filtered.sort(key=lambda x: x["starting_price"])
    elif sort_by == "most_experienced":
        filtered.sort(key=lambda x: (x["experience_years"], x["rating"]), reverse=True)
    else:
        filtered.sort(
            key=lambda x: (x.get("featured", False), x["rating"], x["review_count"]),
            reverse=True,
        )

    return (
        jsonify(
            {
                "photographers": filtered,
                "total": len(filtered),
                "categories": PHOTOGRAPHY_CATEGORIES,
            }
        ),
        200,
    )


@photographers_bp.route("/me", methods=["GET"])
@require_role("photographer")
def get_my_photographer_profile():
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404
    pid = ph["photographer_id"]
    services = db.list_services_by_photographer(pid)
    availability = db.list_availability(pid)
    bookings = db.list_bookings_by_photographer(pid)
    reviews = db.list_reviews_by_photographer(pid)
    completed_revenue = sum(
        float(b.get("price", 0)) for b in bookings if b.get("status") == "Completed"
    )
    projected_revenue = sum(
        float(b.get("price", 0))
        for b in bookings
        if b.get("status") in ("Accepted", "Confirmed", "Completed")
    )
    return (
        jsonify(
            {
                "photographer": sanitize_photographer(ph, include_private=True),
                "services": services,
                "availability": availability,
                "reviews": reviews,
                "stats": {
                    "total_bookings": len(bookings),
                    "pending_requests": sum(1 for b in bookings if b.get("status") == "Pending"),
                    "confirmed_bookings": sum(1 for b in bookings if b.get("status") == "Confirmed"),
                    "completed_bookings": sum(1 for b in bookings if b.get("status") == "Completed"),
                    "completed_revenue": completed_revenue,
                    "projected_revenue": projected_revenue,
                },
            }
        ),
        200,
    )


@photographers_bp.route("/me", methods=["PUT"])
@require_role("photographer")
def update_my_photographer_profile():
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404

    data = request.get_json(silent=True) or {}
    updates = {}
    if "full_name" in data and len(data["full_name"].strip()) >= 2:
        updates["full_name"] = data["full_name"].strip()
        db.update_user(g.current_user["user_id"], {"full_name": updates["full_name"]})
    if "city" in data and data["city"].strip():
        updates["city"] = data["city"].strip()
    if "phone" in data:
        if not validate_phone(data["phone"]):
            return jsonify({"error": "Invalid phone number"}), 400
        updates["phone"] = data["phone"].strip()
    if "experience_years" in data:
        try:
            updates["experience_years"] = max(0, int(data["experience_years"]))
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid experience_years"}), 400
    if "starting_price" in data:
        try:
            price = float(data["starting_price"])
            if price <= 0:
                return jsonify({"error": "Starting price must be positive"}), 400
            updates["starting_price"] = price
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid starting_price"}), 400
    if "categories" in data:
        cats = normalize_categories(data["categories"])
        if not cats:
            return jsonify({"error": "At least one valid category is required"}), 400
        updates["categories"] = cats
    if "styles" in data and isinstance(data["styles"], list):
        updates["styles"] = [str(s).strip() for s in data["styles"] if str(s).strip()]
    if "description" in data and len(data["description"].strip()) >= 10:
        updates["description"] = data["description"].strip()
    if "indoor_outdoor" in data:
        updates["indoor_outdoor"] = data["indoor_outdoor"].strip()

    updated = db.update_photographer(ph["photographer_id"], updates)
    return (
        jsonify(
            {
                "message": "Photographer profile updated.",
                "photographer": sanitize_photographer(updated, include_private=True),
            }
        ),
        200,
    )


@photographers_bp.route("/me/profile-image", methods=["POST"])
@require_role("photographer")
def upload_profile_image():
    db = current_app.extensions["db"]
    media = current_app.extensions["media"]
    ai = current_app.extensions["ai"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404
    if "image" not in request.files:
        return jsonify({"error": "No image file provided"}), 400
    file_obj = request.files["image"]
    ok, err, data_bytes, ext = media.validate_file(file_obj)
    if not ok:
        return jsonify({"error": err}), 400
    content_type = f"image/{'jpeg' if ext == 'jpg' else ('svg+xml' if ext == 'svg' else ext)}"
    mod = ai.moderate_image_metadata(file_obj.filename, len(data_bytes), content_type)
    if not mod["approved"]:
        return jsonify({"error": mod["reason"]}), 400
    try:
        uploaded = media.upload_image(file_obj, folder="profiles")
    except (ValueError, RuntimeError) as exc:
        return jsonify({"error": str(exc)}), 400

    old_url = ph.get("profile_image", "")
    updated = db.update_photographer(ph["photographer_id"], {"profile_image": uploaded["url"]})
    if old_url and old_url != uploaded["url"]:
        media.delete_by_url(old_url)
    return (
        jsonify(
            {
                "message": "Profile image uploaded.",
                "upload": uploaded,
                "photographer": sanitize_photographer(updated, include_private=True),
            }
        ),
        200,
    )


@photographers_bp.route("/me/portfolio", methods=["POST"])
@require_role("photographer")
def add_portfolio_item():
    db = current_app.extensions["db"]
    media = current_app.extensions["media"]
    ai = current_app.extensions["ai"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404

    title = (request.form.get("title") or (request.get_json(silent=True) or {}).get("title") or "Portfolio Shot").strip()
    category = (request.form.get("category") or (request.get_json(silent=True) or {}).get("category") or "Other").strip()

    if "image" in request.files and request.files["image"].filename:
        file_obj = request.files["image"]
        ok, err, data_bytes, ext = media.validate_file(file_obj)
        if not ok:
            return jsonify({"error": err}), 400
        content_type = f"image/{'jpeg' if ext == 'jpg' else ('svg+xml' if ext == 'svg' else ext)}"
        mod = ai.moderate_image_metadata(file_obj.filename, len(data_bytes), content_type)
        if not mod["approved"]:
            return jsonify({"error": mod["reason"]}), 400
        try:
            uploaded = media.upload_image(file_obj, folder="portfolio")
        except (ValueError, RuntimeError) as exc:
            return jsonify({"error": str(exc)}), 400
        url = uploaded["url"]
    else:
        payload = request.get_json(silent=True) or {}
        url = (payload.get("url") or "").strip()
        if not url:
            return jsonify({"error": "Provide an image file or image URL"}), 400

    portfolio = list(ph.get("portfolio", []))
    new_item = {
        "id": f"pf_{uuid.uuid4().hex[:8]}",
        "url": url,
        "title": title,
        "category": category,
    }
    portfolio.append(new_item)
    updated = db.update_photographer(ph["photographer_id"], {"portfolio": portfolio})
    return (
        jsonify(
            {
                "message": "Portfolio item added.",
                "item": new_item,
                "portfolio": updated.get("portfolio", []),
            }
        ),
        201,
    )


@photographers_bp.route("/me/portfolio/<item_id>", methods=["DELETE"])
@require_role("photographer")
def delete_portfolio_item(item_id: str):
    db = current_app.extensions["db"]
    media = current_app.extensions["media"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404
    removed = [i for i in ph.get("portfolio", []) if i.get("id") == item_id]
    portfolio = [i for i in ph.get("portfolio", []) if i.get("id") != item_id]
    db.update_photographer(ph["photographer_id"], {"portfolio": portfolio})
    for item in removed:
        media.delete_by_url(item.get("url", ""))
    return jsonify({"message": "Portfolio item removed.", "portfolio": portfolio}), 200


@photographers_bp.route("/me/services", methods=["POST"])
@require_role("photographer")
def create_service():
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    category = (data.get("category") or "Wedding").strip()
    description = (data.get("description") or "").strip()
    deliverables = (data.get("deliverables") or "Edited high-resolution digital gallery").strip()
    try:
        price = float(data.get("price", 0))
        duration_hours = int(data.get("duration_hours", 4))
    except (TypeError, ValueError):
        return jsonify({"error": "Price and duration_hours must be numeric"}), 400

    if len(title) < 3 or price <= 0 or duration_hours <= 0:
        return jsonify({"error": "Provide a valid title, positive price, and duration"}), 400

    service = db.create_service(
        {
            "photographer_id": ph["photographer_id"],
            "title": title,
            "category": category,
            "price": price,
            "duration_hours": duration_hours,
            "deliverables": deliverables,
            "description": description,
        }
    )
    return jsonify({"message": "Service created.", "service": service}), 201


@photographers_bp.route("/me/services/<service_id>", methods=["PUT", "DELETE"])
@require_role("photographer")
def manage_service(service_id: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404

    if request.method == "DELETE":
        ok = db.delete_service(ph["photographer_id"], service_id)
        if not ok:
            return jsonify({"error": "Service not found"}), 404
        return jsonify({"message": "Service deleted."}), 200

    data = request.get_json(silent=True) or {}
    updates = {}
    for field in ("title", "category", "deliverables", "description"):
        if field in data:
            updates[field] = str(data[field]).strip()
    if "price" in data:
        try:
            updates["price"] = float(data["price"])
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid price"}), 400
    if "duration_hours" in data:
        try:
            updates["duration_hours"] = int(data["duration_hours"])
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid duration_hours"}), 400
    if "active" in data:
        updates["active"] = bool(data["active"])

    updated = db.update_service(ph["photographer_id"], service_id, updates)
    if not updated:
        return jsonify({"error": "Service not found"}), 404
    return jsonify({"message": "Service updated.", "service": updated}), 200


@photographers_bp.route("/<photographer_id>", methods=["GET"])
def get_photographer_detail(photographer_id: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_id(photographer_id)
    if not ph or ph.get("account_status") == "suspended":
        return jsonify({"error": "Photographer not found"}), 404

    services = db.list_services_by_photographer(photographer_id)
    reviews = db.list_reviews_by_photographer(photographer_id)
    availability = db.list_availability(photographer_id)
    bookings = db.list_bookings_by_photographer(photographer_id)
    booked_dates = sorted(
        {
            b["event_date"]
            for b in bookings
            if b.get("status") in ACTIVE_BOOKING_STATUSES and b.get("event_date")
        }
    )
    open_dates = [
        a["date"]
        for a in availability
        if a.get("status") == "available" and a["date"] not in booked_dates
    ]
    blocked_dates = [a["date"] for a in availability if a.get("status") == "blocked"]

    return (
        jsonify(
            {
                "photographer": sanitize_photographer(ph),
                "services": [s for s in services if s.get("active", True)],
                "reviews": reviews,
                "availability": {
                    "open_dates": open_dates,
                    "blocked_dates": blocked_dates,
                    "booked_dates": booked_dates,
                },
            }
        ),
        200,
    )


@photographers_bp.route("/<photographer_id>/services", methods=["GET"])
def get_photographer_services(photographer_id: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_id(photographer_id)
    if not ph or ph.get("account_status") == "suspended":
        return jsonify({"error": "Photographer not found"}), 404
    services = [s for s in db.list_services_by_photographer(photographer_id) if s.get("active", True)]
    return jsonify({"services": services, "total": len(services)}), 200
