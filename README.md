# CaptureMoments — AI-Powered Photographer Booking Platform

> **"Capture Your Moments. Find Your Perfect Photographer."**

CaptureMoments is a full-stack, cloud-ready photographer discovery, availability verification, and booking platform built with **Python (Flask)**, **HTML5 / CSS3 / Bootstrap 5 / JavaScript**, **Amazon DynamoDB**, **Amazon S3**, **Amazon SNS**, **Amazon EC2**, **AWS IAM**, and a modular **AI Recommendation Engine (Amazon Bedrock + Weighted Scoring Fallback)**.

---

## 1. Project Overview
CaptureMoments connects **Customers**, **Photographers**, and **Admins** in a unified marketplace:
- Customers discover photographers via faceted search or an **8-question AI Photographer Finder** and book verified date/time slots without double-booking risk.
- Photographers manage portfolios (S3), service packages, live availability calendars, incoming booking requests, and earnings statistics.
- Admins verify pending photographer studios, manage accounts and reviews, monitor revenue/sentiment analytics, and configure platform settings.

## 2. Features
- **37 Dedicated Application Pages** across Public, Customer, Photographer, and Admin portals.
- **13 Photography Categories**: Wedding, Pre-Wedding, Birthday, Baby Photography, Maternity, Fashion, Portrait, Product Photography, Event Photography, Travel Photography, Graduation, Corporate Events, Other.
- **AI Features**:
  1. **AI Photographer Recommendation** (8-question weighted scoring + real availability grounding).
  2. **Smart Natural-Language Search** (parses category, city, budget, style, setting from plain English).
  3. **Explainable Recommendation Reasons** (Bedrock LLM or deterministic rule-based explanations).
  4. **AI Studio Bio Generator** for photographers.
  5. **AI Review Sentiment Analysis** (`Positive` / `Neutral` / `Needs Attention` + highlight themes).
  6. **Automated Portfolio Upload Moderation** (extension, size, magic-byte & filename policy checks).
- **Double-Booking Prevention**: Validates future dates, checks photographer `available`/`blocked` calendar entries, and blocks overlapping active bookings (`Pending`, `Accepted`, `Confirmed`) with HTTP `409 Conflict`.
- **Dual-Mode Cloud Abstraction**: Runs out-of-the-box locally (`STORAGE_BACKEND=local`, `MEDIA_BACKEND=local`, `NOTIFICATION_BACKEND=local`, `AI_PROVIDER=local`) and switches to AWS services purely via `.env`.

## 3. Technology Stack
- **Frontend**: HTML5, CSS3, Bootstrap 5.3, Vanilla ES6+ JavaScript
- **Backend**: Python 3.10+, Flask 3.1, Gunicorn
- **Database**: Amazon DynamoDB (with Local JSON & In-Memory test backends)
- **Cloud & AI**: Amazon EC2, S3, SNS, IAM, Amazon Bedrock
- **Testing**: Pytest

## 4. Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete AWS architecture diagram and service responsibilities, [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) for the DynamoDB schema, [docs/API_DOCS.md](docs/API_DOCS.md) for the REST API specification, and [docs/BTECH_PROJECT_REPORT.md](docs/BTECH_PROJECT_REPORT.md) for the B.Tech project report.

## 5. Folder Structure
```text
capturemoments/
├── app.py                     # Flask app factory & entrypoint
├── config.py                  # Environment configuration
├── seed.py                    # Safe demo data seeder
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variables template
├── models/                    # Domain constants & validators
├── services/                  # DynamoDB, S3, SNS, Auth, AI & Recommendation services
├── routes/                    # REST API blueprints & 37 page routes
├── templates/                 # Public, Auth, Customer, Photographer & Admin HTML templates
├── static/                    # CSS, modular JS & royalty-free SVG imagery
├── deploy/                    # IAM policy, DynamoDB table creator, EC2 bootstrap script
├── docs/                      # Architecture, Schema, API docs & BTech Report
└── tests/                     # Pytest test suite
```

## 6. Local Setup & Python Environment
```bash
cd capturemoments
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

## 7. Dependencies
All Python packages are listed in `requirements.txt` (`Flask`, `Werkzeug`, `boto3`, `botocore`, `python-dotenv`, `gunicorn`, `pytest`).

## 8. Environment Variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Key variables:
- `SECRET_KEY`: Random production secret for session & token signing.
- `STORAGE_BACKEND`: `local` or `dynamodb`.
- `MEDIA_BACKEND`: `local` or `s3`.
- `NOTIFICATION_BACKEND`: `local` or `sns`.
- `AI_PROVIDER`: `local` or `bedrock`.
- `AUTO_SEED_DEMO`: `true` for local demo data, `false` for clean production.

## 9. Running Locally
```bash
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

### Demo Login Accounts (when `AUTO_SEED_DEMO=true`)
| Role | Email | Password |
| :--- | :--- | :--- |
| Customer | `ananya@demo.capturemoments.ai` | `Customer@123` |
| Photographer | `aarav@studio.capturemoments.ai` | `Photo@123` |
| Admin (`/admin/login`) | `admin@capturemoments.ai` | `Admin@Capture2026!` |

## 10. Testing
Run the full automated test suite:
```bash
pytest -v
```

## 11. AWS Setup & Deployment (DynamoDB, S3, SNS, IAM, AI, EC2)
1. **IAM Role**: Create an EC2 IAM Role using `deploy/iam-policy.json` (never hardcode AWS access keys in source code).
2. **DynamoDB**: Set `AWS_REGION` and run:
   ```bash
   python deploy/setup-dynamodb.py
   ```
3. **S3**: Create a bucket matching `S3_BUCKET_NAME` and enable appropriate CORS/read policy for `uploads/`.
4. **SNS**: Create an SNS topic (e.g. `capturemoments-notifications`), subscribe email/SMS endpoints, and set `SNS_TOPIC_ARN` in `.env`.
5. **Amazon Bedrock (Optional)**: Enable Claude 3 Haiku (or your chosen model) in Amazon Bedrock Model Access and set `AI_PROVIDER=bedrock`.
6. **EC2 Deployment**: Launch an Ubuntu EC2 instance with the IAM role, clone the project to `/opt/capturemoments`, configure `.env` with `STORAGE_BACKEND=dynamodb`, `MEDIA_BACKEND=s3`, `NOTIFICATION_BACKEND=sns`, `AUTO_SEED_DEMO=false`, and execute `bash deploy/ec2-user-data.sh`.

## 12. Troubleshooting
- **Pending Photographer Cannot Receive Bookings**: Log in at `/admin/login` and approve the photographer under **Manage Photographers**.
- **409 Conflict on Booking**: The selected date is either blocked, not marked open on the photographer's calendar, or overlaps an existing `Pending`/`Accepted`/`Confirmed` booking.
- **Bedrock AccessDenied**: Verify IAM permissions for `bedrock:InvokeModel` and model access in `AWS_BEDROCK_REGION`, or set `AI_PROVIDER=local` to use the built-in deterministic engine.
