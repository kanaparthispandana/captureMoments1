# CaptureMoments — REST API Reference

Base URL: `/api`  
Authentication: `Authorization: Bearer <token>` header or signed HTTP-only session cookie.

## 1. Authentication & Profile (`/api/auth`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register/customer` | Public | Register customer account (validates fields, prevents duplicate email) |
| `POST` | `/api/auth/register/photographer` | Public | Register photographer (`JSON` or `multipart/form-data`, starts `pending`) |
| `POST` | `/api/auth/login` | Public | Login customer or photographer; returns signed token & profile |
| `POST` | `/api/auth/admin/login` | Public | Admin-only login (`403` for non-admin accounts) |
| `POST` | `/api/auth/logout` | Authenticated | Clear active session |
| `GET` | `/api/auth/me` | Authenticated | Get current sanitized user (+ photographer studio if applicable) |
| `PUT` | `/api/auth/me` | Authenticated | Update customer/user profile fields |

## 2. Photographers, Portfolio & Services (`/api/photographers`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/photographers` | Public | Search/filter by `q`, `location`, `category`, `min_price`, `max_price`, `min_rating`, `min_experience`, `date`, `sort` |
| `GET` | `/api/photographers/<id>` | Public | Full profile, portfolio, services, reviews, and live availability summary |
| `GET` | `/api/photographers/me` | Photographer | Private studio overview, stats, services, availability, reviews |
| `PUT` | `/api/photographers/me` | Photographer | Update studio profile details |
| `POST` | `/api/photographers/me/profile-image` | Photographer | Upload studio avatar (`multipart/form-data`, field `image`) |
| `POST` | `/api/photographers/me/portfolio` | Photographer | Upload portfolio image to S3/local & run moderation check |
| `DELETE` | `/api/photographers/me/portfolio/<item_id>` | Photographer | Remove portfolio item |
| `POST` | `/api/photographers/me/services` | Photographer | Create photography service package |
| `PUT/DELETE` | `/api/photographers/me/services/<service_id>` | Photographer | Update or delete package |

## 3. AI Features (`/api/ai`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/ai/recommend` | Public | 8-question weighted AI matching + real calendar availability verification |
| `GET/POST` | `/api/ai/smart-search` | Public | Natural-language query parsing (category, city, budget, style, setting) |
| `POST` | `/api/ai/generate-bio` | Photographer / Admin | AI-generated studio bio |
| `POST` | `/api/ai/sentiment` | Public | Review sentiment & highlight theme classifier |

## 4. Availability & Bookings (`/api/availability`, `/api/bookings`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/availability/<photographer_id>` | Public | Calendar entries & active booked time slots |
| `GET` | `/api/availability/<photographer_id>/check` | Public | Instant check for `?date=YYYY-MM-DD&time=HH:MM` |
| `GET/POST` | `/api/availability/me` | Photographer | View or add/block availability dates |
| `DELETE` | `/api/availability/me/<date>` | Photographer | Remove calendar entry |
| `POST` | `/api/bookings` | Customer | Create booking request after conflict & availability validation (`409` on overlap) |
| `GET` | `/api/bookings` | Authenticated | Role-scoped bookings list (`?status=...`) |
| `GET` | `/api/bookings/<id>` | Owner / Admin | Booking details + associated review |
| `PATCH` | `/api/bookings/<id>/status` | Role-scoped | Transition booking (`Pending` -> `Accepted`/`Rejected` -> `Confirmed` -> `Completed`/`Cancelled`) |

## 5. Reviews, Notifications & Admin
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/reviews` | Public | List reviews (optional `?photographer_id=...`) |
| `POST` | `/api/reviews` | Customer | Submit 1–5 star review for a `Completed` booking (prevents duplicates) |
| `GET` | `/api/notifications` | Authenticated | List user notifications & unread count |
| `PATCH` | `/api/notifications/<id>/read` | Authenticated | Mark notification as read |
| `POST` | `/api/notifications/read-all` | Authenticated | Mark all notifications read |
| `GET` | `/api/admin/dashboard` | Admin | KPIs, booking & category counts |
| `GET` | `/api/admin/customers` | Admin | List customers with booking counts |
| `PATCH` | `/api/admin/users/<id>/status` | Admin | Activate or suspend customer/photographer account |
| `GET` | `/api/admin/photographers` | Admin | List all photographers (`?status=pending|approved|rejected`) |
| `PATCH` | `/api/admin/photographers/<id>/verify` | Admin | Approve or reject photographer application |
| `GET` | `/api/admin/bookings` | Admin | All platform bookings |
| `GET/DELETE` | `/api/admin/reviews` | Admin | List or moderate/delete reviews |
| `GET/PUT` | `/api/admin/settings` | Admin | Read or update categories & system settings |
| `GET` | `/api/admin/reports` | Admin | Revenue by category, top studios, sentiment summary, conversion rate |
