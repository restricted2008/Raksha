# RAKSHA — SOS Emergency Response Platform

> **ONE MISSED CALL = ZERO COST TO USER | WORKS ON ANY PHONE | WORKS WITH ZERO INTERNET**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![Flask 3.0](https://img.shields.io/badge/flask-3.0-green.svg)](https://flask.palletsprojects.com)
[![Tests](https://img.shields.io/badge/tests-91%20passed-brightgreen.svg)]()
[![Azure](https://img.shields.io/badge/deploy-Azure%20Container%20Apps-0078D4.svg)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)]()

RAKSHA is a production-grade women's safety emergency response platform. A single **missed call** triggers a full SOS chain — SMS, email, push notifications, and nearby volunteer alerts — with no smartphone, internet, or cost required. Evidence is secured on an **immutable SHA-256 blockchain** for court admissibility.

---

## Features

**SOS Triggers**
- Missed call via Exotel (zero cost) with KooKoo IVR fallback
- In-app SOS button (`POST /api/sos/trigger`) with GPS location
- Idempotency protection prevents duplicate triggers

**Multi-Channel Alert Dispatch**
- SMS to 5 emergency contacts (MSG91 + Textlocal fallback)
- Firebase push notifications to contacts and nearby volunteers (geo-query)
- Email alerts with location and evidence links
- NGO network auto-alerts
- All channels have retry + circuit breaker protection

**Evidence & Blockchain**
- SHA-256 hash computed before upload (tamper-proof)
- Azure Blob Storage with Microsoft-managed encryption
- PoW blockchain evidence chain with full verification
- Optional Ethereum Sepolia anchoring for public proof
- Court-admissible FIR package compilation

**Aadhaar Verification**
- Setu DigiLocker (primary) + Signzy (fallback) integration
- HMAC-SHA256 hashed — actual Aadhaar number is never stored

**Safety Intelligence**
- Abuse detection with velocity/pattern analysis (human review only, never auto-disables)
- Anonymized incident heatmap (Folium + scikit-learn)
- Cell tower location via OpenCelliD / Google Geolocation APIs

---

## Architecture

```
User Phone (Missed Call / App)
        |
        v
  Exotel / KooKoo Webhook  OR  POST /api/sos/trigger (JWT)
        |
        v
  Idempotency Check (Redis -> DB fallback)
        |
        v
  Create Incident -> DB commit -> respond 200 in <1s
        |
        v
  Celery async task (thread fallback if Celery unavailable)
        |
   +----+------+-------+---------+
   v    v      v       v         v
  SMS  Push  Volunteer Email    NGO
 MSG91 FCM   geo-query Flask-  partner
 +Text        nearby   Mail   emails
 local
        |
        v
  PostgreSQL 15    Redis 7    Azure Blob Storage
  (Data Store)     (Cache)    (Evidence)
        |
        v
  Ethereum Sepolia (optional blockchain anchor)
```

---

## Quick Start

### Prerequisites
- Python 3.11+

### Install & Run

```bash
git clone https://github.com/DaredragonDevill/MORDERN-SOS.git
cd MORDERN-SOS

python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
python wsgi.py
```

App launches at **http://127.0.0.1:5000** — no API keys needed for local dev (services use dev mocks).

### Generate Secrets (for production)

```bash
python -c "import os; print(os.urandom(32).hex())"                        # SECRET_KEY / JWT_SECRET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # ENCRYPTION_KEY
```

### Seed Sample Data

```bash
python scripts/seed_db.py
```

---

## API Endpoints (50 routes)

All `/api/*` endpoints (except register, verify-phone, health) require: `Authorization: Bearer <token>`

| Group | Key Endpoints | Auth |
|-------|--------------|------|
| **SOS** | `POST /api/sos` (Exotel webhook), `POST /api/sos/kookoo` (KooKoo), `POST /api/sos/trigger` (app), `GET /api/sos/status/<id>` | Webhook sig / JWT |
| **Users** | `POST /api/users/register`, `POST /api/users/verify-phone`, `GET/PUT /api/users/profile`, `DELETE /api/users/account` | None / JWT |
| **Contacts** | `GET/POST /api/contacts`, `PUT/DELETE /api/contacts/<id>` | JWT |
| **Evidence** | `POST /api/evidence/upload` (50MB max), `GET /api/evidence/<incident_id>`, `GET /api/evidence/verify/<id>` | JWT |
| **Blockchain** | `GET /api/blockchain/chain`, `GET /api/blockchain/chain/verify`, `POST /api/blockchain/anchor`, `POST /api/blockchain/genesis` | JWT / Admin |
| **FIR** | `POST /api/fir/compile/<id>`, `GET /api/fir/verify/<id>` | JWT |
| **Dashboard** | `GET /api/dashboard/stats`, `GET /api/dashboard/incidents`, `PUT /api/dashboard/incident/<id>/status` | JWT / Admin |
| **Heatmap** | `GET /api/heatmap/data`, `GET /api/heatmap/generate` | JWT |
| **NGO** | `GET/POST /api/ngo/partners`, `PUT /api/ngo/partners/<id>/verify` | JWT / Admin |
| **Health** | `GET /health` | None |

---

## Deployment

### Local Dev (SQLite, no external services)

```bash
python wsgi.py
```

### Docker Compose (5 containers)

```bash
cp .env.example .env    # fill in production values
docker-compose up -d --build
curl http://localhost/health
```

| Container | Image | Resources |
|-----------|-------|-----------|
| `raksha_web` | Python 3.11 + Gunicorn (4 workers) | 512MB / 1 CPU |
| `raksha_celery` | Celery worker (2 concurrency) | 256MB |
| `raksha_db` | PostgreSQL 15 Alpine | 256MB |
| `raksha_redis` | Redis 7 Alpine | 128MB |
| `raksha_nginx` | Nginx Alpine (SSL, HTTP/2, gzip) | — |

### Azure Container Apps (Production)

```bash
cp azure/params.example.json azure/params.json   # fill in secrets
chmod +x azure/deploy.sh
./azure/deploy.sh prod
```

Deploys: Container App (auto-scaling 1-5 replicas) + PostgreSQL Flexible Server + Azure Cache for Redis + Blob Storage + Key Vault.

CI/CD via GitHub Actions: push to `main` triggers test -> build -> deploy automatically (see `.github/workflows/deploy.yml`).

---

## Environment Variables

See [.env.example](.env.example) for the full template. Key variables:

| Variable | Required | Purpose |
|----------|----------|---------|
| `SECRET_KEY` | Yes | Flask session signing |
| `JWT_SECRET_KEY` | Yes | JWT token signing |
| `ENCRYPTION_KEY` | Yes | Fernet key for Aadhaar hashing |
| `DATABASE_URL` | Prod | PostgreSQL URI (SQLite in dev) |
| `REDIS_URL` | Prod | Rate limiting, OTP storage, idempotency |
| `MSG91_API_KEY` | Prod | SMS alerts |
| `EXOTEL_SID` / `EXOTEL_TOKEN` | Prod | Missed call detection |
| `AZURE_STORAGE_CONNECTION_STRING` | Prod | Evidence blob storage |
| `FIREBASE_CREDENTIALS_PATH` | Prod | Push notifications |
| `SETU_CLIENT_ID` / `SETU_CLIENT_SECRET` | Prod | Aadhaar eKYC (Signzy as fallback) |

All services gracefully degrade in dev — no keys needed to run locally.

---

## Testing

```bash
# Run all 91 tests
python -m pytest tests/ -v

# With coverage
python -m pytest tests/ --cov=app --cov-report=term-missing

# Lint
python -m flake8 app/ tests/ --max-line-length=120
```

| Test File | Tests | Covers |
|-----------|-------|--------|
| `test_blockchain.py` | 16 | Genesis, chaining, verification, tampering, API |
| `test_retry.py` | 10 | Circuit breaker state machine, retry with backoff |
| `test_volunteer.py` | 9 | Geo-query, Haversine distance, model CRUD |
| `test_location_service.py` | 9 | Tower lookup, state prefix fallback, demo map |
| `test_aadhaar_service.py` | 7 | Setu/Signzy mock, dev provider, OTP flow |
| `test_notification_service.py` | 7 | FCM push, volunteer alerts, token update |
| `test_idempotency.py` | 6 | SOS dedup, app trigger, webhook validation |
| `test_users.py` | 6 | Registration, profile, auth |
| `test_crypto.py` | 5 | SHA-256, AES-256, Aadhaar hashing |
| `test_validators.py` | 5 | Phone, Aadhaar, sanitization |
| `test_contacts.py` | 4 | CRUD, validation |
| `test_sos.py` | 4 | Webhook parsing, status |
| `test_abuse_detection.py` | 2 | Velocity analysis |
| `test_health.py` | 1 | Health endpoint |

---

## Project Structure

```
RAKSHA/
├── app/
│   ├── __init__.py                    # App factory
│   ├── extensions.py                  # SQLAlchemy, JWT, Limiter, CORS, Mail
│   ├── api/                           # 12 route blueprints (50 endpoints)
│   │   ├── sos.py                     # SOS webhooks + app trigger + idempotency
│   │   ├── users.py                   # Registration, auth, profile
│   │   ├── contacts.py               # Emergency contacts CRUD
│   │   ├── evidence.py               # Evidence upload + verification
│   │   ├── blockchain.py             # Chain browsing, verification, anchoring
│   │   ├── fir.py                    # Court-admissible FIR compilation
│   │   ├── dashboard.py              # Stats, incident management
│   │   ├── heatmap.py                # Anonymized heatmap
│   │   ├── ngo.py                    # NGO partner management
│   │   ├── health.py                 # Health check
│   │   └── views.py                  # HTML template routes
│   ├── models/                        # 10 SQLAlchemy models
│   │   ├── user.py                   # User
│   │   ├── contact.py                # EmergencyContact
│   │   ├── incident.py               # Incident + status/trigger enums
│   │   ├── evidence.py               # Evidence + type enums
│   │   ├── volunteer.py              # Volunteer + Haversine geo-query
│   │   ├── blockchain.py             # EvidenceBlock + AuditLog
│   │   ├── ngo_partner.py            # NgoPartner
│   │   ├── abuse_flag.py             # AbuseFlag
│   │   └── alert_log.py              # AlertLog (SMS/email/push)
│   ├── services/                      # Business logic layer
│   │   ├── alert_service.py          # Multi-channel dispatch orchestration
│   │   ├── sms_service.py            # MSG91 + Textlocal (retry + circuit breaker)
│   │   ├── email_service.py          # SMTP (retry + circuit breaker)
│   │   ├── notification_service.py   # Firebase FCM push + volunteer alerts
│   │   ├── evidence_service.py       # SHA-256 hash + upload + chain
│   │   ├── blockchain_service.py     # PoW chain engine + Ethereum anchor
│   │   ├── storage_service.py        # Azure Blob + local fallback
│   │   ├── aadhaar_service.py        # Setu + Signzy + dev mock
│   │   ├── location_service.py       # OpenCelliD + Google + demo map
│   │   ├── celery_tasks.py           # 6 async tasks + periodic jobs
│   │   ├── fir_service.py            # FIR compilation
│   │   ├── abuse_detection_service.py
│   │   ├── heatmap_service.py
│   │   ├── exotel_service.py
│   │   └── kookoo_service.py
│   ├── utils/
│   │   ├── retry.py                  # CircuitBreaker + @retry_with_backoff
│   │   ├── crypto.py                 # SHA-256, AES-256, HMAC
│   │   ├── decorators.py             # @admin_required, @validate_exotel
│   │   ├── validators.py             # Phone, Aadhaar, UUID, email
│   │   └── helpers.py                # Pagination, SMS formatting
│   ├── templates/                     # Jinja2 (dashboard + email templates)
│   └── static/                        # CSS + JS
├── tests/                             # 91 pytest tests (14 test files)
├── azure/
│   ├── main.bicep                    # Azure Container Apps infra (Bicep)
│   ├── deploy.sh                     # One-command deployment script
│   └── params.example.json           # Deployment parameters template
├── .github/workflows/deploy.yml      # CI/CD: test -> build -> deploy
├── nginx/nginx.conf                   # SSL, HTTP/2, rate limiting
├── scripts/seed_db.py                 # Database seeder
├── config.py                          # Dev / Testing / Staging / Production configs
├── wsgi.py                            # WSGI + Celery app entry point
├── Dockerfile                         # Multi-stage production build
├── docker-compose.yml                 # 5-container orchestration
├── requirements.txt                   # Python dependencies
└── .env.example                       # Environment variable template
```

---

## Security

- **No plaintext Aadhaar** — Only HMAC-SHA256 hash stored, actual number never logged or persisted
- **Evidence integrity** — SHA-256 hash before upload, blockchain verification, tamper detection
- **Retry + circuit breaker** — All external services (SMS, email, push) have automatic retry with exponential backoff and circuit breaker protection
- **Idempotency** — SOS triggers are deduplicated via Redis (with DB fallback) to prevent duplicate alerts
- **Constant-time comparisons** — OTP and webhook signature verification use `hmac.compare_digest()`
- **Redis-backed OTP** — 5-minute TTL, 3-attempt limit, no in-memory storage
- **Webhook authentication** — Exotel HMAC-SHA256 signature validation (enforced in production)
- **Rate limiting** — Redis-backed per-endpoint limits
- **Strict CORS** — Production rejects if `CORS_ORIGINS` not configured
- **User-scoped access** — Non-admin users only see their own data
- **Abuse detection** — Velocity/pattern flags go to human review queue (never auto-disables accounts)

---



<p align="center">
  <b>RAKSHA</b> — Because safety shouldn't depend on a smartphone or internet connection.
</p>
