# RAKSHA SOS Platform — Architecture

## Core Principle
**ONE MISSED CALL = ZERO COST TO USER**

The victim dials a free virtual number (Exotel/KooKoo). The call is auto-rejected (missed call). The platform triggers an SOS with zero data cost to the victim.

## Components

### Trigger Layer
- **Exotel Virtual Number**: Primary missed-call detection
- **KooKoo IVR**: Fallback missed-call detection

### Processing Layer (< 1 second response)
- Flask webhook endpoint receives call notification
- Incident record created immediately
- Background thread dispatches alerts

### Alert Layer (< 5 seconds)
- SMS via MSG91 → Textlocal fallback
- Email via SMTP (Flask-Mail)
- Push notifications via Firebase

### Evidence Layer
- SHA-256 hash computed BEFORE upload
- Files stored in Azure Blob Storage (Microsoft-managed encryption)
- Hash stored in DB for court admissibility
- Blockchain evidence chain for tamper-proof verification

### Privacy
- Aadhaar numbers: SHA-256 hash only, NEVER stored
- Evidence: AES-256-CBC encrypted at rest
- Cell tower → approximate zone only (no GPS tracking)

### Abuse Detection
- Velocity: > 5 SOS in 10 minutes → flag for human review
- Daily volume: > 40 SOS in 24 hours → flag for human review
- Multi-location: > 3 distinct zones in 1 hour → flag for human review
- **CRITICAL: Flags go to human review queue ONLY, NEVER auto-disable user**

## Tech Stack
- **Backend**: Python 3.11 + Flask 3.0
- **DB**: PostgreSQL 15 (SQLite for dev)
- **Cache**: Redis 7
- **SMS**: MSG91 → Textlocal
- **Storage**: Azure Blob Storage
- **Blockchain**: SHA-256 hash chain with optional Ethereum anchoring
- **Maps**: Folium HeatMap
- **Container**: Docker + Nginx
