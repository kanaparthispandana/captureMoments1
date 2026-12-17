"""Authentication and account profile REST endpoints."""

from datetime import datetime, timedelta, timezone
import json
from flask import Blueprint, current_app, g, jsonify, request, session

from models.schemas import (
    normalize_categories,
    sanitize_photographer,
    sanitize_user,
    validate_date_str,
    validate_email,
    validate_password,
    validate_phone,
)
from services.auth_service import (
    generate_auth_token,
    hash_password,
    require_auth,
    verify_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _get_payload() -> dict:
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


@auth_bp.route("/register/customer", methods=["POST"])
def register_customer():
    data = _get_payload()
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    mobile = (data.get("mobile") or data.get("phone") or "").strip()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    city = (data.get("city") or "").strip()
    preferred_category = (data.get("preferred_category") or "Wedding").strip()

    errors = {}
    if len(full_name) < 2:
        errors["full_name"] = "Full name must be at least 2 characters."
    if not validate_email(email):
        errors["email"] = "Please provide a valid email address."
    if not validate_phone(mobile):
        errors["mobile"] = "Please provide a valid mobile number (8-15 digits)."
    pw_ok, pw_err = validate_password(password)
    if not pw_ok:
        errors["password"] = pw_err
    if password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."
    if len(city) < 2:
        errors["city"] = "City is required."

    if errors:
        return jsonify({"error": "Validation failed", "errors": errors}), 400

    db = current_app.extensions["db"]
    if db.get_user_by_email(email):
        return (
            jsonify(
                {
                    "error": "Duplicate email",
                    "message": "An account with this email already exists.",
                    "errors": {"email": "This email is already registered."},
                }
            ),
            409,
        )

    user = db.create_user(
        {
            "full_name": full_name,
            "email": email,
            "mobile": mobile,
            "password_hash": hash_password(password),
            "city": city,
            "preferred_category": preferred_category,
            "role": "customer",
            "status": "active",
        }
    )

    token = generate_auth_token(user)
    session["auth_token"] = token
    return (
        jsonify(
            {
                "message": "Customer registration successful.",
                "token": token,
                "user": sanitize_user(user),
            }
        ),
        201,
    )


@auth_bp.route("/register/photographer", methods=["POST"])
def register_photographer():
    data = _get_payload()
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or data.get("mobile") or "").strip()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or password
    city = (data.get("city") or "").strip()
    description = (data.get("description") or "").strip()

    raw_categories = data.get("categories")
    if isinstance(raw_categories, str):
        try:
            decoded = json.loads(raw_categories)
            if isinstance(decoded, list):
                raw_categories = decoded
        except json.JSONDecodeError:
            pass
    categories = normalize_categories(raw_categories)

    errors = {}
    if len(full_name) < 2:
        errors["full_name"] = "Full name must be at least 2 characters."
    if not validate_email(email):
        errors["email"] = "Please provide a valid email address."
    if not validate_phone(phone):
        errors["phone"] = "Please provide a valid phone number."
    pw_ok, pw_err = validate_password(password)
    if not pw_ok:
        errors["password"] = pw_err
    if password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."
    if len(city) < 2:
        errors["city"] = "City is required."
    if not categories:
        errors["categories"] = "Select at least one photography category."

    try:
        experience_years = int(data.get("experience_years") or data.get("experience") or 0)
        if experience_years < 0 or experience_years > 60:
            errors["experience_years"] = "Experience must be between 0 and 60 years."
    except (TypeError, ValueError):
        experience_years = 0
        errors["experience_years"] = "Experience must be a valid number."

    try:
        starting_price = float(data.get("starting_price") or data.get("pricing") or 0)
        if starting_price <= 0:
            errors["starting_price"] = "Starting price must be greater than 0."
    except (TypeError, ValueError):
        starting_price = 0.0
        errors["starting_price"] = "Starting price must be a valid amount."

    if len(description) < 20:
        errors["description"] = "Description must be at least 20 characters."

    if errors:
        return jsonify({"error": "Validation failed", "errors": errors}), 400

    db = current_app.extensions["db"]
    if db.get_user_by_email(email):
        return (
            jsonify(
                {
                    "error": "Duplicate email",
                    "message": "An account with this email already exists.",
                    "errors": {"email": "This email is already registered."},
                }
            ),
            409,
        )

    media = current_app.extensions["media"]
    profile_image_url = (data.get("profile_image_url") or "").strip() or "/static/images/avatar-default.svg"
    if "profile_image" in request.files and request.files["profile_image"].filename:
        try:
            uploaded = media.upload_image(request.files["profile_image"], folder="profiles")
            profile_image_url = uploaded["url"]
        except (ValueError, RuntimeError) as exc:
            return jsonify({"error": "Invalid profile image", "message": str(exc)}), 400

    portfolio_items = []
    if "portfolio_images" in request.files:
        for idx, file_item in enumerate(request.files.getlist("portfolio_images")):
            if file_item and file_item.filename:
                try:
                    up = media.upload_image(file_item, folder="portfolio")
                    portfolio_items.append(
                        {
                            "id": f"pf_{idx + 1}",
                            "url": up["url"],
                            "title": f"{categories[0]} Showcase",
                            "category": categories[0],
                        }
                    )
                except (ValueError, RuntimeError) as exc:
                    return jsonify({"error": "Invalid portfolio image", "message": str(exc)}), 400

    if not portfolio_items and data.get("portfolio_urls"):
        raw_urls = data.get("portfolio_urls")
        if isinstance(raw_urls, str):
            raw_urls = [u.strip() for u in raw_urls.split(",") if u.strip()]
        if isinstance(raw_urls, list):
            for idx, u in enumerate(raw_urls[:8]):
                portfolio_items.append(
                    {
                        "id": f"pf_{idx + 1}",
                        "url": u,
                        "title": f"{categories[0]} Highlight",
                        "category": categories[0],
                    }
                )

    settings = db.get_system_settings()
    verification_status = (
        "approved" if settings.get("auto_approve_photographers") else "pending"
    )

    styles_raw = data.get("styles") or ["Candid", "Editorial"]
    if isinstance(styles_raw, str):
        styles_raw = [s.strip() for s in styles_raw.split(",") if s.strip()]

    user = db.create_user(
        {
            "full_name": full_name,
            "email": email,
            "mobile": phone,
            "password_hash": hash_password(password),
            "city": city,
            "role": "photographer",
            "status": "active",
        }
    )

    photographer = db.create_photographer(
        {
            "user_id": user["user_id"],
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "city": city,
            "experience_years": experience_years,
            "categories": categories,
            "styles": styles_raw,
            "starting_price": starting_price,
            "description": description,
            "portfolio": portfolio_items,
            "profile_image": profile_image_url,
            "indoor_outdoor": (data.get("indoor_outdoor") or "Both").strip(),
            "verification_status": verification_status,
            "account_status": "active",
        }
    )
    user = db.update_user(user["user_id"], {"photographer_id": photographer["photographer_id"]})

    # Seed initial service package
    db.create_service(
        {
            "photographer_id": photographer["photographer_id"],
            "title": f"Essential {categories[0]} Package",
            "category": categories[0],
            "price": starting_price,
            "duration_hours": 4,
            "deliverables": "Edited high-resolution gallery & online delivery",
            "description": f"Starter {categories[0]} session with {full_name}.",
        }
    )

    # Parse optional availability dates or set next 5 weekends/days as open
    avail_raw = data.get("availability_dates") or data.get("availability")
    added_dates = []
    if avail_raw:
        if isinstance(avail_raw, str):
            candidates = [d.strip() for d in avail_raw.split(",") if d.strip()]
        elif isinstance(avail_raw, list):
            candidates = [str(d).strip() for d in avail_raw]
        else:
            candidates = []
        for d in candidates[:30]:
            ok, _ = validate_date_str(d)
            if ok:
                db.set_availability(photographer["photographer_id"], d, "available", "Initial availability")
                added_dates.append(d)
    if not added_dates:
        base = datetime.now(timezone.utc).date()
        for offset in (2, 4, 6, 9, 12, 15):
            d_str = (base + timedelta(days=offset)).isoformat()
            db.set_availability(photographer["photographer_id"], d_str, "available", "Open slot")

    token = generate_auth_token(user)
    session["auth_token"] = token
    return (
        jsonify(
            {
                "message": (
                    "Photographer registered successfully. Your profile is pending admin verification."
                    if verification_status == "pending"
                    else "Photographer registered and approved."
                ),
                "token": token,
                "user": sanitize_user(user),
                "photographer": sanitize_photographer(photographer, include_private=True),
            }
        ),
        201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    data = _get_payload()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    expected_role = (data.get("role") or "").strip().lower()

    if not email or not password:
        return (
            jsonify({"error": "Missing credentials", "message": "Email and password are required."}),
            400,
        )

    db = current_app.extensions["db"]
    user = db.get_user_by_email(email)
    if not user or not verify_password(password, user.get("password_hash", "")):
        return (
            jsonify({"error": "Invalid credentials", "message": "Invalid email or password."}),
            401,
        )

    if user.get("status") == "suspended":
        return (
            jsonify(
                {
                    "error": "Account suspended",
                    "message": "Your account has been suspended. Contact support.",
                }
            ),
            403,
        )

    if expected_role and user.get("role") != expected_role:
        return (
            jsonify(
                {
                    "error": "Role mismatch",
                    "message": f"This login is for {expected_role} accounts.",
                }
            ),
            403,
        )

    token = generate_auth_token(user)
    session["auth_token"] = token
    resp = {
        "message": "Login successful.",
        "token": token,
        "user": sanitize_user(user),
    }
    if user.get("role") == "photographer":
        ph = db.get_photographer_by_user_id(user["user_id"])
        resp["photographer"] = sanitize_photographer(ph, include_private=True)
    return jsonify(resp), 200


@auth_bp.route("/admin/login", methods=["POST"])
def admin_login():
    data = _get_payload()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Missing credentials", "message": "Email and password are required."}), 400

    db = current_app.extensions["db"]
    user = db.get_user_by_email(email)
    if not user or not verify_password(password, user.get("password_hash", "")):
        return jsonify({"error": "Invalid credentials", "message": "Invalid admin credentials."}), 401

    if user.get("role") != "admin":
        return jsonify({"error": "Forbidden", "message": "Admin privileges required."}), 403

    token = generate_auth_token(user)
    session["auth_token"] = token
    return jsonify({"message": "Admin authenticated.", "token": token, "user": sanitize_user(user)}), 200


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
@require_auth
def get_me():
    db = current_app.extensions["db"]
    resp = {"user": g.safe_user}
    if g.current_user.get("role") == "photographer":
        ph = db.get_photographer_by_user_id(g.current_user["user_id"])
        resp["photographer"] = sanitize_photographer(ph, include_private=True)
    return jsonify(resp), 200


@auth_bp.route("/me", methods=["PUT"])
@require_auth
def update_me():
    data = _get_payload()
    updates = {}
    if "full_name" in data and len(data["full_name"].strip()) >= 2:
        updates["full_name"] = data["full_name"].strip()
    if "mobile" in data:
        if not validate_phone(data["mobile"]):
            return jsonify({"error": "Invalid mobile number"}), 400
        updates["mobile"] = data["mobile"].strip()
    if "city" in data:
        updates["city"] = data["city"].strip()
    if "preferred_category" in data:
        updates["preferred_category"] = data["preferred_category"].strip()

    db = current_app.extensions["db"]
    updated = db.update_user(g.current_user["user_id"], updates)
    return jsonify({"message": "Profile updated.", "user": sanitize_user(updated)}), 200
