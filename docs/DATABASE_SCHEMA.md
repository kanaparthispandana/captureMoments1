# CaptureMoments — Amazon DynamoDB Schema

All tables use `PAY_PER_REQUEST` (on-demand) billing and can be provisioned automatically via `python deploy/setup-dynamodb.py`.

## Tables & Key Design

| Table Name | Partition Key (PK) | Sort Key (SK) | Global Secondary Indexes (GSIs) | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `CaptureMoments_Users` | `PK` (`USER#<user_id>`) | — | `EmailIndex` (`email`) | Customers, Photographers, Admins (`password_hash`, `role`, `status`) |
| `CaptureMoments_Photographers` | `PK` (`PHOTOGRAPHER#<photographer_id>`) | — | `UserIndex` (`user_id`) | Studio profile, categories, styles, pricing, S3 portfolio URLs, rating, verification status |
| `CaptureMoments_Services` | `PK` (`PHOTOGRAPHER#<photographer_id>`) | `SK` (`SERVICE#<service_id>`) | — | Photography packages, price, duration, deliverables |
| `CaptureMoments_Availability` | `PK` (`PHOTOGRAPHER#<photographer_id>`) | `SK` (`DATE#<YYYY-MM-DD>`) | — | Explicit `available` and `blocked` calendar dates |
| `CaptureMoments_Bookings` | `PK` (`BOOKING#<booking_id>`) | — | `CustomerIndex` (`customer_id`, `created_at`), `PhotographerIndex` (`photographer_id`, `event_date`) | Booking requests, event date/time, venue, status lifecycle, payment status |
| `CaptureMoments_Reviews` | `PK` (`PHOTOGRAPHER#<photographer_id>`) | `SK` (`REVIEW#<review_id>`) | `BookingReviewIndex` (`booking_id`) | Verified post-completion ratings (1–5), comments, AI sentiment metadata |
| `CaptureMoments_Notifications` | `PK` (`USER#<user_id>`) | `SK` (`NOTIF#<timestamp>#<notif_id>`) | — | In-app notification feed paired with Amazon SNS dispatch |
| `CaptureMoments_Settings` | `PK` (`SETTING#SYSTEM` or `CONTACT#<id>`) | — | — | Platform configuration, photography categories, and concierge messages |

## Data Integrity Rules

- **No large binary media in DynamoDB**: Images are uploaded to Amazon S3 (`S3MediaService`) and only the resulting object URL/key is persisted in `CaptureMoments_Photographers`.
- **No duplicate emails**: Registration queries `EmailIndex` before creating any `USER#` record.
- **No duplicate booking reviews**: Review creation queries `BookingReviewIndex` before persisting a `REVIEW#` item.
- **Decimal handling**: `DatabaseService` transparently converts Python `float` to `Decimal` on write and back to `int`/`float` on read.
