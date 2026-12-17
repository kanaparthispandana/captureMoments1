"""Validation helpers and safe serializers for CaptureMoments entities."""

from datetime import datetime, date
import re
from typing import Any, Dict, List, Optional, Tuple

from models.constants import PHOTOGRAPHY_CATEGORIES

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9\s\-]{8,16}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def validate_email(email: str) -> bool:
    return bool(email and EMAIL_RE.match(email.strip()))


def validate_phone(phone: str) -> bool:
    if not phone:
        return False
    digits = re.sub(r"\D", "", phone)
    return 8 <= len(digits) <= 15 and bool(PHONE_RE.match(phone.strip()))


def validate_password(password: str) -> Tuple[bool, Optional[str]]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password):
        return False, "Password must include at least one letter."
    if not any(ch.isdigit() for ch in password):
        return False, "Password must include at least one number."
    return True, None


def validate_date_str(date_str: str) -> Tuple[bool, Optional[date]]:
    if not date_str or not DATE_RE.match(date_str.strip()):
        return False, None
    try:
        parsed = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
        return True, parsed
    except ValueError:
        return False, None


def validate_time_str(time_str: str) -> bool:
    return bool(time_str and TIME_RE.match(time_str.strip()))


def normalize_categories(categories: Any) -> List[str]:
    if isinstance(categories, str):
        raw = [c.strip() for c in categories.split(",") if c.strip()]
    elif isinstance(categories, list):
        raw = [str(c).strip() for c in categories if str(c).strip()]
    else:
        raw = []
    valid = []
    allowed_map = {c.lower(): c for c in PHOTOGRAPHY_CATEGORIES}
    for item in raw:
        canonical = allowed_map.get(item.lower())
        if canonical and canonical not in valid:
            valid.append(canonical)
        elif item in PHOTOGRAPHY_CATEGORIES and item not in valid:
            valid.append(item)
    return valid


def sanitize_user(user: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Strip sensitive fields before returning user objects in API responses."""
    if not user:
        return None
    return {
        "user_id": user.get("user_id"),
        "full_name": user.get("full_name"),
        "email": user.get("email"),
        "mobile": user.get("mobile"),
        "city": user.get("city", ""),
        "preferred_category": user.get("preferred_category", ""),
        "role": user.get("role"),
        "status": user.get("status", "active"),
        "photographer_id": user.get("photographer_id"),
        "created_at": user.get("created_at"),
        "updated_at": user.get("updated_at"),
    }


def sanitize_photographer(
    photographer: Optional[Dict[str, Any]],
    include_private: bool = False,
) -> Optional[Dict[str, Any]]:
    """Return a clean photographer profile dictionary."""
    if not photographer:
        return None
    data = {
        "photographer_id": photographer.get("photographer_id"),
        "user_id": photographer.get("user_id"),
        "full_name": photographer.get("full_name"),
        "city": photographer.get("city", ""),
        "experience_years": int(photographer.get("experience_years", 0) or 0),
        "categories": photographer.get("categories", []),
        "styles": photographer.get("styles", ["Candid"]),
        "starting_price": float(photographer.get("starting_price", 0) or 0),
        "description": photographer.get("description", ""),
        "portfolio": photographer.get("portfolio", []),
        "profile_image": photographer.get(
            "profile_image", "/static/images/avatar-default.svg"
        ),
        "indoor_outdoor": photographer.get("indoor_outdoor", "Both"),
        "verification_status": photographer.get("verification_status", "pending"),
        "account_status": photographer.get("account_status", "active"),
        "rating": round(float(photographer.get("rating", 0) or 0), 2),
        "review_count": int(photographer.get("review_count", 0) or 0),
        "featured": bool(photographer.get("featured", False)),
        "created_at": photographer.get("created_at"),
    }
    if include_private:
        data["email"] = photographer.get("email", "")
        data["phone"] = photographer.get("phone", "")
        data["rejection_reason"] = photographer.get("rejection_reason", "")
    return data
