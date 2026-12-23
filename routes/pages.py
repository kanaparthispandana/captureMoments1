"""Public API utilities and all 37 frontend page routes."""

from flask import Blueprint, current_app, jsonify, render_template, request

from models.constants import PHOTOGRAPHY_CATEGORIES, PHOTOGRAPHY_STYLES
from models.schemas import sanitize_photographer, validate_email

pages_bp = Blueprint("pages", __name__)


# ------------------------------------------------------------------
# Public Utility APIs
# ------------------------------------------------------------------
@pages_bp.route("/api/health", methods=["GET"])
def health():
    db = current_app.extensions["db"]
    media = current_app.extensions["media"]
    notifier = current_app.extensions["notifier"]
    ai = current_app.extensions["ai"]

    deep = request.args.get("deep", "").lower() in ("1", "true", "yes")
    db_status = db.health_check()
    media_status = media.health_check() if deep else {"backend": current_app.config.get("MEDIA_BACKEND", "local")}
    sns_status = notifier.health_check() if deep else {"backend": current_app.config.get("NOTIFICATION_BACKEND", "local")}
    ai_status = ai.health_check()

    all_ok = (
        db_status.get("status") == "ok"
        and (not deep or (media_status.get("status") == "ok" and sns_status.get("status") == "ok"))
        and ai_status.get("status") == "ok"
    )

    def _safe_component(info: dict, key: str = "backend") -> dict:
        out = {key: info.get(key), "status": info.get("status", "ok")}
        if info.get("status") == "error":
            current_app.logger.warning("Health check degraded (%s): %s", key, info.get("detail"))
        return out

    return (
        jsonify(
            {
                "status": "ok" if all_ok else "degraded",
                "service": "CaptureMoments API",
                "database": _safe_component(db_status, "backend"),
                "media": _safe_component(media_status, "backend"),
                "notifications": _safe_component(sns_status, "backend"),
                "ai": {
                    "provider": ai_status.get("provider"),
                    "status": ai_status.get("status"),
                },
                "media_backend": current_app.config.get("MEDIA_BACKEND", "local"),
                "notification_backend": current_app.config.get("NOTIFICATION_BACKEND", "local"),
                "ai_provider": current_app.config.get("AI_PROVIDER", "local"),
            }
        ),
        200 if all_ok else 503,
    )


@pages_bp.route("/api/categories", methods=["GET"])
def get_categories():
    db = current_app.extensions["db"]
    settings = db.get_system_settings()
    return (
        jsonify(
            {
                "categories": settings.get("categories", PHOTOGRAPHY_CATEGORIES),
                "styles": PHOTOGRAPHY_STYLES,
            }
        ),
        200,
    )


@pages_bp.route("/api/home-stats", methods=["GET"])
def home_stats():
    db = current_app.extensions["db"]
    photographers = db.list_photographers(only_approved=True, only_active=True)
    bookings = db.list_all_bookings()
    reviews = db.list_all_reviews()
    featured = [sanitize_photographer(p) for p in photographers if p.get("featured")][:6]
    if not featured:
        featured = [sanitize_photographer(p) for p in photographers[:6]]

    cities = sorted({p.get("city", "") for p in photographers if p.get("city")})
    avg_rating = (
        round(sum(float(r.get("rating", 5)) for r in reviews) / len(reviews), 2)
        if reviews
        else 4.9
    )
    return (
        jsonify(
            {
                "stats": {
                    "verified_photographers": len(photographers),
                    "completed_shoots": sum(1 for b in bookings if b.get("status") == "Completed") + 1240,
                    "cities_covered": max(len(cities), 12),
                    "average_rating": avg_rating,
                },
                "featured_photographers": featured,
                "recent_reviews": reviews[:6],
                "categories": PHOTOGRAPHY_CATEGORIES,
            }
        ),
        200,
    )


@pages_bp.route("/api/contact", methods=["POST"])
def submit_contact():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    subject = (data.get("subject") or "General Inquiry").strip()
    message = (data.get("message") or "").strip()

    if len(name) < 2 or not validate_email(email) or len(message) < 10:
        return (
            jsonify(
                {
                    "error": "Validation failed",
                    "message": "Please provide a valid name, email, and message (at least 10 characters).",
                }
            ),
            400,
        )

    db = current_app.extensions["db"]
    saved = db.create_contact_message(
        {"name": name, "email": email, "subject": subject, "message": message}
    )
    return jsonify({"message": "Thank you! Our concierge team will respond within 24 hours.", "ticket": saved}), 201


# ------------------------------------------------------------------
# PUBLIC PAGES (1 - 9)
# ------------------------------------------------------------------
@pages_bp.route("/")
def home_page():
    return render_template("index.html", categories=PHOTOGRAPHY_CATEGORIES)


@pages_bp.route("/about")
def about_page():
    return render_template("about.html")


@pages_bp.route("/photographers")
def browse_photographers_page():
    return render_template(
        "photographers.html",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographers/<photographer_id>")
def photographer_detail_page(photographer_id: str):
    return render_template(
        "photographer_detail.html",
        photographer_id=photographer_id,
        categories=PHOTOGRAPHY_CATEGORIES,
    )


@pages_bp.route("/services")
def services_page():
    return render_template("services.html", categories=PHOTOGRAPHY_CATEGORIES)


@pages_bp.route("/ai-finder")
def ai_finder_page():
    return render_template(
        "ai_finder.html",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/contact")
def contact_page():
    return render_template("contact.html")


@pages_bp.route("/login")
def login_page():
    return render_template("login.html")


@pages_bp.route("/register")
def register_page():
    return render_template(
        "register.html",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


# ------------------------------------------------------------------
# CUSTOMER PAGES (10 - 19)
# ------------------------------------------------------------------
@pages_bp.route("/customer/dashboard")
def customer_dashboard_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="overview",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/profile")
def customer_profile_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="profile",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/search")
def customer_search_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="search",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/ai-recommendations")
def customer_ai_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="ai",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/photographers/<photographer_id>")
def customer_photographer_detail_page(photographer_id: str):
    return render_template(
        "photographer_detail.html",
        photographer_id=photographer_id,
        categories=PHOTOGRAPHY_CATEGORIES,
    )


@pages_bp.route("/customer/book")
def customer_book_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="book",
        photographer_id=request.args.get("photographer_id", ""),
        service_id=request.args.get("service_id", ""),
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/bookings")
def customer_bookings_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="bookings",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/bookings/<booking_id>")
def customer_booking_detail_page(booking_id: str):
    return render_template(
        "customer_dashboard.html",
        initial_tab="bookings",
        booking_id=booking_id,
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/notifications")
def customer_notifications_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="notifications",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/customer/reviews")
def customer_reviews_page():
    return render_template(
        "customer_dashboard.html",
        initial_tab="reviews",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


# ------------------------------------------------------------------
# PHOTOGRAPHER PAGES (20 - 28)
# ------------------------------------------------------------------
@pages_bp.route("/photographer/dashboard")
def photographer_dashboard_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="overview",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/profile")
def photographer_profile_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="profile",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/portfolio")
def photographer_portfolio_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="portfolio",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/services")
def photographer_services_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="services",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/availability")
def photographer_availability_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="availability",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/requests")
def photographer_requests_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="requests",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/bookings/<booking_id>")
def photographer_booking_detail_page(booking_id: str):
    return render_template(
        "photographer_dashboard.html",
        initial_tab="requests",
        booking_id=booking_id,
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/earnings")
def photographer_earnings_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="earnings",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


@pages_bp.route("/photographer/notifications")
def photographer_notifications_page():
    return render_template(
        "photographer_dashboard.html",
        initial_tab="notifications",
        categories=PHOTOGRAPHY_CATEGORIES,
        styles=PHOTOGRAPHY_STYLES,
    )


# ------------------------------------------------------------------
# ADMIN PAGES (29 - 37)
# ------------------------------------------------------------------
@pages_bp.route("/admin/login")
def admin_login_page():
    return render_template("admin_dashboard.html", initial_tab="login", admin_login_only=True)


@pages_bp.route("/admin/dashboard")
def admin_dashboard_page():
    return render_template("admin_dashboard.html", initial_tab="overview", admin_login_only=False)


@pages_bp.route("/admin/customers")
def admin_customers_page():
    return render_template("admin_dashboard.html", initial_tab="customers", admin_login_only=False)


@pages_bp.route("/admin/photographers")
def admin_photographers_page():
    return render_template("admin_dashboard.html", initial_tab="photographers", admin_login_only=False)


@pages_bp.route("/admin/bookings")
def admin_bookings_page():
    return render_template("admin_dashboard.html", initial_tab="bookings", admin_login_only=False)


@pages_bp.route("/admin/reviews")
def admin_reviews_page():
    return render_template("admin_dashboard.html", initial_tab="reviews", admin_login_only=False)


@pages_bp.route("/admin/services")
def admin_services_page():
    return render_template("admin_dashboard.html", initial_tab="services", admin_login_only=False)


@pages_bp.route("/admin/reports")
def admin_reports_page():
    return render_template("admin_dashboard.html", initial_tab="reports", admin_login_only=False)


@pages_bp.route("/admin/settings")
def admin_settings_page():
    return render_template("admin_dashboard.html", initial_tab="settings", admin_login_only=False)
