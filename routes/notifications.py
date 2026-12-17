"""User notifications REST endpoints."""

from flask import Blueprint, current_app, g, jsonify

from services.auth_service import require_auth

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.route("", methods=["GET"])
@require_auth
def get_notifications():
    db = current_app.extensions["db"]
    items = db.list_notifications_by_user(g.current_user["user_id"])
    unread_count = sum(1 for n in items if not n.get("read"))
    return jsonify({"notifications": items, "unread_count": unread_count}), 200


@notifications_bp.route("/<notification_id>/read", methods=["PATCH"])
@require_auth
def mark_read(notification_id: str):
    db = current_app.extensions["db"]
    updated = db.mark_notification_read(g.current_user["user_id"], notification_id)
    if not updated:
        return jsonify({"error": "Notification not found"}), 404
    return jsonify({"message": "Marked as read.", "notification": updated}), 200


@notifications_bp.route("/read-all", methods=["POST"])
@require_auth
def mark_all_read():
    db = current_app.extensions["db"]
    count = db.mark_all_notifications_read(g.current_user["user_id"])
    return jsonify({"message": f"Marked {count} notifications as read.", "updated": count}), 200
