"""Safe demo data seeder for CaptureMoments (separated from production runs via AUTO_SEED_DEMO / CLI)."""

from datetime import datetime, timedelta, timezone
from services.auth_service import hash_password


def _rel_date(days: int) -> str:
    return (datetime.now(timezone.utc).date() + timedelta(days=days)).isoformat()


def ensure_admin_user(app) -> bool:
    """Create the initial Admin user if missing (safe for production and demo)."""
    db = app.extensions["db"]
    admin_email = app.config.get("DEFAULT_ADMIN_EMAIL", "admin@capturemoments.ai")
    if not db.get_user_by_email(admin_email):
        db.create_user(
            {
                "user_id": "usr_admin_01",
                "full_name": "CaptureMoments Admin",
                "email": admin_email,
                "mobile": "+91 80 4123 9800",
                "password_hash": hash_password(
                    app.config.get("DEFAULT_ADMIN_PASSWORD", "Admin@Capture2026!")
                ),
                "city": "Bengaluru",
                "role": "admin",
                "status": "active",
                "is_demo": False,
            }
        )
        return True
    return False


def seed_demo_data(app, force: bool = False) -> bool:
    """Populate realistic sample users, photographers, services, availability, bookings, and reviews."""
    db = app.extensions["db"]
    ai = app.extensions["ai"]

    # Always ensure an Admin account exists if none present
    ensure_admin_user(app)

    existing_photographers = db.list_photographers()
    if existing_photographers and not force:
        return False

    # Demo Customers
    demo_customers = [
        {
            "user_id": "usr_cust_ananya",
            "full_name": "Ananya Sharma",
            "email": "ananya@demo.capturemoments.ai",
            "mobile": "+91 98450 11223",
            "city": "Bengaluru",
            "preferred_category": "Wedding",
        },
        {
            "user_id": "usr_cust_rohan",
            "full_name": "Rohan Verma",
            "email": "rohan@demo.capturemoments.ai",
            "mobile": "+91 98201 44556",
            "city": "Mumbai",
            "preferred_category": "Corporate Events",
        },
        {
            "user_id": "usr_cust_meera",
            "full_name": "Meera Nair",
            "email": "meera@demo.capturemoments.ai",
            "mobile": "+91 98400 77889",
            "city": "Chennai",
            "preferred_category": "Baby Photography",
        },
    ]

    for c in demo_customers:
        if not db.get_user_by_email(c["email"]):
            db.create_user(
                {
                    **c,
                    "password_hash": hash_password("Customer@123"),
                    "role": "customer",
                    "status": "active",
                    "is_demo": True,
                }
            )

    # Demo Photographers (6 approved + 1 pending verification)
    demo_photographers = [
        {
            "user_id": "usr_ph_aarav",
            "photographer_id": "ph_aarav_mehta",
            "full_name": "Aarav Mehta",
            "email": "aarav@studio.capturemoments.ai",
            "phone": "+91 99001 23456",
            "city": "Bengaluru",
            "experience_years": 9,
            "categories": ["Wedding", "Pre-Wedding", "Event Photography"],
            "styles": ["Candid", "Cinematic", "Editorial"],
            "starting_price": 32000,
            "indoor_outdoor": "Both",
            "featured": True,
            "verification_status": "approved",
            "profile_image": "/static/images/ph-aarav.svg",
            "description": (
                "Award-winning candid wedding and destination pre-wedding filmmaker based in Bengaluru. "
                "Known for warm natural-light storytelling, intimate rituals, and cinematic editorial portraits."
            ),
            "portfolio": [
                {"id": "pf_a1", "url": "/static/images/sample-wedding.svg", "title": "Golden Hour Mandap", "category": "Wedding"},
                {"id": "pf_a2", "url": "/static/images/sample-prewedding.svg", "title": "Nandi Hills Dawn", "category": "Pre-Wedding"},
                {"id": "pf_a3", "url": "/static/images/sample-portrait.svg", "title": "Bridal Editorial", "category": "Wedding"},
            ],
            "services": [
                {"title": "Candid Wedding Full Day", "category": "Wedding", "price": 48000, "duration_hours": 10, "deliverables": "500+ edited stills, highlight reel, online gallery"},
                {"title": "Pre-Wedding Sunset Story", "category": "Pre-Wedding", "price": 32000, "duration_hours": 5, "deliverables": "150 curated retouched images + teaser"},
            ],
        },
        {
            "user_id": "usr_ph_diya",
            "photographer_id": "ph_diya_kapoor",
            "full_name": "Diya Kapoor",
            "email": "diya@studio.capturemoments.ai",
            "phone": "+91 98210 33445",
            "city": "Mumbai",
            "experience_years": 7,
            "categories": ["Fashion", "Portrait", "Product Photography"],
            "styles": ["Editorial", "Studio Glamour", "Minimalist"],
            "starting_price": 22000,
            "indoor_outdoor": "Indoor",
            "featured": True,
            "verification_status": "approved",
            "profile_image": "/static/images/ph-diya.svg",
            "description": (
                "Mumbai fashion & luxury brand photographer crafting bold editorial lookbooks, "
                "executive portraits, and crisp studio product campaigns."
            ),
            "portfolio": [
                {"id": "pf_d1", "url": "/static/images/sample-fashion.svg", "title": "Monsoon Couture", "category": "Fashion"},
                {"id": "pf_d2", "url": "/static/images/sample-product.svg", "title": "Artisan Fragrance", "category": "Product Photography"},
                {"id": "pf_d3", "url": "/static/images/sample-portrait.svg", "title": "Studio Monochrome", "category": "Portrait"},
            ],
            "services": [
                {"title": "Editorial Fashion Lookbook", "category": "Fashion", "price": 38000, "duration_hours": 6, "deliverables": "40 high-end retouched frames"},
                {"title": "Studio Portrait & Headshot", "category": "Portrait", "price": 22000, "duration_hours": 3, "deliverables": "25 color-graded portraits"},
            ],
        },
        {
            "user_id": "usr_ph_kabir",
            "photographer_id": "ph_kabir_sen",
            "full_name": "Kabir Sen",
            "email": "kabir@studio.capturemoments.ai",
            "phone": "+91 98111 55667",
            "city": "Delhi",
            "experience_years": 11,
            "categories": ["Corporate Events", "Event Photography", "Graduation"],
            "styles": ["Documentary", "Candid", "Minimalist"],
            "starting_price": 18000,
            "indoor_outdoor": "Both",
            "featured": True,
            "verification_status": "approved",
            "profile_image": "/static/images/ph-kabir.svg",
            "description": (
                "Documentary-first event specialist covering summits, university convocations, "
                "galas, and brand launches across Delhi NCR with rapid 24-hour press delivery."
            ),
            "portfolio": [
                {"id": "pf_k1", "url": "/static/images/sample-corporate.svg", "title": "Tech Keynote Summit", "category": "Corporate Events"},
                {"id": "pf_k2", "url": "/static/images/sample-travel.svg", "title": "Heritage Gala", "category": "Event Photography"},
            ],
            "services": [
                {"title": "Corporate Conference Coverage", "category": "Corporate Events", "price": 28000, "duration_hours": 8, "deliverables": "Same-day press selects + full archive"},
                {"title": "Graduation & Convocation", "category": "Graduation", "price": 18000, "duration_hours": 4, "deliverables": "120 edited event & family frames"},
            ],
        },
        {
            "user_id": "usr_ph_nisha",
            "photographer_id": "ph_nisha_menon",
            "full_name": "Nisha Menon",
            "email": "nisha@studio.capturemoments.ai",
            "phone": "+91 98455 77880",
            "city": "Bengaluru",
            "experience_years": 6,
            "categories": ["Baby Photography", "Maternity", "Birthday"],
            "styles": ["Lifestyle", "Fine Art", "Candid"],
            "starting_price": 15000,
            "indoor_outdoor": "Both",
            "featured": True,
            "verification_status": "approved",
            "profile_image": "/static/images/ph-nisha.svg",
            "description": (
                "Gentle newborn, maternity, and milestone birthday photographer creating serene, "
                "storybook-inspired keepsakes in cozy studio or sunlit garden settings."
            ),
            "portfolio": [
                {"id": "pf_n1", "url": "/static/images/sample-baby.svg", "title": "Morning Nursery Light", "category": "Baby Photography"},
                {"id": "pf_n2", "url": "/static/images/sample-maternity.svg", "title": "Botanical Maternity", "category": "Maternity"},
            ],
            "services": [
                {"title": "Newborn & Baby Cozy Session", "category": "Baby Photography", "price": 15000, "duration_hours": 3, "deliverables": "35 fine-art prints & digital album"},
                {"title": "Golden Hour Maternity", "category": "Maternity", "price": 19500, "duration_hours": 3, "deliverables": "45 retouched portraits + gown styling"},
            ],
        },
        {
            "user_id": "usr_ph_vikram",
            "photographer_id": "ph_vikram_rathore",
            "full_name": "Vikram Rathore",
            "email": "vikram@studio.capturemoments.ai",
            "phone": "+91 98290 66778",
            "city": "Jaipur",
            "experience_years": 12,
            "categories": ["Travel Photography", "Wedding", "Pre-Wedding"],
            "styles": ["Cinematic", "Fine Art", "Traditional"],
            "starting_price": 40000,
            "indoor_outdoor": "Outdoor",
            "featured": True,
            "verification_status": "approved",
            "profile_image": "/static/images/ph-vikram.svg",
            "description": (
                "Destination & heritage palace photographer specializing in royal weddings, "
                "architectural travel editorials, and sweeping outdoor pre-wedding films across Rajasthan & Goa."
            ),
            "portfolio": [
                {"id": "pf_v1", "url": "/static/images/sample-travel.svg", "title": "Amber Fort Twilight", "category": "Travel Photography"},
                {"id": "pf_v2", "url": "/static/images/sample-wedding.svg", "title": "Palace Courtyard Baraat", "category": "Wedding"},
            ],
            "services": [
                {"title": "Destination Heritage Wedding", "category": "Wedding", "price": 65000, "duration_hours": 12, "deliverables": "2 photographers, drone stills, heirloom photobook"},
                {"title": "Travel & Destination Editorial", "category": "Travel Photography", "price": 40000, "duration_hours": 6, "deliverables": "100 color-graded travel frames"},
            ],
        },
        {
            "user_id": "usr_ph_sana",
            "photographer_id": "ph_sana_iyer",
            "full_name": "Sana Iyer",
            "email": "sana@studio.capturemoments.ai",
            "phone": "+91 98401 99001",
            "city": "Chennai",
            "experience_years": 4,
            "categories": ["Birthday", "Portrait", "Graduation", "Other"],
            "styles": ["Candid", "Lifestyle"],
            "starting_price": 12000,
            "indoor_outdoor": "Both",
            "featured": False,
            "verification_status": "approved",
            "profile_image": "/static/images/ph-sana.svg",
            "description": (
                "Vibrant lifestyle and milestone photographer in Chennai capturing authentic "
                "birthdays, coastal portraits, and family celebrations at transparent pricing."
            ),
            "portfolio": [
                {"id": "pf_s1", "url": "/static/images/sample-portrait.svg", "title": "Marina Dawn Portrait", "category": "Portrait"},
                {"id": "pf_s2", "url": "/static/images/sample-baby.svg", "title": "First Birthday Joy", "category": "Birthday"},
            ],
            "services": [
                {"title": "Milestone Birthday Celebration", "category": "Birthday", "price": 12000, "duration_hours": 4, "deliverables": "200 candid images within 48h"},
                {"title": "Outdoor Lifestyle Portrait", "category": "Portrait", "price": 10000, "duration_hours": 2, "deliverables": "30 edited portraits"},
            ],
        },
        {
            "user_id": "usr_ph_pending",
            "photographer_id": "ph_dev_kulkarni",
            "full_name": "Dev Kulkarni",
            "email": "dev@studio.capturemoments.ai",
            "phone": "+91 98220 12121",
            "city": "Pune",
            "experience_years": 5,
            "categories": ["Product Photography", "Corporate Events"],
            "styles": ["Minimalist", "Editorial"],
            "starting_price": 16000,
            "indoor_outdoor": "Indoor",
            "featured": False,
            "verification_status": "pending",
            "profile_image": "/static/images/avatar-default.svg",
            "description": (
                "Commercial product and studio tabletop photographer in Pune applying for "
                "CaptureMoments partner verification."
            ),
            "portfolio": [
                {"id": "pf_dv1", "url": "/static/images/sample-product.svg", "title": "Minimalist Watch Shoot", "category": "Product Photography"},
            ],
            "services": [
                {"title": "E-Commerce Product Pack", "category": "Product Photography", "price": 16000, "duration_hours": 4, "deliverables": "40 clean background & lifestyle product photos"},
            ],
        },
    ]

    for p in demo_photographers:
        if not db.get_user_by_email(p["email"]):
            db.create_user(
                {
                    "user_id": p["user_id"],
                    "full_name": p["full_name"],
                    "email": p["email"],
                    "mobile": p["phone"],
                    "password_hash": hash_password("Photo@123"),
                    "city": p["city"],
                    "role": "photographer",
                    "status": "active",
                    "photographer_id": p["photographer_id"],
                    "is_demo": True,
                }
            )
        if not db.get_photographer_by_id(p["photographer_id"]):
            services = p.pop("services")
            db.create_photographer({**p, "is_demo": True})
            for idx, srv in enumerate(services):
                db.create_service(
                    {
                        **srv,
                        "service_id": f"srv_{p['photographer_id']}_{idx + 1}",
                        "photographer_id": p["photographer_id"],
                    }
                )
            # Add upcoming open and blocked dates
            for offset in (1, 2, 3, 5, 7, 10, 14, 18, 21, 25):
                db.set_availability(p["photographer_id"], _rel_date(offset), "available", "Open for booking")
            db.set_availability(p["photographer_id"], _rel_date(4), "blocked", "Studio equipment maintenance")

    # Demo Bookings (Completed, Confirmed, Pending)
    if not db.list_all_bookings():
        b1 = db.create_booking(
            {
                "booking_id": "bk_demo_1001",
                "customer_id": "usr_cust_ananya",
                "customer_name": "Ananya Sharma",
                "photographer_id": "ph_aarav_mehta",
                "photographer_name": "Aarav Mehta",
                "category": "Pre-Wedding",
                "service_id": "srv_ph_aarav_mehta_2",
                "service_title": "Pre-Wedding Sunset Story",
                "event_date": _rel_date(-14),
                "event_time": "16:00",
                "duration_hours": 5,
                "location": "Nandi Hills, Bengaluru",
                "requirements": "Golden hour candid portraits with warm vintage tones.",
                "price": 32000,
                "status": "Completed",
                "payment_status": "Paid",
                "is_demo": True,
            }
        )
        b2 = db.create_booking(
            {
                "booking_id": "bk_demo_1002",
                "customer_id": "usr_cust_rohan",
                "customer_name": "Rohan Verma",
                "photographer_id": "ph_diya_kapoor",
                "photographer_name": "Diya Kapoor",
                "category": "Portrait",
                "service_id": "srv_ph_diya_kapoor_2",
                "service_title": "Studio Portrait & Headshot",
                "event_date": _rel_date(-7),
                "event_time": "11:00",
                "duration_hours": 3,
                "location": "Bandra West Studio, Mumbai",
                "requirements": "Executive portraits for company annual report.",
                "price": 22000,
                "status": "Completed",
                "payment_status": "Paid",
                "is_demo": True,
            }
        )
        db.create_booking(
            {
                "booking_id": "bk_demo_1003",
                "customer_id": "usr_cust_ananya",
                "customer_name": "Ananya Sharma",
                "photographer_id": "ph_nisha_menon",
                "photographer_name": "Nisha Menon",
                "category": "Birthday",
                "service_id": "srv_ph_nisha_menon_1",
                "service_title": "Newborn & Baby Cozy Session",
                "event_date": _rel_date(10),
                "event_time": "10:00",
                "duration_hours": 3,
                "location": "Indiranagar, Bengaluru",
                "requirements": "Intimate family birthday celebration.",
                "price": 15000,
                "status": "Confirmed",
                "payment_status": "Authorized",
                "is_demo": True,
            }
        )
        db.create_booking(
            {
                "booking_id": "bk_demo_1004",
                "customer_id": "usr_cust_meera",
                "customer_name": "Meera Nair",
                "photographer_id": "ph_sana_iyer",
                "photographer_name": "Sana Iyer",
                "category": "Birthday",
                "service_id": "srv_ph_sana_iyer_1",
                "service_title": "Milestone Birthday Celebration",
                "event_date": _rel_date(7),
                "event_time": "17:00",
                "duration_hours": 4,
                "location": "Adyar, Chennai",
                "requirements": "Outdoor garden party candid coverage.",
                "price": 12000,
                "status": "Pending",
                "payment_status": "Pending",
                "is_demo": True,
            }
        )

        # Demo Reviews for completed bookings + additional baseline reviews
        demo_reviews = [
            {
                "booking_id": b1["booking_id"],
                "photographer_id": "ph_aarav_mehta",
                "customer_id": "usr_cust_ananya",
                "customer_name": "Ananya Sharma",
                "category": "Pre-Wedding",
                "rating": 5,
                "comment": "Aarav made us feel completely comfortable and delivered breathtaking golden-hour frames on time!",
            },
            {
                "booking_id": b2["booking_id"],
                "photographer_id": "ph_diya_kapoor",
                "customer_id": "usr_cust_rohan",
                "customer_name": "Rohan Verma",
                "category": "Portrait",
                "rating": 5,
                "comment": "Crisp studio lighting, punctual setup, and editorial-grade retouching for our leadership team.",
            },
            {
                "booking_id": "bk_seed_kabir",
                "photographer_id": "ph_kabir_sen",
                "customer_id": "usr_cust_rohan",
                "customer_name": "Rohan Verma",
                "category": "Corporate Events",
                "rating": 5,
                "comment": "Kabir captured every keynote speaker and delivered press-ready photos the very same evening.",
            },
            {
                "booking_id": "bk_seed_nisha",
                "photographer_id": "ph_nisha_menon",
                "customer_id": "usr_cust_meera",
                "customer_name": "Meera Nair",
                "category": "Baby Photography",
                "rating": 5,
                "comment": "So patient, warm, and creative with our baby. Every single portrait is stunning.",
            },
            {
                "booking_id": "bk_seed_vikram",
                "photographer_id": "ph_vikram_rathore",
                "customer_id": "usr_cust_ananya",
                "customer_name": "Ananya Sharma",
                "category": "Travel Photography",
                "rating": 5,
                "comment": "Vikram knows every heritage courtyard and light angle in Jaipur. Truly cinematic results!",
            },
            {
                "booking_id": "bk_seed_sana",
                "photographer_id": "ph_sana_iyer",
                "customer_id": "usr_cust_meera",
                "customer_name": "Meera Nair",
                "category": "Portrait",
                "rating": 4,
                "comment": "Great value and super friendly attitude during our coastal family shoot.",
            },
        ]
        for idx, rev in enumerate(demo_reviews, start=1):
            sentiment = ai.analyze_review_sentiment(rev["comment"], rev["rating"])
            db.create_review(
                {
                    **rev,
                    "review_id": f"rev_demo_{idx}",
                    "sentiment": sentiment,
                    "is_demo": True,
                }
            )

        # Demo Notifications
        db.create_notification(
            {
                "notification_id": "ntf_demo_1",
                "created_at": "2026-12-01T09:00:00+00:00",
                "user_id": "usr_cust_ananya",
                "title": "Booking Confirmed",
                "message": "Your Birthday photography session with Nisha Menon is Confirmed.",
                "event_type": "booking_confirmed",
                "booking_id": "bk_demo_1003",
            }
        )
        db.create_notification(
            {
                "notification_id": "ntf_demo_2",
                "created_at": "2026-12-01T09:05:00+00:00",
                "user_id": "usr_ph_sana",
                "title": "New Booking Request",
                "message": "Meera Nair requested Birthday photography in Adyar, Chennai.",
                "event_type": "booking_requested",
                "booking_id": "bk_demo_1004",
            }
        )

    return True


if __name__ == "__main__":
    import sys
    from app import create_app

    application = create_app()
    if "--admin-only" in sys.argv:
        created = ensure_admin_user(application)
        print("Admin account created." if created else "Admin account already exists.")
    else:
        seeded = seed_demo_data(application, force=True)
        print("Demo data seeded." if seeded else "Demo data already present.")
