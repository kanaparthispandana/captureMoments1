# CaptureMoments — AWS Cloud Architecture

## High-Level System Architecture

```
                         +-----------------------------+
                         |   Customer / Photographer   |
                         |        / Admin Browser      |
                         +--------------+--------------+
                                        | HTTPS / REST JSON
                                        v
                         +-----------------------------+
                         |  Frontend (HTML5/CSS3/JS)   |
                         |  Bootstrap 5 + Modular JS   |
                         +--------------+--------------+
                                        |
                                        v
                         +-----------------------------+
                         |     Amazon EC2 Instance     |
                         |  Nginx -> Gunicorn -> Flask |
                         |  (IAM Instance Profile Role)|
                         +--+------+--------+------+---+
                            |      |        |      |
           +----------------+      |        |      +------------------+
           |                       |        |                         |
           v                       v        v                         v
+--------------------+  +----------------+  +---------------+  +--------------------+
|  Amazon DynamoDB   |  |   Amazon S3    |  |  Amazon SNS   |  |   Amazon Bedrock   |
|  (8 Tables + GSIs) |  | (Profile &     |  | (Booking &    |  | (AI Explanations   |
|  Users, Bookings,  |  |  Portfolio     |  |  Verification |  |  & Bio Generation  |
|  Availability, etc)|  |  Media Bucket) |  |  Alerts)      |  |  + Local Fallback) |
+--------------------+  +----------------+  +---------------+  +--------------------+
```

## Service Responsibilities

1. **Amazon EC2 + Nginx + Gunicorn + Flask**:
   - Hosts the web templates and REST API (`/api/*`) inside an IAM-authorized compute node.
   - Uses an EC2 Instance Profile attached to `deploy/iam-policy.json` so zero static AWS keys live in code or `.env`.
2. **Amazon DynamoDB**:
   - Stores Users, Photographers, Services, Availability, Bookings, Reviews, Notifications, and Settings with `PAY_PER_REQUEST` scaling.
   - Supports transparent switching to `STORAGE_BACKEND=local` (`data/local_db.json`) or `memory` (automated tests).
3. **Amazon S3**:
   - Stores validated profile avatars and portfolio images (`png`, `jpg`, `jpeg`, `webp`, `svg` up to 5 MB).
   - Only S3 URLs/keys are stored in DynamoDB.
4. **Amazon SNS**:
   - Publishes lifecycle notifications (Booking Requested, Accepted, Rejected, Confirmed, Cancelled, Completed, Photographer Verified) alongside persistent in-app notifications.
5. **Modular AI Layer (Amazon Bedrock + Deterministic Weighted Engine)**:
   - Weighted matching engine verifies real availability from DynamoDB before scoring category, city, budget, style, rating, and experience.
   - Optional Amazon Bedrock (`converse` API) enriches personalized explanations and studio bio generation, with automatic local NLP fallback.
