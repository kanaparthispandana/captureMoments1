"""Route blueprint exports."""

from routes.admin import admin_bp
from routes.ai import ai_bp
from routes.auth import auth_bp
from routes.availability import availability_bp
from routes.bookings import bookings_bp
from routes.notifications import notifications_bp
from routes.pages import pages_bp
from routes.photographers import photographers_bp
from routes.reviews import reviews_bp

ALL_BLUEPRINTS = [
    pages_bp,
    auth_bp,
    photographers_bp,
    ai_bp,
    availability_bp,
    bookings_bp,
    reviews_bp,
    notifications_bp,
    admin_bp,
]
