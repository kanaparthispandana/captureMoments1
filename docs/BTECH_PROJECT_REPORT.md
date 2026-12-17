# CAPTUREMOMENTS – AI-POWERED PHOTOGRAPHER BOOKING PLATFORM
## B.Tech Project Documentation

---

### 1. Abstract
CaptureMoments is a cloud-based, AI-powered photographer discovery and booking platform built using Python (Flask), HTML5/CSS3/JavaScript, and AWS cloud services (Amazon DynamoDB, Amazon S3, Amazon SNS, Amazon EC2, AWS IAM, and Amazon Bedrock). The platform bridges customers, professional photographers, and platform administrators through a role-based web application featuring intelligent requirement-based matching, natural-language smart search, real-time calendar conflict prevention, verified portfolios, lifecycle notifications, and automated review sentiment analytics.

### 2. Introduction
Photography is integral to personal milestones and commercial branding, yet hiring the right photographer remains fragmented across social media, word-of-mouth referrals, and manual messaging. CaptureMoments modernizes this workflow into a structured, scalable cloud marketplace where customers evaluate verified studios, check authentic date availability, receive explainable AI recommendations, and track bookings end-to-end.

### 3. Problem Statement
Customers struggle to compare photographers by specialization, location, budget, style, and real availability on their event date. Photographers face scheduling overlaps, scattered inquiry channels, and unverified leads. Administrators lack centralized tools to vet talent, prevent spam, and measure marketplace performance.

### 4. Existing System
Traditional directories and social platforms suffer from:
- No real-time availability enforcement (leading to double bookings).
- Lack of personalized, multi-constraint recommendations.
- Opaque pricing without standardized service packages.
- Manual notification workflows without audit trails.

### 5. Proposed System
CaptureMoments introduces:
- **Multi-role Portals**: Dedicated dashboards for Customers, Photographers, and Admins.
- **Explainable AI Matching**: Weighted scoring across 8 customer inputs integrated directly with real DynamoDB availability records.
- **Double-Booking Prevention**: Server-side date validation and time-window overlap detection.
- **Cloud-Native AWS Backend**: DynamoDB for NoSQL scalability, S3 for media assets, SNS for event notifications, EC2 + Nginx/Gunicorn for hosting, and Bedrock for generative AI enhancements.

### 6. Objectives
1. Enable customers to search, compare, and book verified photographers effortlessly.
2. Provide an AI Photographer Finder that explains *why* each studio matches a brief.
3. Enforce real availability calendars and prevent overlapping bookings.
4. Empower photographers with portfolio, package, calendar, and earnings tools.
5. Equip administrators with verification queues, moderation, analytics, and system settings.

### 7. Scope
The system covers public discovery, customer registration and booking management, photographer onboarding and studio operations, admin governance, automated notifications, S3 media handling, and modular AI recommendations.

### 8. Features
- 13 photography categories (Wedding, Pre-Wedding, Birthday, Baby Photography, Maternity, Fashion, Portrait, Product Photography, Event Photography, Travel Photography, Graduation, Corporate Events, Other).
- AI Photographer Finder (8-question wizard) + Smart Natural-Language Search + AI Bio Generator + Review Sentiment Analysis.
- 6-stage booking lifecycle (`Pending`, `Accepted`, `Rejected`, `Confirmed`, `Completed`, `Cancelled`).
- Verified post-completion reviews (1–5 stars) with dynamic average rating updates.

### 9. Functional Requirements
- User registration with field validation and duplicate-email prevention.
- Photographer registration with pending verification workflow.
- Search & multi-criteria filtering (location, category, budget, rating, experience, date) and sorting.
- Booking creation with real-time slot checking and overlap rejection (`409 Conflict`).
- Role-based access control across Customer, Photographer, and Admin APIs.

### 10. Non-Functional Requirements
- **Security**: PBKDF2-SHA256 password hashing, signed expiring tokens, HTTP-only session cookies, IAM least-privilege roles, no hardcoded credentials.
- **Scalability**: Stateless Flask REST APIs backed by on-demand DynamoDB and S3.
- **Usability**: Responsive mobile/tablet/desktop UI with clear loading, empty, and error states.
- **Maintainability**: Modular service abstractions (`DatabaseService`, `S3MediaService`, `NotificationService`, `AIService`) supporting offline local development and AWS production seamlessly.

### 11. System Architecture
The architecture follows a 3-tier cloud model: Responsive Web Frontend (HTML5/CSS3/Bootstrap/JS) -> Flask REST API on Amazon EC2 (Nginx + Gunicorn) -> AWS Managed Services (DynamoDB, S3, SNS, Bedrock) governed by an EC2 IAM Role. See `docs/ARCHITECTURE.md` for the full diagram.

### 12. Use Case Diagram Description
- **Public Visitor**: Browse photographers, view profiles, run AI Photographer Finder, use Smart Search, contact support, register/login.
- **Customer**: Manage profile, check availability, submit booking requests, confirm/cancel bookings, view notifications, submit post-completion reviews.
- **Photographer**: Manage studio profile, upload S3 portfolio images, define service packages, update available/blocked dates, accept/reject/complete bookings, track earnings.
- **Admin**: Authenticate via Admin Login, approve/reject photographers, suspend/activate accounts, moderate reviews, inspect bookings/services, view reports, configure system settings.

### 13. Data Flow Description
1. **Authentication Flow**: Client submits credentials -> Flask validates input & verifies PBKDF2 hash against DynamoDB `EmailIndex` -> Issues signed token + HTTP-only session cookie.
2. **AI Recommendation Flow**: Customer submits 8 criteria -> `RecommendationService` fetches approved photographers -> Queries `Availability` & `Bookings` for real date status -> Computes weighted score -> `AIService` generates explanation -> Returns sorted matches.
3. **Booking Flow**: Customer submits booking -> `check_slot_availability` validates future date, open calendar, and zero overlapping active bookings -> Persists `BOOKING#` item -> `NotificationService` dispatches SNS + in-app alerts.

### 14. Database Design
Eight Amazon DynamoDB tables (`Users`, `Photographers`, `Services`, `Availability`, `Bookings`, `Reviews`, `Notifications`, `Settings`) utilizing composite keys (`PK`/`SK`) and Global Secondary Indexes (`EmailIndex`, `UserIndex`, `CustomerIndex`, `PhotographerIndex`, `BookingReviewIndex`). See `docs/DATABASE_SCHEMA.md`.

### 15. Module Description
- `routes/auth.py` & `services/auth_service.py`: Registration, login, hashing, token verification, RBAC.
- `routes/photographers.py`: Search, filtering, studio CRUD, S3 uploads, package management.
- `routes/availability.py` & `routes/bookings.py`: Calendar management, overlap detection, booking state machine.
- `routes/ai.py`, `services/ai_service.py`, `services/recommendation_service.py`: Weighted matching, NLP query parsing, bio generation, sentiment analysis.
- `routes/reviews.py` & `routes/notifications.py`: Post-completion rating engine and SNS/in-app alert center.
- `routes/admin.py`: Verification workflow, user suspension, analytics, settings.

### 16. AI Module
The AI module combines a deterministic weighted scoring engine (Category 25%, Budget 20%, Location 15%, Real Availability 15%, Rating 10%, Style & Requirements 10%, Experience 5%) with an optional Amazon Bedrock LLM integration (`converse` API). Availability is strictly grounded in database records to ensure zero hallucinated slots.

### 17. AWS Services
- **EC2**: Hosts Gunicorn + Nginx production server (`deploy/ec2-user-data.sh`).
- **DynamoDB**: Serverless NoSQL persistence (`deploy/setup-dynamodb.py`).
- **S3**: Object storage for profile and portfolio images (`services/s3_service.py`).
- **SNS**: Event-driven notifications (`services/sns_service.py`).
- **IAM**: Instance profile least-privilege policy (`deploy/iam-policy.json`).
- **Bedrock**: Optional generative AI explanations & bios (`services/ai_service.py`).

### 18. Security
Implements PBKDF2-SHA256 password hashing, `itsdangerous` expiring signed tokens, `@require_role` decorators, strict server-side input validation, image magic-byte & size validation, account suspension checks, and zero exposed AWS keys in source code.

### 19. Testing
Automated `pytest` suite (`tests/`) covering customer/photographer registration, duplicate email rejection, RBAC enforcement, search/sort filters, AI matching with blocked-date honesty, double-booking prevention, booking status transitions, review duplication prevention, admin approvals, and 200 OK checks across all 37 frontend routes.

### 20. Results
The completed application delivers a responsive, production-structured web platform with 37 accessible views, full REST API coverage, local/AWS dual-mode execution, and realistic demo seeding.

### 21. Future Enhancement
- Razorpay / Stripe live payment gateway webhook integration.
- Automated invoice PDF generation stored in Amazon S3.
- AI visual similarity search across portfolio images using multimodal embeddings.
- Real-time WebSocket chat between customers and photographers.

### 22. Conclusion
CaptureMoments demonstrates how modern cloud-native AWS architectures and explainable AI can transform creative service marketplaces, delivering reliability for customers, operational efficiency for photographers, and complete governance for administrators.
