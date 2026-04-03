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
- Missed call via Twilio (primary) -> KooKoo (fallback)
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
  Twilio / KooKoo Webhook  OR  POST /api/sos/trigger (JWT)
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
- Docker Desktop

### Run Full Dev Stack (Postgres + Redis + Flask + Celery)

```bash
git clone https://github.com/yourusername/raksha.git
cd raksha

# Start everything (first run takes 3-5 min)
docker compose -f docker-compose.dev.yml up --build
```

App launches at **http://localhost:5000** — no API keys needed for local dev (services degrade gracefully).

For complete student workflow (localhost + Postman + testing + Azure credits deployment), see:
`docs/HACKATHON_BACKEND_SETUP.md`

### Simulate an SOS (no Twilio needed)

```bash
# Trigger a fake missed-call SOS from any number
curl "http://localhost:5000/simulate-call?phone=9876543210"

# Health check
curl http://localhost:5000/health
```

### Common Dev Commands

| Task | Command |
|------|---------|
| Start stack | `docker compose -f docker-compose.dev.yml up --build` |
| Stop | `docker compose -f docker-compose.dev.yml down` |
| Wipe DB + restart fresh | `docker compose -f docker-compose.dev.yml down -v && docker compose -f docker-compose.dev.yml up --build` |
| View logs | `docker compose -f docker-compose.dev.yml logs -f` |
| Open DB shell | `docker compose -f docker-compose.dev.yml exec db psql -U raksha -d raksha_db` |
| Run tests | `docker compose -f docker-compose.dev.yml exec web python -m pytest tests/ -v --tb=short` |
| Seed data | `docker compose -f docker-compose.dev.yml exec web python scripts/seed_db.py` |

### Generate Secrets (for production)

```bash
python -c "import os; print(os.urandom(32).hex())"
python -c "import os, base64; print(base64.b64encode(os.urandom(32)).decode())"
```

---

## API Endpoints (50 routes)

All `/api/*` endpoints (except register, verify-phone, health) require: `Authorization: Bearer <token>`

| Group | Key Endpoints | Auth |
|-------|--------------|------|
| **SOS** | `POST /api/sos` (primary voice ingress: Twilio -> KooKoo), `POST /api/sos/twilio`, `POST /api/sos/kookoo`, `POST /api/sos/trigger` (app), `GET /api/sos/status/<id>` | Webhook sig / JWT |
| **Users** | `POST /api/users/register`, `POST /api/users/verify-phone`, `GET/PUT /api/users/profile`, `DELETE /api/users/account` | None / JWT |
| **Contacts** | `GET/POST /api/contacts`, `PUT/DELETE /api/contacts/<id>` | JWT |
| **Evidence** | `POST /api/evidence/upload` (50MB max), `GET /api/evidence/<incident_id>`, `GET /api/evidence/verify/<id>` | JWT |
| **Blockchain** | `GET /api/blockchain/chain`, `GET /api/blockchain/chain/verify`, `POST /api/blockchain/anchor`, `POST /api/blockchain/genesis` | JWT / Admin |
| **FIR** | `POST /api/fir/compile/<id>`, `GET /api/fir/verify/<id>` | JWT |
| **Dashboard** | `GET /api/dashboard/stats`, `GET /api/dashboard/incidents`, `PUT /api/dashboard/incident/<id>/status` | JWT / Admin |
| **Heatmap** | `GET /api/heatmap/data`, `GET /api/heatmap/generate` | JWT |
| **NGO** | `GET/POST /api/ngo/partners`, `PUT /api/ngo/partners/<id>/verify` | JWT / Admin |
| **Simulate** | `GET /simulate-call?phone=XXXXXXXXXX` | None (dev/demo) |
| **Health** | `GET /health` | None |

---

## Deployment

### Option 1 — Student Prototype (Azure Credits Only)

Designed for students with no paid subscriptions. Uses only Azure resources + your Azure credits.

#### What this path deploys

- Azure Container App (single web app, min replicas 0)
- Azure Container Registry (stores image)
- Azure Blob Storage (evidence objects)
- SQLite-in-container DB for fast prototype demos
- Dev OTP mode enabled (`123456`) so Postman demos work immediately

#### Deploy in one command (PowerShell)

```powershell
.\azure\deploy_prototype.ps1 `
  -ResourceGroup "raksha-proto-rg" `
  -Location "centralindia" `
  -ContainerAppName "raksha-prototype" `
  -ContainerEnvName "raksha-proto-env"
```

The script automatically:
1. Creates resource group
2. Creates/reuses ACR
3. Builds and pushes Docker image in ACR
4. Creates/reuses Container Apps environment
5. Creates Storage Account + `raksha-evidence` blob container
6. Generates secrets and deploys/updates the Container App

```powershell
az containerapp show \
  --resource-group raksha-proto-rg \
  --name raksha-prototype \
  --query "properties.configuration.ingress.fqdn" -o tsv
```

```powershell
Invoke-RestMethod https://<your-fqdn>/health
```

#### Prototype cost (approximate, billed from Azure credits)

| Service | Tier | Cost |
|---------|------|------|
| Azure Container Apps (single app) | Consumption (min replicas 0) | very low for demos |
| Azure Container Registry | Basic | low |
| Azure Blob Storage | Standard LRS | very low |
| **Total** | | fully covered by Azure student credits for hackathon prototypes |

Full student setup + localhost + Postman flow: `docs/HACKATHON_BACKEND_SETUP.md`

---

### Option 2 — Production (Bicep IaC, ~$45/month)

Uses Azure Container Apps + PostgreSQL Flexible Server + Azure Cache for Redis + Key Vault.

```bash
# Fill in secrets
cp azure/params.example.json azure/params.json

# Create ACR and push image
az group create --name raksha-prod-rg --location centralindia
az acr create --resource-group raksha-prod-rg --name rakshaacr --sku Basic --admin-enabled true
az acr login --name rakshaacr
docker build -t rakshaacr.azurecr.io/raksha:latest .
docker push rakshaacr.azurecr.io/raksha:latest

# Deploy everything via Bicep
az deployment group create \
  --resource-group raksha-prod-rg \
  --template-file azure/main.bicep \
  --parameters azure/params.json

# Get outputs (URL, DB host, Redis host)
az deployment group show \
  --resource-group raksha-prod-rg \
  --name main \
  --query properties.outputs
```

#### Production cost breakdown

| Service | Tier | Cost |
|---------|------|------|
| Azure Container Apps (web + worker) | Consumption | ~$8 |
| PostgreSQL Flexible Server | Standard_B1ms | ~$15 |
| Azure Cache for Redis | Basic C0 | ~$16 |
| Container Registry | Basic | ~$5 |
| Azure Blob Storage | Standard LRS | ~$1 |
| **Total** | | **~$45/mo** |

---

### Updating After Code Changes

```bash
docker build -t yourdockerhubusername/raksha:latest .
docker push yourdockerhubusername/raksha:latest

az containerapp update --resource-group raksha-hack-rg --name raksha-web \
  --image yourdockerhubusername/raksha:latest

az containerapp update --resource-group raksha-hack-rg --name raksha-worker \
  --image yourdockerhubusername/raksha:latest
```

---

## Voice SOS — Twilio Setup

### Configure Twilio

1. Sign up at [twilio.com/try-twilio](https://twilio.com/try-twilio) — get $15.50 free credit
2. Console → Phone Numbers → Buy a Number → search India (+91) (~$1 from trial)
3. Click your number → **Voice Configuration**
4. Set **"A call comes in"** → Webhook → `https://your-app-url/api/sos`
5. Method: **HTTP POST** → Save

### Voice SOS provider options

| Provider | India Number | SMS | Free Credit |
|----------|-------------|-----|-------------|
| **Twilio** | ~₹80/mo | ✓ | $15.50 |
| **Plivo** | ~₹40/mo | ✓ | $0.90 |
| **Simulate endpoint** | Free | — | Free |

### Demo mode (no real telephony)

```bash
# Trigger a full SOS flow without any phone or Twilio account
curl "https://your-app-url/simulate-call?phone=9876543210"

# Watch it live
az containerapp logs show --resource-group raksha-hack-rg --name raksha-web --follow
```

Output:
```
[EXOTEL-SIM] 📞 Incoming call from +91*****3210
[EXOTEL-SIM]    Telecom delay  : 1.5s (simulated)
[EXOTEL-SIM] 📵 Call dropped → Status: no-answer
[EXOTEL-SIM] 🚨 Triggering SOS webhook → /api/sos
[EXOTEL]    SOS incident created: uuid-xxxx
[EXOTEL]    Dispatching alerts...
```

---

## Environment Variables

Two env files are provided:

| File | Purpose |
|------|---------|
| `.env.dev` | Local Docker dev stack (`docker-compose.dev.yml`) |
| `.env` | Production / staging reference |

Key variables:

| Variable | Required | Purpose |
|----------|----------|---------|
| `SECRET_KEY` | Yes | Flask session signing |
| `JWT_SECRET_KEY` | Yes | JWT token signing |
| `ENCRYPTION_KEY` | Yes | Base64-encoded 32-byte AES key for Aadhaar hashing |
| `DATABASE_URL` | Prod | PostgreSQL URI (SQLite in dev) |
| `SOS_VOICE_PROVIDER_ORDER` | No | Voice provider order for `/api/sos` (default: `twilio,kookoo`) |
| `REDIS_URL` | Prod | Rate limiting, OTP storage, idempotency |
| `RATELIMIT_STORAGE_URI` | Recommended | Flask-Limiter shared backend (`memory://` in prototype, Redis in prod) |
| `DEV_FIXED_OTP` | Dev only | Fixed OTP for localhost/Postman demo (`123456`) |
| `MSG91_API_KEY` | Prod | SMS alerts (OTP + emergency contacts) |
| `AZURE_STORAGE_CONNECTION_STRING` | Prod | Evidence blob storage |
| `FIREBASE_CREDENTIALS_PATH` | Prod | Push notifications |
| `SETU_CLIENT_ID` / `SETU_CLIENT_SECRET` | Prod | Aadhaar eKYC (Signzy as fallback) |
| `FLASK_ENV` | Yes | `development` / `staging` / `production` |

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
raksha/
├── app/
│   ├── __init__.py                    # App factory
│   ├── extensions.py                  # SQLAlchemy, JWT, Limiter, CORS, Mail
│   ├── api/                           # 12 route blueprints (50 endpoints)
│   │   ├── sos.py                     # SOS webhooks + app trigger + idempotency
│   │   ├── simulate.py                # /simulate-call demo endpoint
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
│   │   ├── exotel_service.py         # Incoming call webhook parser
│   │   └── kookoo_service.py         # KooKoo IVR webhook parser
│   ├── utils/
│   │   ├── retry.py                  # CircuitBreaker + @retry_with_backoff
│   │   ├── crypto.py                 # SHA-256, AES-256, HMAC
│   │   ├── decorators.py             # @admin_required, @validate_webhook_signature
│   │   ├── validators.py             # Phone, Aadhaar, UUID, email
│   │   └── helpers.py                # Pagination, SMS formatting
│   ├── templates/                     # Jinja2 (dashboard + email templates)
│   └── static/                        # CSS + JS
├── tests/                             # 91 pytest tests (14 test files)
├── azure/
│   ├── main.bicep                    # Azure Container Apps infra (Bicep)
│   ├── deploy.sh                     # One-command deployment script
│   └── params.example.json           # Deployment parameters template
├── nginx/nginx.conf                   # SSL, HTTP/2, rate limiting (self-hosted VMs only)
├── scripts/
│   ├── seed_db.py                    # Database seeder
│   ├── entrypoint.sh                 # Docker entrypoint (migrations + seed + gunicorn)
│   └── fake_exotel_webhook.py        # CLI SOS simulator
├── config.py                          # Dev / Testing / Staging / Production configs
├── wsgi.py                            # WSGI + Celery app entry point
├── Dockerfile                         # Multi-stage production build (Python 3.11)
├── docker-compose.yml                 # 5-container production orchestration
├── docker-compose.dev.yml             # 4-container dev stack
├── Makefile                           # Dev shortcuts (requires GNU make)
├── requirements.txt                   # Python dependencies
├── .env                               # Production env template
└── .env.dev                           # Dev env (used by docker-compose.dev.yml)
```

---

## Security

- **No plaintext Aadhaar** — Only HMAC-SHA256 hash stored, actual number never logged or persisted
- **Evidence integrity** — SHA-256 hash before upload, blockchain verification, tamper detection
- **Retry + circuit breaker** — All external services (SMS, email, push) have automatic retry with exponential backoff and circuit breaker protection
- **Idempotency** — SOS triggers are deduplicated via Redis (with DB fallback) to prevent duplicate alerts
- **Constant-time comparisons** — OTP and webhook signature verification use `hmac.compare_digest()`
- **Redis-backed OTP** — 5-minute TTL, 3-attempt limit, no in-memory storage in production
- **Webhook authentication** — HMAC-SHA256 signature validation on all incoming webhooks
- **Rate limiting** — Redis-backed per-endpoint limits
- **Strict CORS** — Production rejects if `CORS_ORIGINS` not configured
- **User-scoped access** — Non-admin users only see their own data
- **Abuse detection** — Velocity/pattern flags go to human review queue (never auto-disables accounts)

---

<p align="center">
  <b>RAKSHA</b> — Because safety shouldn't depend on a smartphone or internet connection.
</p>
