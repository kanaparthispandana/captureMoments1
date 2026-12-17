"""Domain constants for CaptureMoments."""

PHOTOGRAPHY_CATEGORIES = [
    "Wedding",
    "Pre-Wedding",
    "Birthday",
    "Baby Photography",
    "Maternity",
    "Fashion",
    "Portrait",
    "Product Photography",
    "Event Photography",
    "Travel Photography",
    "Graduation",
    "Corporate Events",
    "Other",
]

PHOTOGRAPHY_STYLES = [
    "Candid",
    "Editorial",
    "Traditional",
    "Documentary",
    "Fine Art",
    "Cinematic",
    "Minimalist",
    "Lifestyle",
    "Studio Glamour",
]

USER_ROLES = ("customer", "photographer", "admin")

ACCOUNT_STATUSES = ("active", "suspended")

VERIFICATION_STATUSES = ("pending", "approved", "rejected")

BOOKING_STATUSES = (
    "Pending",
    "Accepted",
    "Rejected",
    "Confirmed",
    "Completed",
    "Cancelled",
)

ACTIVE_BOOKING_STATUSES = ("Pending", "Accepted", "Confirmed")

AVAILABILITY_STATUSES = ("available", "blocked")

VALID_BOOKING_TRANSITIONS = {
    "Pending": {"Accepted", "Rejected", "Confirmed", "Cancelled"},
    "Accepted": {"Confirmed", "Cancelled", "Rejected"},
    "Confirmed": {"Completed", "Cancelled"},
    "Rejected": set(),
    "Completed": set(),
    "Cancelled": set(),
}

DEFAULT_SYSTEM_SETTINGS = {
    "platform_name": "CaptureMoments",
    "support_email": "concierge@capturemoments.ai",
    "support_phone": "+91 80 4123 9800",
    "default_currency": "INR",
    "currency_symbol": "₹",
    "platform_commission_pct": 10,
    "auto_approve_photographers": False,
    "ai_recommendations_enabled": True,
    "sns_notifications_enabled": True,
    "maintenance_mode": False,
    "categories": PHOTOGRAPHY_CATEGORIES,
}
