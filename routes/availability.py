"""Photographer availability calendar & conflict-check REST endpoints."""

from flask import Blueprint, current_app, g, jsonify, request

from models.constants import ACTIVE_BOOKING_STATUSES, AVAILABILITY_STATUSES
from models.schemas import validate_date_str, validate_time_str
from services.auth_service import require_role

availability_bp = Blueprint("availability", __name__, url_prefix="/api/availability")


def _time_to_minutes(time_str: str) -> int:
    hh, mm = time_str.split(":")
    return int(hh) * 60 + int(mm)


def check_slot_availability(
    db, photographer_id: str, event_date: str, event_time: str = "10:00", duration_hours: int = 4
):
    """Verify date validity, photographer calendar status, and overlapping active bookings."""
    ok, parsed_date = validate_date_str(event_date)
    if not ok or not parsed_date:
        return False, "Invalid event date format. Expected YYYY-MM-DD."

    if event_time and not validate_time_str(event_time):
        return False, "Invalid event time format. Expected HH:MM (24-hour)."

    slot = db.get_availability(photographer_id, event_date)
    if slot and slot.get("status") == "blocked":
        reason = slot.get("note") or "Date is blocked by photographer."
        return False, f"Photographer unavailable on {event_date}: {reason}"

    all_slots = db.list_availability(photographer_id)
    has_explicit_open = any(s.get("status") == "available" for s in all_slots)
    if has_explicit_open and (not slot or slot.get("status") != "available"):
        return False, f"{event_date} is not marked as available on the photographer's calendar."

    # Check overlapping confirmed/active bookings
    bookings = db.list_bookings_by_photographer(photographer_id)
    req_start = _time_to_minutes(event_time or "10:00")
    req_end = req_start + max(1, int(duration_hours)) * 60

    for b in bookings:
        if b.get("event_date") != event_date:
            continue
        if b.get("status") not in ACTIVE_BOOKING_STATUSES:
            continue
        b_time = b.get("event_time") or "10:00"
        if not validate_time_str(b_time):
            return False, f"Photographer already has an active booking on {event_date}."
        b_start = _time_to_minutes(b_time)
        b_end = b_start + max(1, int(b.get("duration_hours", 4))) * 60
        if req_start < b_end and b_start < req_end:
            return (
                False,
                f"Time slot conflicts with an existing {b.get('status')} booking ({b_time}) on {event_date}.",
            )

    return True, "Slot is available."


@availability_bp.route("/<photographer_id>", methods=["GET"])
def get_photographer_calendar(photographer_id: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_id(photographer_id)
    if not ph:
        return jsonify({"error": "Photographer not found"}), 404

    slots = db.list_availability(photographer_id)
    bookings = db.list_bookings_by_photographer(photographer_id)
    booked_slots = [
        {
            "date": b.get("event_date"),
            "time": b.get("event_time"),
            "duration_hours": b.get("duration_hours", 4),
            "status": b.get("status"),
        }
        for b in bookings
        if b.get("status") in ACTIVE_BOOKING_STATUSES
    ]
    return (
        jsonify(
            {
                "photographer_id": photographer_id,
                "calendar": slots,
                "booked_slots": booked_slots,
            }
        ),
        200,
    )


@availability_bp.route("/<photographer_id>/check", methods=["GET"])
def check_availability_endpoint(photographer_id: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_id(photographer_id)
    if not ph:
        return jsonify({"error": "Photographer not found"}), 404

    event_date = (request.args.get("date") or "").strip()
    event_time = (request.args.get("time") or "10:00").strip()
    try:
        duration = max(1, int(request.args.get("duration_hours") or 4))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid duration_hours parameter"}), 400
    available, reason = check_slot_availability(db, photographer_id, event_date, event_time, duration)
    return jsonify({"available": available, "reason": reason, "date": event_date, "time": event_time}), 200


@availability_bp.route("/me", methods=["GET", "POST"])
@require_role("photographer")
def manage_my_availability():
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404

    if request.method == "GET":
        return jsonify({"calendar": db.list_availability(ph["photographer_id"])}), 200

    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "available").strip().lower()
    note = (data.get("note") or "").strip()
    if status not in AVAILABILITY_STATUSES:
        return jsonify({"error": "Status must be 'available' or 'blocked'"}), 400

    dates = data.get("dates")
    if not dates and data.get("date"):
        dates = [data["date"]]
    if not isinstance(dates, list) or not dates:
        return jsonify({"error": "Provide 'date' or non-empty 'dates' list"}), 400

    updated = []
    for d in dates:
        ok, _ = validate_date_str(str(d))
        if not ok:
            return jsonify({"error": f"Invalid date '{d}'. Expected YYYY-MM-DD."}), 400
        updated.append(db.set_availability(ph["photographer_id"], str(d).strip(), status, note))

    return jsonify({"message": "Availability updated.", "updated": updated}), 200


@availability_bp.route("/me/<date_str>", methods=["DELETE"])
@require_role("photographer")
def delete_my_availability_date(date_str: str):
    db = current_app.extensions["db"]
    ph = db.get_photographer_by_user_id(g.current_user["user_id"])
    if not ph:
        return jsonify({"error": "Photographer profile not found"}), 404
    ok = db.delete_availability(ph["photographer_id"], date_str)
    if not ok:
        return jsonify({"error": "Date entry not found"}), 404
    return jsonify({"message": f"Removed availability entry for {date_str}."}), 200
