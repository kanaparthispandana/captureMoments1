"""Authentication, password hashing, token management, and RBAC decorators."""

from functools import wraps
from typing import Any, Callable, Dict, Optional

from flask import current_app, g, jsonify, request, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from models.schemas import sanitize_user


def hash_password(password: str) -> str:
    """Hash a password securely using PBKDF2-SHA256."""
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    if not password or not password_hash:
        return False
    return check_password_hash(password_hash, password)


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"], salt="capturemoments-auth-v1"
    )


def generate_auth_token(user: Dict[str, Any]) -> str:
    """Create a signed expiring auth token containing user id and role."""
    payload = {
        "user_id": user["user_id"],
        "role": user["role"],
        "email": user["email"],
    }
    return _serializer().dumps(payload)


def verify_auth_token(token: str) -> Optional[Dict[str, Any]]:
    """Validate and decode a signed auth token."""
    if not token:
        return None
    max_age = int(current_app.config.get("TOKEN_EXPIRY_SECONDS", 86400))
    try:
        return _serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


def extract_token_from_request() -> Optional[str]:
    """Read Bearer token from Authorization header or Flask session cookie."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    return session.get("auth_token")


def resolve_current_user() -> Optional[Dict[str, Any]]:
    """Load the active user record from the request token or session."""
    if hasattr(g, "_cached_user"):
        return g._cached_user
    token = extract_token_from_request()
    payload = verify_auth_token(token) if token else None
    if not payload:
        g._cached_user = None
        return None
    db = current_app.extensions["db"]
    user = db.get_user_by_id(payload.get("user_id", ""))
    if not user or user.get("status") == "suspended":
        g._cached_user = None
        return None
    g._cached_user = user
    return user


def require_auth(fn: Callable) -> Callable:
    """Protect an API endpoint so only authenticated active users may access it."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = resolve_current_user()
        if not user:
            return (
                jsonify(
                    {
                        "error": "Authentication required",
                        "message": "Please log in to continue.",
                    }
                ),
                401,
            )
        g.current_user = user
        g.safe_user = sanitize_user(user)
        return fn(*args, **kwargs)

    return wrapper


def require_role(*roles: str) -> Callable:
    """Protect an API endpoint so only users with one of the specified roles may access it."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = resolve_current_user()
            if not user:
                return (
                    jsonify(
                        {
                            "error": "Authentication required",
                            "message": "Please log in to continue.",
                        }
                    ),
                    401,
                )
            if user.get("role") not in roles:
                return (
                    jsonify(
                        {
                            "error": "Forbidden",
                            "message": f"Access restricted to {', '.join(roles)} accounts.",
                        }
                    ),
                    403,
                )
            g.current_user = user
            g.safe_user = sanitize_user(user)
            return fn(*args, **kwargs)

        return wrapper

    return decorator
