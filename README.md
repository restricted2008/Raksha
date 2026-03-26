# 🛡️ RAKSHA — Modern SOS Safety Platform

> **ONE MISSED CALL = ZERO COST TO USER | WORKS ON ₹500 PHONE | WORKS WITH ZERO INTERNET**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![Flask 3.0](https://img.shields.io/badge/flask-3.0-green.svg)](https://flask.palletsprojects.com)
[![Tests](https://img.shields.io/badge/tests-43%20passed-brightgreen.svg)]()
[![Security](https://img.shields.io/badge/security-audited-green.svg)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)]()

RAKSHA is a production-grade women's safety emergency response platform that enables **SOS alerts via a simple missed call** — no smartphone, no internet, no cost required. Evidence is secured on an **immutable SHA-256 blockchain** for court admissibility.

> **🔵 Latest Update (v2.1):** Security audit complete with 11 vulnerabilities fixed. Production-hardened with mandatory encryption keys, Redis-backed OTP, strict CORS, and enhanced authorization controls.

---

## 📋 Table of Contents

- [Features](#-features)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Quick Start](#-quick-start)
- [Environment Variables](#-environment-variables)
- [API Reference](#-api-reference)
- [Blockchain](#-blockchain-evidence-chain)
- [Security](#-security)
- [Production Deployment](#-production-deployment)
- [Testing](#-testing)
- [Project Structure](#-project-structure)
- [Contributing](#-contributing)

---

## ✨ Features

### Core SOS System
- **Missed Call SOS** — User dials Exotel virtual number → call auto-disconnects (zero cost) → triggers full alert chain
- **KooKoo IVR Fallback** — Redundant IVR trigger via KooKoo for failover
- **App Button Trigger** — In-app SOS button for smartphone users
- **Works on any phone** — No smartphone needed, no internet needed, no app needed

### Alert Dispatch
- **SMS Alerts** — Instant SMS to up to 5 emergency contacts via MSG91 (Textlocal fallback)
- **Email Notifications** — Detailed alerts with location to contacts and NGOs
- **Firebase Push** — Real-time push notifications to app users
- **NGO Network** — Auto-alerts to verified NGO partners in the user's region

### Evidence & Blockchain
- **Tamper-Proof Evidence** — Audio/image evidence hashed with SHA-256 before upload
- **Azure Blob Storage** — Secure, encrypted evidence storage with Microsoft-managed keys
- **Blockchain Evidence Chain** — Each evidence file is mined into an immutable hash chain (PoW difficulty=4)
- **Chain Verification** — Full chain integrity verification at any time
- **Ethereum Anchoring** — Optional public anchoring to Sepolia testnet for independent verification
- **Court-Admissible FIR** — Auto-compiled FIR packages with blockchain-verified evidence

### Safety Intelligence
- **Abuse Detection** — Velocity analysis flags repeated false triggers
- **Live Heatmap** — Anonymized incident density visualization using Folium + scikit-learn
- **Location Triangulation** — Cell tower-based location approximation

### Security
- **JWT Authentication** — Stateless token-based auth with configurable expiry
- **Aadhaar Verification** — UIDAI integration for user identity verification (HMAC-SHA256 hashed, never stored)
- **AES-256 Encryption** — Evidence encrypted at rest with mandatory encryption keys
- **Rate Limiting** — Redis-backed per-endpoint rate limiting
- **HMAC Webhook Validation** — Exotel/KooKoo webhook signatures verified with SHA-256 HMAC
- **Redis-backed OTP** — Secure OTP storage with TTL expiry (no in-memory storage)
- **Strict CORS** — Production rejects requests if CORS not properly configured
- **Authorization Controls** — User-scoped data access with admin-only sensitive endpoints
- **UUID Validation** — All ID parameters validated to prevent injection attacks

---

## 🏗 Architecture

```
User Phone (Missed Call / App)
        │
        ▼
┌─ Exotel / KooKoo Webhook ──┐
│   POST /api/sos             │ ──► Incident Created
│   POST /api/sos/kookoo      │ ──► SMS + Email + Push Alerts
└─────────────────────────────┘ ──► Blockchain Evidence Chain
        │
        ▼
┌─── Flask (Gunicorn × 4) ─────────────────────────────────┐
│  12 Blueprints │ 48 Routes │ Service Layer │ Blockchain   │
│  ┌────────────────────────────────────────────────────┐   │
│  │ Alert Service ──► MSG91 / Gmail / Firebase         │   │
│  │ Evidence Service ──► SHA-256 Hash ──► Azure Blob   │   │
│  │ Blockchain Engine ──► PoW Mining ──► Hash Chain    │   │
│  │ FIR Service ──► Court Package ──► Chain Verify     │   │
│  │ Abuse Detection ──► Velocity Analysis              │   │
│  │ Location Service ──► Cell Tower Triangulation      │   │
│  └────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────┘
        │               │              │
        ▼               ▼              ▼
  PostgreSQL 15     Redis 7      Azure Blob Storage
  (Data Store)      (Cache)        (Evidence)
        │
        ▼
  Nginx (SSL/HTTP2)  ──►  Ethereum Sepolia (optional anchor)
```

---

## 🛠 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Framework** | Flask 3.0.3, Gunicorn | Web framework + WSGI server |
| **Database** | PostgreSQL 15 (prod), SQLite (dev) | Primary data store |
| **ORM** | SQLAlchemy 2.0.35, Alembic | ORM + migrations |
| **Cache** | Redis 7 | Rate limiting, session cache |
| **Queue** | Celery 5.4 + Kombu | Async task processing |
| **Blockchain** | Custom SHA-256 PoW chain | Tamper-proof evidence ledger |
| **Ethereum** | Web3.py 7.6 + eth-account | Optional public anchoring |
| **SMS** | MSG91, Textlocal | Emergency SMS alerts |
| **Voice** | Exotel, KooKoo | Missed call detection + IVR |
| **Email** | Flask-Mail (Gmail SMTP) | Email notifications |
| **Push** | Firebase Admin SDK | Real-time push notifications |
| **Storage** | Azure Blob Storage (azure-storage-blob) | Evidence file storage |
| **Auth** | Flask-JWT-Extended, PyJWT | Token-based authentication |
| **Crypto** | cryptography (Fernet) | Sensitive data encryption |
| **Maps** | Folium, scikit-learn | Heatmap visualization |
| **Proxy** | Nginx (SSL, HTTP/2, gzip) | Reverse proxy |
| **Container** | Docker (multi-stage) | Deployment |
| **Testing** | pytest, flake8, black | Quality assurance |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Git

### 1. Clone & Install

```bash
git clone https://github.com/DaredragonDevill/MORDERN-SOS.git
cd MORDERN-SOS
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Generate required secrets:
```bash
# Flask & JWT secrets
python -c "import os; print(os.urandom(32).hex())"

# Fernet encryption key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Edit `.env` with your keys (minimum for local dev):
```dotenv
FLASK_ENV=development
SECRET_KEY=<generated-hex>
JWT_SECRET_KEY=<different-generated-hex>
ENCRYPTION_KEY=<fernet-key>
```

### 3. Run

```bash
python wsgi.py
```

App launches at **http://127.0.0.1:5000**

### 4. Seed Sample Data

```bash
python scripts/seed_db.py
```

Creates 4 users, 3 contacts, 4 NGOs, 5 incidents, and blockchain genesis block.

---

## ☁️ Azure Blob Storage Setup

RAKSHA uses Azure Blob Storage for secure, encrypted evidence file storage.

### Create Azure Resources

```bash
# 1. Create resource group
az group create --name raksha-rg --location centralindia

# 2. Create storage account
az storage account create \
  --name rakshastg \
  --resource-group raksha-rg \
  --location centralindia \
  --sku Standard_LRS \
  --encryption-services blob

# 3. Create container
az storage container create \
  --name raksha-evidence \
  --account-name rakshastg \
  --public-access off

# 4. Get connection string
az storage account show-connection-string \
  --name rakshastg \
  --resource-group raksha-rg \
  --output tsv
```

### Configure in `.env`

```bash
# Azure Blob Storage (required for evidence uploads)
AZURE_STORAGE_CONNECTION_STRING="DefaultEndpointsProtocol=https;AccountName=rakshastg;AccountKey=...;EndpointSuffix=core.windows.net"
AZURE_STORAGE_CONTAINER=raksha-evidence
```

**Features:**
- ✅ Microsoft-managed encryption (automatic)
- ✅ Private blob access (not publicly accessible)
- ✅ SHA-256 integrity verification via blockchain
- ✅ 22% cheaper than AWS S3
- ✅ Seamless integration with evidence verification

---

## 🔐 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | **Yes** | Flask secret key (64-char hex) |
| `JWT_SECRET_KEY` | **Yes** | JWT signing key (64-char hex) |
| `DATABASE_URL` | **Yes (prod)** | PostgreSQL URI. SQLite used in dev |
| `REDIS_URL` | **Yes (prod)** | Redis URI for rate limiting + cache |
| `ENCRYPTION_KEY` | **Yes** | Fernet key for data encryption |
| `EXOTEL_SID` | **Yes** | Exotel account SID |
| `EXOTEL_TOKEN` | **Yes** | Exotel API token |
| `EXOTEL_VIRTUAL_NUMBER` | **Yes** | Virtual number for missed calls |
| `MSG91_API_KEY` | **Yes** | MSG91 SMS API key |
| `SMTP_USERNAME` | **Yes** | Gmail address for email alerts |
| `SMTP_PASSWORD` | **Yes** | Gmail app password |
| `AZURE_STORAGE_CONNECTION_STRING` | **Yes** | Azure Blob Storage connection string |
| `AZURE_STORAGE_CONTAINER` | No | Container name (default: `raksha-evidence`) |
| `BLOCKCHAIN_ENABLED` | No | Enable blockchain (default: `true`) |
| `BLOCKCHAIN_DIFFICULTY` | No | PoW difficulty (default: `4`) |
| `ETHEREUM_RPC_URL` | No | Infura/Alchemy RPC for anchoring |
| `ETHEREUM_PRIVATE_KEY` | No | Wallet key for Ethereum txns |
| `KOOKOO_API_KEY` | No | KooKoo IVR fallback |
| `TEXTLOCAL_API_KEY` | No | Textlocal SMS fallback |
| `FIREBASE_CREDENTIALS_PATH` | No | Firebase service account JSON |
| `NGO_ALERT_EMAILS` | No | Comma-separated NGO emails |

See [.env.example](.env.example) for the full template.

---

## 📡 API Reference

### Authentication
All `/api/*` endpoints (except register, verify-phone, health) require a JWT token:
```
Authorization: Bearer <token>
```

### Endpoints (48 total)

#### SOS — `/api/sos`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/sos` | Exotel signature | Exotel missed-call webhook |
| POST | `/api/sos/kookoo` | API key | KooKoo IVR fallback webhook |
| GET | `/api/sos/status/<id>` | JWT | Get incident status |

#### Users — `/api/users`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/users/register` | None | Register (phone + Aadhaar) |
| POST | `/api/users/verify-phone` | None | Verify OTP → get JWT |
| GET | `/api/users/profile` | JWT | Get user profile |
| PUT | `/api/users/profile` | JWT | Update profile |
| DELETE | `/api/users/account` | JWT | Deactivate account |

#### Contacts — `/api/contacts`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/contacts` | JWT | List emergency contacts |
| POST | `/api/contacts` | JWT | Add contact (max 5) |
| PUT | `/api/contacts/<id>` | JWT | Update contact |
| DELETE | `/api/contacts/<id>` | JWT | Remove contact |

#### Evidence — `/api/evidence`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/evidence/upload` | JWT | Upload evidence (50MB max) |
| GET | `/api/evidence/<incident_id>` | JWT | List incident evidence |
| GET | `/api/evidence/verify/<id>` | JWT | Verify SHA-256 integrity |

#### Blockchain — `/api/blockchain`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/blockchain/chain` | JWT | Get full chain (paginated) |
| GET | `/api/blockchain/chain/verify` | JWT | Verify chain integrity |
| GET | `/api/blockchain/chain/stats` | JWT | Chain statistics |
| GET | `/api/blockchain/block/<index>` | JWT | Get block by index |
| POST | `/api/blockchain/evidence/<id>/verify` | JWT | Verify evidence on-chain |
| GET | `/api/blockchain/incident/<id>/chain` | JWT | Incident evidence chain |
| POST | `/api/blockchain/anchor` | Admin | Anchor to Ethereum |
| POST | `/api/blockchain/genesis` | Admin | Initialize genesis block |

#### FIR — `/api/fir`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/fir/compile/<id>` | JWT | Compile court-admissible FIR |
| GET | `/api/fir/verify/<id>` | JWT | Verify all evidence for FIR |

#### Dashboard — `/api/dashboard`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/dashboard/stats` | JWT | Dashboard statistics |
| GET | `/api/dashboard/incidents` | JWT | List incidents (paginated) |
| GET | `/api/dashboard/incident/<id>` | JWT | Incident detail |
| PUT | `/api/dashboard/incident/<id>/status` | Admin | Update incident status |
| GET | `/api/dashboard/abuse-flags` | JWT | List abuse flags |
| PUT | `/api/dashboard/abuse-flags/<id>/review` | Admin | Review flag |

#### Heatmap — `/api/heatmap`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/heatmap/data` | JWT | Anonymized heatmap data |
| GET | `/api/heatmap/generate` | JWT | Generate Folium heatmap |

#### NGO — `/api/ngo`
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/ngo/partners` | JWT | List NGO partners |
| POST | `/api/ngo/partners` | JWT | Register NGO |
| PUT | `/api/ngo/partners/<id>/verify` | Admin | Verify NGO |
| GET | `/api/ngo/alerts` | JWT | NGO alert logs |

#### Health
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | None | System health check |

#### Pages (HTML)
| Path | Description |
|------|-------------|
| `/` | Login page |
| `/dashboard` | Main dashboard |
| `/incidents` | Incident list |
| `/heatmap` | Live heatmap |
| `/evidence` | Evidence vault |
| `/partners` | NGO partners |
| `/blockchain` | Blockchain explorer |
| `/abuse-flags` | Abuse moderation |

---

## ⛓ Blockchain Evidence Chain

### How It Works

1. **Evidence Upload** → SHA-256 hash computed from raw file bytes
2. **Block Mining** → Proof-of-work mines a new block (find nonce where `SHA-256(block)` starts with `0000`)
3. **Chain Linkage** → Each block stores `previous_hash` of the prior block
4. **Verification** → Recompute every hash + check linkage = tamper detection
5. **Ethereum Anchor** (optional) → Store block hash on Sepolia for public proof

### Block Structure

```json
{
  "block_index": 1,
  "timestamp": "2026-03-04T12:00:00.000000",
  "evidence_hash": "a3f2b8c9...",    // SHA-256 of evidence file
  "previous_hash": "0000a03b...",     // Previous block's hash
  "block_hash": "00003f2a...",        // This block's mined hash
  "nonce": 42851,                     // PoW nonce
  "status": "confirmed",
  "tx_hash": "0x..."                  // Ethereum tx (if anchored)
}
```

### Verification API

```bash
# Verify full chain
curl -H "Authorization: Bearer $TOKEN" http://localhost:5000/api/blockchain/chain/verify

# Verify single evidence
curl -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"hash": "a3f2b8c9..."}' \
  http://localhost:5000/api/blockchain/evidence/EVD_001/verify
```

---

## 🔒 Security

### Security Audit (v2.1)

RAKSHA has undergone a comprehensive security audit with **11 vulnerabilities identified and fixed**:

#### Critical Fixes
| Issue | Risk | Fix |
|-------|------|-----|
| In-memory OTP storage | Data loss on restart, no TTL | Redis-backed storage with 5-min TTL |
| Missing FIR authorization | Users could access others' FIR data | Owner verification on all FIR endpoints |
| Static HMAC fallback pepper | Weak Aadhaar hashing | `ENCRYPTION_KEY` now required (no fallback) |

#### High Severity Fixes
| Issue | Risk | Fix |
|-------|------|-----|
| Dashboard exposes all incidents | Privacy breach | Non-admin users only see their own incidents |
| CORS wildcard fallback | Cross-origin attacks | Production rejects if `CORS_ORIGINS` not set |
| Exotel signature bypass | Unauthenticated webhooks | Production rejects if `EXOTEL_TOKEN` not set |
| Abuse flags visible to all | Sensitive data exposure | Changed to admin-only endpoint |
| Missing UUID validation | SQL errors / injection | All ID params validated |

#### Medium Severity Fixes
| Issue | Fix |
|-------|-----|
| NGO registration spam | Rate limit reduced to 5/min |
| Inconsistent pagination | Max 100 items enforced |

### Production Security Checklist

Before deploying to production, ensure these are configured:

```bash
# Required - App will fail/reject requests without these
ENCRYPTION_KEY=<32-byte-base64-key>     # Aadhaar hashing (REQUIRED)
EXOTEL_TOKEN=<your-token>               # Webhook auth (REQUIRED in prod)
CORS_ORIGINS=https://yourdomain.com     # No wildcards allowed
REDIS_URL=redis://:password@host:6379   # OTP + rate limiting
JWT_SECRET_KEY=<64-char-hex>            # Token signing
SECRET_KEY=<64-char-hex>                # Flask sessions
```

### Security Features

- **No plaintext Aadhaar** — Only HMAC-SHA256 hash stored
- **Evidence integrity** — SHA-256 hash computed before upload, verified via blockchain
- **Tamper detection** — Full blockchain verification catches any modified evidence
- **Constant-time comparisons** — OTP and signature verification use `hmac.compare_digest()`
- **Path traversal protection** — Filename sanitization on uploads
- **Rate limiting** — Redis-backed limits on all endpoints
- **Secure cookies** — `HttpOnly`, `Secure`, `SameSite=Lax` in production

---

## 🐳 Production Deployment

### Docker Compose (5 containers)

```bash
# 1. Set production secrets in .env
cp .env.example .env
# Edit with production values...

# 2. SSL certificates
mkdir certs
# Self-signed (testing):
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout certs/key.pem -out certs/cert.pem
# Production: use Let's Encrypt / certbot

# 3. Launch
docker-compose up -d --build

# 4. Verify
curl https://your-domain.com/health
```

### Container Overview

| Container | Image | Port | Resources |
|-----------|-------|------|-----------|
| `raksha_web` | Python 3.11 + Gunicorn | 5000 | 512MB / 1 CPU |
| `raksha_celery` | Same image, Celery worker | — | 256MB |
| `raksha_db` | PostgreSQL 15 Alpine | 5432 | 256MB |
| `raksha_redis` | Redis 7 Alpine | 6379 | 128MB |
| `raksha_nginx` | Nginx Alpine | 80, 443 | — |

### Nginx Features
- SSL/TLS with HTTP/2
- Gzip compression
- Rate limiting zones (API: 30/s, SOS: 60/s, Blockchain: 20/m)
- Static file serving
- Auto HTTP → HTTPS redirect

---

## 🧪 Testing

```bash
# Run all 43 tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_blockchain.py -v

# Lint check
python -m flake8 app/ scripts/ tests/ --max-line-length=120

# Format check
python -m black --check app/

# Test with coverage
python -m pytest tests/ --cov=app --cov-report=term-missing
```

### Test Suite (43 tests)

| File | Tests | Covers |
|------|-------|--------|
| `test_blockchain.py` | 16 | Genesis, chaining, verification, tampering, API |
| `test_users.py` | 6 | Registration, profile, auth |
| `test_contacts.py` | 4 | CRUD, validation, auth |
| `test_sos.py` | 4 | Webhook, validation, status |
| `test_crypto.py` | 5 | SHA-256, AES encrypt/decrypt, key requirements |
| `test_validators.py` | 5 | Phone, Aadhaar, sanitization |
| `test_abuse_detection.py` | 2 | Velocity analysis |
| `test_health.py` | 1 | Health endpoint |

---

## 📁 Project Structure

```
MORDERN-SOS/
├── app/
│   ├── __init__.py              # App factory + blockchain init
│   ├── extensions.py            # Flask extensions (db, jwt, limiter)
│   ├── api/
│   │   ├── __init__.py          # Blueprint registration (12 blueprints)
│   │   ├── blockchain.py        # Blockchain REST API (8 endpoints)
│   │   ├── contacts.py          # Emergency contacts CRUD
│   │   ├── dashboard.py         # Dashboard stats + management
│   │   ├── evidence.py          # Evidence upload + verification
│   │   ├── fir.py               # FIR compilation + verification
│   │   ├── health.py            # Health check (DB, blockchain, Redis)
│   │   ├── heatmap.py           # Anonymized incident heatmap
│   │   ├── ngo.py               # NGO partner management
│   │   ├── sos.py               # SOS webhook (Exotel + KooKoo)
│   │   ├── users.py             # User registration + auth
│   │   └── views.py             # HTML template routes
│   ├── models/
│   │   ├── blockchain.py        # EvidenceBlock + AuditLog models
│   │   ├── incident.py          # Incident + status enums
│   │   ├── evidence.py          # Evidence + type enums
│   │   ├── user.py              # User model
│   │   ├── contact.py           # EmergencyContact model
│   │   ├── ngo_partner.py       # NgoPartner + OrganizationType
│   │   ├── abuse_flag.py        # AbuseFlag model
│   │   └── alert_log.py         # Alert log model
│   ├── services/
│   │   ├── blockchain_service.py # SHA-256 PoW chain engine
│   │   ├── evidence_service.py   # Hash + upload + chain
│   │   ├── alert_service.py      # SMS + email dispatch
│   │   ├── fir_service.py        # FIR compilation
│   │   ├── abuse_detection_service.py # Velocity analysis
│   │   ├── heatmap_service.py    # Folium map generation
│   │   ├── sms_service.py        # MSG91 / Textlocal
│   │   ├── email_service.py      # SMTP email
│   │   ├── storage_service.py    # Azure Blob upload/download
│   │   ├── location_service.py   # Cell tower location
│   │   ├── exotel_service.py     # Exotel API
│   │   ├── kookoo_service.py     # KooKoo API
│   │   └── aadhaar_service.py    # UIDAI verification
│   ├── templates/dashboard/      # Jinja2 HTML templates
│   ├── static/                   # CSS + JS assets
│   └── utils/
│       ├── crypto.py             # SHA-256, AES-256 helpers
│       ├── decorators.py         # @admin_required, @validate_exotel
│       ├── helpers.py            # Pagination, SMS formatting
│       └── validators.py         # Phone, Aadhaar, UUID validation
├── tests/                        # 43 pytest tests
├── scripts/seed_db.py            # Database seeder
├── config.py                     # Multi-env configuration
├── wsgi.py                       # WSGI entry point
├── Dockerfile                    # Multi-stage production build
├── docker-compose.yml            # 5-container orchestration
├── nginx/nginx.conf              # SSL + HTTP/2 + rate limiting
├── requirements.txt              # 33 Python packages
└── .env.example                  # Environment variable template
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit changes: `git commit -m "feat: add my feature"`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

### Commit Convention
- `feat:` — New feature
- `fix:` — Bug fix
- `docs:` — Documentation
- `test:` — Tests
- `refactor:` — Code restructure

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  <b>RAKSHA</b> — Because safety shouldn't depend on a smartphone or internet connection.
</p>