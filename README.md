# RAKSHA 🛡️
### One Missed Call. Zero Cost. No Internet.

RAKSHA is an emergency SOS platform built for women and children across India. The core idea is simple: a single missed call from any phone — including a ₹500 feature phone with no internet — triggers a full emergency response chain.

No app. No unlocking. No tapping through screens under duress. Just one call that drops.

---

## The Problem

India records 4,48,211 crimes against women and children annually (NCRB 2023). Every existing SOS solution — 112, SafetiPin, Nirbhaya app — requires a smartphone, an active internet connection, and the mental bandwidth to open and navigate an app. That's three things you don't have in a real emergency.

Over 60% of rural women use basic feature phones. None of these solutions work for them.

---

## How It Works

```
User dials Raksha number → drops the call (missed call, free on any network)
        ↓
Webhook fires → incident created with GPS/cell-tower location
        ↓
Alerts sent in parallel:
  → SMS to 2 emergency contacts
  → Email alert
  → Firebase push notification
  → Verified NGO partner notified
        ↓
Evidence hashed (SHA-256) → recorded on blockchain
        ↓
Court-ready FIR package compiled (IT Act 2000, §65B compliant)
```

Total trigger-to-alert time: **under 10 seconds.**

---

## Key Features

**Missed Call SOS** — Works on any GSM phone. Zero data. Zero cost to the user. Exotel + KooKoo IVR as redundant trigger providers.

**Blockchain Evidence Chain** — Every piece of evidence is SHA-256 hashed and recorded in a PoW chain (difficulty=4). Optionally anchored to Ethereum Sepolia testnet for public, independent verification.

**Court-Ready FIR** — Auto-compiled FIR package with blockchain hash, Ethereum tx, GPS coordinates, and a full audit log. Exported as PDF. Admissible under IT Act 2000 §65B.

**Multi-Channel Alerts** — SMS (MSG91 + Textlocal fallback), Gmail SMTP, Firebase push, and NGO email — all dispatched simultaneously with retry + circuit breaker protection.

**Safety Heatmap** — Anonymized incident density maps built with Folium + scikit-learn for urban planning and policing.

**Aadhaar Verification** — UIDAI-integrated identity verification via Setu DigiLocker. Actual Aadhaar number is never stored — only an HMAC-SHA256 hash.

**Role-Based Dashboards** — Separate portals for Police, Government, and NGO partners with live incident tracking, case assignment, and evidence access.

---

## Tech Stack

```
Backend     Flask 3.0 + Gunicorn (Python 3.11)
Database    PostgreSQL 15
Cache       Redis 7
Queue       Celery 5.4 (async alert dispatch)
Storage     Azure Blob Storage (evidence files)
Infra       Docker (5-container stack) + Nginx SSL/HTTP2
Telecom     Exotel / KooKoo (missed call trigger), MSG91 / Textlocal (SMS)
Push        Firebase FCM
Blockchain  SHA-256 PoW (custom) + Ethereum Sepolia (optional anchor)
Maps        Folium + scikit-learn
```

---

## Project Structure

```
raksha/
├── app/
│   ├── api/          # 50 REST endpoints across 12 blueprints
│   ├── models/       # 10 SQLAlchemy models
│   ├── services/     # Alert, blockchain, evidence, FIR, heatmap logic
│   ├── utils/        # Retry/circuit breaker, crypto, validators
│   └── templates/    # Dashboards + email templates
├── tests/            # 91 pytest tests (14 test files)
├── azure/            # Bicep IaC for production deployment
├── scripts/          # DB seeder, entrypoint, SOS simulator
├── docker-compose.dev.yml
├── docker-compose.yml
└── requirements.txt
```

---

## API Overview

| Group | Key Routes |
|-------|-----------|
| SOS | `POST /api/sos` · `POST /api/sos/trigger` · `GET /api/sos/status/<id>` |
| Users | `POST /api/users/register` · `GET/PUT /api/users/profile` |
| Evidence | `POST /api/evidence/upload` · `GET /api/evidence/verify/<id>` |
| Blockchain | `GET /api/blockchain/chain` · `POST /api/blockchain/anchor` |
| FIR | `POST /api/fir/compile/<id>` · `GET /api/fir/verify/<id>` |
| Heatmap | `GET /api/heatmap/data` · `GET /api/heatmap/generate` |
| Demo | `GET /simulate-call?phone=XXXXXXXXXX` |

All `/api/*` routes except register and health require `Authorization: Bearer <token>`.

---

## Quick Start (Docker)

```bash
git clone https://github.com/restricted2008/Raksha.git
cd Raksha
docker compose -f docker-compose.dev.yml up --build
```

App runs at `http://localhost:5000`. No API keys needed — all external services degrade gracefully in dev mode.

Simulate an SOS without a real phone:
```bash
curl "http://localhost:5000/simulate-call?phone=9876543210"
```

Run the test suite:
```bash
docker compose -f docker-compose.dev.yml exec web python -m pytest tests/ -v
```

---

## Test Coverage

| File | Tests | Covers |
|------|-------|--------|
| `test_blockchain.py` | 16 | Genesis, chaining, tampering, API |
| `test_retry.py` | 10 | Circuit breaker, backoff |
| `test_volunteer.py` | 9 | Geo-query, Haversine distance |
| `test_location_service.py` | 9 | Tower lookup, fallback |
| `test_aadhaar_service.py` | 7 | Setu/Signzy mock, OTP flow |
| `test_notification_service.py` | 7 | FCM push, volunteer alerts |
| `test_idempotency.py` | 6 | SOS dedup, webhook validation |
| `test_users.py` | 6 | Registration, auth |
| `test_crypto.py` | 5 | SHA-256, AES-256 |
| `test_validators.py` | 5 | Phone, Aadhaar, sanitization |
| **Total** | **91** | |

---

## Security Notes

- Aadhaar numbers are never stored — only HMAC-SHA256 hash
- All evidence is SHA-256 hashed before upload
- Webhook signatures validated via HMAC-SHA256
- SOS triggers are deduplicated via Redis to prevent double-alerts
- OTP verification uses `hmac.compare_digest()` (constant-time)
- Abuse detection flags go to human review — no auto-account disabling

---

## Business Model

| Customer | Revenue Stream |
|----------|---------------|
| Government / State Police | MoU + per-incident licensing (Nirbhaya Fund) |
| NGOs | SaaS subscription — dashboard + heatmap API |
| Legal Aid Councils | Pay-per-FIR package generation |
| Urban Planners | Anonymized safety data licensing |

Pricing: ₹10–₹20 per active user/month for institutions.

---

## Tracks & SDGs

**Hackathon Tracks:** Blockchain for Impact · Smart Infrastructure · IoT for Sustainability · Defence & National Security · Creative Tech Solutions

**SDG 9:** Industry, Innovation and Infrastructure (Open Innovation)

---

## Team

**PowerRangers** — Maharaja Surajmal Institute, New Delhi

- Nishkarsh Jain (Team Lead)
- Arnav Sharma
- Kush Bhutani
- Kanika

---

*Built for Graph-e-thon 3.0 · Graphic Era University, Dehradun*

---

**RAKSHA — Because safety shouldn't depend on a smartphone.**
