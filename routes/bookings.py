"""Booking creation, status lifecycle, and double-booking prevention REST endpoints."""

from datetime import datetime, timezone
from flask import Blueprint, current_app, g, jsonify, request

from models.constants import ACTIVE_BOOKING_STATUSES, VALID_BOOKING_TRANSITIONS
from models.schemas import sanitize_photographer, validate_date_str, validate_time_str
from routes.availability import check_slot_availability
from services.auth_service import require_auth, require_role

bookings_bp = Blueprint("bookings", __name__, url_prefix="/api/bookings")


def _enrich_booking(db, booking: dict) -> dict:
    ph = db.get_photographer_by_id(booking.get("photographer_id", ""))
    customer = db.get_user_by_id(booking.get("customer_id", ""))
    review = db.get_review_by_booking(booking["booking_id"])
    return {
        **booking,
        "photographer_name": ph.get("full_name") if ph else booking.get("photographer_name", "Photographer"),
        "photographer_city": ph.get("city") if ph else "",
        "photographer_image": ph.get("profile_image") if ph else "/static/images/avatar-default.svg",
        "customer_name": customer.get("full_name") if customer else booking.get("customer_name", "Customer"),
        "customer_email": customer.get("email") if customer else "",
        "customer_mobile": customer.get("mobile") if customer else "",
        "has_review": review is not None,
        "review": review,
    }


@bookings_bp.route("", methods=["POST"])
@require_role("customer")
def create_booking():
    db = current_app.extensions["db"]
    notifier = current_app.extensions["notifier"]
    data = request.get_json(silent=True) or {}

    photographer_id = (data.get("photographer_id") or "").strip()
    category = (data.get("category") or "").strip()
    event_date = (data.get("event_date") or "").strip()
    event_time = (data.get("event_time") or "").strip()
    location = (data.get("location") or "").strip()
    service_id = (data.get("service_id") or "").strip()
    requirements = (data.get("requirements") or "").strip()

    errors = {}
    if not photographer_id:
        errors["photographer_id"] = "Select a photographer."
    if not category:
        errors["category"] = "Select a photography category."
    ok_date, parsed_date = validate_date_str(event_date)
    if not ok_date or not parsed_date:
        errors["event_date"] = "Valid event date (YYYY-MM-DD) is required."
    elif parsed_date < datetime.now(timezone.utc).date():
        errors["event_date"] = "Event date cannot be in the past."
    if not validate_time_str(event_time):
        errors["event_time"] = "Valid event time (HH:MM) is required."
    if len(location) < 2:
        errors["location"] = "Event location is required."

    if errors:
        return jsonify({"error": "Validation failed", "errors": errors}), 400

    ph = db.get_photographer_by_id(photographer_id)
    if not ph or ph.get("account_status") == "suspended":
        return jsonify({"error": "Photographer not found"}), 404
    if ph.get("verification_status") != "approved":
        return (
            jsonify(
                {
                    "error": "Photographer not verified",
                    "message": "This photographer is still pending verification and cannot accept bookings yet.",
                }
            ),
            400,
        )

    service = db.get_service(photographer_id, service_id) if service_id else None
    if service_id and not service:
        return jsonify({"error": "Selected service package not found"}), 404

    try:
        duration_hours = max(
            1,
            int(service.get("duration_hours", 4))
            if service
            else int(data.get("duration_hours", 4) or 4),
        )
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid duration_hours"}), 400
    price = float(service.get("price", 0)) if service else float(ph.get("starting_price", 0))
    package_title = service.get("title") if service else f"Custom {category} Session"

    available, reason = check_slot_availability(
        db, photographer_id, event_date, event_time, duration_hours
    )
    if not available:
        return (
            jsonify(
                {
                    "error": "Photographer unavailable",
                    "message": reason,
                }
            ),
            409,
        )

    booking = db.create_booking(
        {
            "customer_id": g.current_user["user_id"],
            "customer_name": g.current_user["full_name"],
            "photographer_id": photographer_id,
            "photographer_name": ph["full_name"],
            "category": category,
            "service_id": service_id or None,
            "service_title": package_title,
            "event_date": event_date,
            "event_time": event_time,
            "duration_hours": duration_hours,
            "location": location,
            "requirements": requirements,
            "price": price,
            "status": "Pending",
            "payment_status": "Pending",
        }
    )

    notifier.notify_booking_created(
        booking=booking,
        photographer_user_id=ph["user_id"],
        customer_name=g.current_user["full_name"],
        photographer_name=ph["full_name"],
    )

    return (
        jsonify(
            {
                "message": "Booking request submitted successfully.",
                "booking": _enrich_booking(db, booking),
            }
        ),
        201,
    )


@bookings_bp.route("", methods=["GET"])
@require_auth
def list_bookings():
    db = current_app.extensions["db"]
    role = g.current_user["role"]
    status_filter = (request.args.get("status") or "").strip()

    if role == "customer":
        items = db.list_bookings_by_customer(g.current_user["user_id"])
    elif role == "photographer":
        ph = db.get_photographer_by_user_id(g.current_user["user_id"])
        items = db.list_bookings_by_photographer(ph["photographer_id"]) if ph else []
    else:
        items = db.list_all_bookings()

    if status_filter and status_filter.lower() != "all":
        items = [b for b in items if b.get("status", "").lower() == status_filter.lower()]

    return jsonify({"bookings": [_enrich_booking(db, b) for b in items], "total": len(items)}), 200


@bookings_bp.route("/<booking_id>", methods=["GET"])
@require_auth
def get_booking_detail(booking_id: str):
    db = current_app.extensions["db"]
    booking = db.get_booking(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found"}), 404

    role = g.current_user["role"]
    if role == "customer" and booking["customer_id"] != g.current_user["user_id"]:
        return jsonify({"error": "Forbidden"}), 403
    if role == "photographer":
        ph = db.get_photographer_by_user_id(g.current_user["user_id"])
        if not ph or booking["photographer_id"] != ph["photographer_id"]:
            return jsonify({"error": "Forbidden"}), 403

    ph = db.get_photographer_by_id(booking["photographer_id"])
    return (
        jsonify(
            {
                "booking": _enrich_booking(db, booking),
                "photographer": sanitize_photographer(ph),
            }
        ),
        200,
    )


@bookings_bp.route("/<booking_id>/status", methods=["PATCH"])
@require_auth
def update_booking_status(booking_id: str):
    db = current_app.extensions["db"]
    notifier = current_app.extensions["notifier"]
    booking = db.get_booking(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found"}), 404

    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    note = (data.get("note") or "").strip()

    role = g.current_user["role"]
    ph = db.get_photographer_by_id(booking["photographer_id"])
    if not ph:
        return jsonify({"error": "Photographer record missing"}), 404

    # Authorization checks
    if role == "customer":
        if booking["customer_id"] != g.current_user["user_id"]:
            return jsonify({"error": "Forbidden"}), 403
        if new_status not in ("Confirmed", "Cancelled"):
            return jsonify({"error": "Customers can only confirm or cancel bookings."}), 403
    elif role == "photographer":
        if ph["user_id"] != g.current_user["user_id"]:
            return jsonify({"error": "Forbidden"}), 403
        if new_status not in ("Accepted", "Rejected", "Confirmed", "Completed"):
            return jsonify({"error": "Photographers can only accept, reject, confirm, or complete bookings."}), 403
    elif role != "admin":
        return jsonify({"error": "Forbidden"}), 403

    current_status = booking.get("status", "Pending")
    allowed_next = VALID_BOOKING_TRANSITIONS.get(current_status, set())
    if new_status not in allowed_next:
        return (
            jsonify(
                {
                    "error": "Invalid status transition",
                    "message": f"Cannot transition booking from {current_status} to {new_status}.",
                }
            ),
            400,
        )

    # Double-check overlap if confirming or accepting
    if new_status in ("Accepted", "Confirmed"):
        existing = db.list_bookings_by_photographer(booking["photographer_id"])
        for other in existing:
            if other["booking_id"] == booking_id:
                continue
            if (
                other.get("event_date") == booking.get("event_date")
                and other.get("status") in ACTIVE_BOOKING_STATUSES
                and other.get("event_time") == booking.get("event_time")
            ):
                return (
                    jsonify(
                        {
                            "error": "Conflict detected",
                            "message": "Another active booking already holds this date and time slot.",
                        }
                    ),
                    409,
                )

    updates = {"status": new_status}
    if note:
        updates["status_note"] = note
    if new_status == "Confirmed":
        updates["payment_status"] = "Authorized"
    elif new_status == "Completed":
        updates["payment_status"] = "Paid"
    elif new_status in ("Cancelled", "Rejected"):
        updates["payment_status"] = "Refunded" if booking.get("payment_status") == "Authorized" else "Void"

    updated = db.update_booking(booking_id, updates)
    customer = db.get_user_by_id(booking["customer_id"])
    notifier.notify_booking_status_changed(
        booking=updated,
        new_status=new_status,
        customer_name=customer.get("full_name", "Customer") if customer else "Customer",
        photographer_name=ph.get("full_name", "Photographer"),
        photographer_user_id=ph["user_id"],
    )

    return (
        jsonify(
            {
                "message": f"Booking updated to {new_status}.",
                "booking": _enrich_booking(db, updated),
            }
        ),
        200,
    )
