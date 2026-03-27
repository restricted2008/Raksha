# 📚 RAKSHA API Documentation

Complete API reference for the RAKSHA SOS platform.

**Base URL:** `https://api.raksha-sos.org` (Production) | `http://localhost:5000` (Development)

---

## 📋 Table of Contents

1. [Authentication](#authentication)
2. [Users API](#users-api)
3. [SOS API](#sos-api)
4. [Contacts API](#contacts-api)
5. [Evidence API](#evidence-api)
6. [Blockchain API](#blockchain-api)
7. [Dashboard API](#dashboard-api)
8. [FIR API](#fir-api)
9. [NGO API](#ngo-api)
10. [Health API](#health-api)
11. [Error Codes](#error-codes)
12. [Rate Limits](#rate-limits)
13. [Webhooks](#webhooks)

---

## Authentication

RAKSHA uses JWT (JSON Web Tokens) for authentication.

### Getting a Token

1. Register a user
2. Request OTP verification
3. Verify OTP to receive JWT token

### Using the Token

Include the token in the `Authorization` header:

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### Token Expiry

- Access tokens expire in **1 hour** (configurable via `JWT_ACCESS_TOKEN_EXPIRES`)
- Request a new token by verifying OTP again

---

## Users API

### Register User

Create a new user account.

```http
POST /api/users/register
Content-Type: application/json

{
  "name": "Priya Sharma",
  "phone": "+919876543210",
  "aadhaar": "123456789012"  // Optional, 12 digits
}
```

**Response (201 Created):**
```json
{
  "message": "User registered successfully",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Priya Sharma",
    "phone": "+919876543210",
    "is_verified": false,
    "is_active": true,
    "created_at": "2026-03-26T10:30:00Z",
    "updated_at": "2026-03-26T10:30:00Z"
  }
}
```

**Error Responses:**
- `400` - Invalid phone number or Aadhaar format
- `409` - Phone number already registered

---

### Verify Phone (OTP Login)

Verify phone number with OTP and receive JWT token.

```http
POST /api/users/verify-phone
Content-Type: application/json

{
  "phone": "+919876543210",
  "otp": "123456"
}
```

**Response (200 OK):**
```json
{
  "message": "Phone verified successfully",
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Priya Sharma",
    "phone": "+919876543210",
    "is_verified": true
  }
}
```

**Rate Limit:** 5 requests/minute

---

### Get Profile

Get current user's profile.

```http
GET /api/users/profile
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Priya Sharma",
  "phone": "+919876543210",
  "is_verified": true,
  "is_active": true,
  "created_at": "2026-03-26T10:30:00Z",
  "updated_at": "2026-03-26T10:30:00Z"
}
```

---

### Update Profile

Update user profile.

```http
PUT /api/users/profile
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "Priya S. Sharma"
}
```

**Response (200 OK):** Updated user object

---

### Delete Account

Soft delete user account.

```http
DELETE /api/users/account
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "message": "Account deleted successfully"
}
```

---

## SOS API

### Trigger SOS

Trigger an emergency SOS alert.

```http
POST /api/sos/trigger
Authorization: Bearer <token>
Content-Type: application/json

{
  "latitude": 19.0760,
  "longitude": 72.8777,
  "accuracy": 10.5,
  "trigger_method": "button"  // button, shake, power, voice, widget, missed_call
}
```

**Response (201 Created):**
```json
{
  "message": "SOS triggered successfully",
  "incident_id": "660e8400-e29b-41d4-a716-446655440001",
  "status": "active",
  "alerts_sent": {
    "sms": 3,
    "email": 2,
    "push": 1
  },
  "blockchain_hash": "0000abc123..."
}
```

**Actions Triggered:**
1. Creates incident record
2. Records on blockchain
3. Sends SMS to emergency contacts
4. Sends email to registered NGOs
5. Notifies nearby responders

---

### Exotel Webhook (Missed Call SOS)

Webhook endpoint for Exotel missed call notifications.

```http
POST /api/sos/exotel-webhook
X-Exotel-Signature: <hmac-signature>
Content-Type: application/json

{
  "CallSid": "unique-call-id",
  "From": "+919876543210",
  "To": "+911800123456",
  "Status": "missed",
  "Direction": "incoming",
  "StartTime": "2026-03-26T10:30:00Z"
}
```

**Response (200 OK):**
```json
{
  "message": "SOS processed",
  "incident_id": "660e8400-e29b-41d4-a716-446655440001"
}
```

---

### Get Incident Status

Get status of an SOS incident.

```http
GET /api/sos/incident/{incident_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "id": "660e8400-e29b-41d4-a716-446655440001",
  "status": "responding",
  "trigger_method": "button",
  "latitude": 19.0760,
  "longitude": 72.8777,
  "created_at": "2026-03-26T10:30:00Z",
  "responded_at": "2026-03-26T10:35:00Z",
  "resolved_at": null,
  "responders": [
    {
      "type": "police",
      "name": "Mumbai Police",
      "eta_minutes": 5
    }
  ]
}
```

---

### Update Incident Location

Update location during active incident.

```http
PUT /api/sos/incident/{incident_id}/location
Authorization: Bearer <token>
Content-Type: application/json

{
  "latitude": 19.0765,
  "longitude": 72.8780,
  "accuracy": 8.0
}
```

---

## Contacts API

### List Contacts

Get all emergency contacts.

```http
GET /api/contacts
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "contacts": [
    {
      "id": "770e8400-e29b-41d4-a716-446655440002",
      "name": "Mom",
      "phone": "+919123456789",
      "relationship": "family",
      "is_primary": true,
      "created_at": "2026-03-26T10:30:00Z"
    },
    {
      "id": "770e8400-e29b-41d4-a716-446655440003",
      "name": "Best Friend",
      "phone": "+919234567890",
      "relationship": "friend",
      "is_primary": false,
      "created_at": "2026-03-26T10:31:00Z"
    }
  ],
  "total": 2
}
```

---

### Add Contact

Add a new emergency contact.

```http
POST /api/contacts
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "Sister",
  "phone": "+919345678901",
  "relationship": "family",
  "is_primary": false
}
```

**Response (201 Created):**
```json
{
  "message": "Contact added successfully",
  "contact": {
    "id": "770e8400-e29b-41d4-a716-446655440004",
    "name": "Sister",
    "phone": "+919345678901",
    "relationship": "family",
    "is_primary": false,
    "created_at": "2026-03-26T10:32:00Z"
  }
}
```

**Relationships:** `family`, `friend`, `colleague`, `neighbor`, `other`

---

### Update Contact

```http
PUT /api/contacts/{contact_id}
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "Elder Sister",
  "is_primary": true
}
```

---

### Delete Contact

```http
DELETE /api/contacts/{contact_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "message": "Contact deleted successfully"
}
```

---

## Evidence API

### Upload Evidence

Upload evidence file (audio, video, image) for an incident.

```http
POST /api/evidence/upload
Authorization: Bearer <token>
Content-Type: multipart/form-data

incident_id: 660e8400-e29b-41d4-a716-446655440001
type: audio  // audio, video, image, document
file: <binary>
```

**Response (201 Created):**
```json
{
  "message": "Evidence uploaded successfully",
  "evidence": {
    "id": "880e8400-e29b-41d4-a716-446655440005",
    "incident_id": "660e8400-e29b-41d4-a716-446655440001",
    "type": "audio",
    "filename": "recording_20260326_103500.mp3",
    "size_bytes": 1048576,
    "sha256_hash": "abc123def456...",
    "blockchain_hash": "0000xyz789...",
    "created_at": "2026-03-26T10:35:00Z"
  }
}
```

**Limits:**
- Max file size: 50MB
- Supported formats: mp3, mp4, m4a, jpg, png, pdf

---

### Get Evidence

```http
GET /api/evidence/{evidence_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "id": "880e8400-e29b-41d4-a716-446655440005",
  "incident_id": "660e8400-e29b-41d4-a716-446655440001",
  "type": "audio",
  "filename": "recording_20260326_103500.mp3",
  "size_bytes": 1048576,
  "sha256_hash": "abc123def456...",
  "blockchain_hash": "0000xyz789...",
  "download_url": "https://storage.../evidence/...",
  "url_expires_at": "2026-03-26T11:35:00Z",
  "created_at": "2026-03-26T10:35:00Z"
}
```

---

### List Incident Evidence

```http
GET /api/evidence/incident/{incident_id}
Authorization: Bearer <token>
```

---

## Blockchain API

### Get Chain

Get blockchain records with pagination.

```http
GET /api/blockchain/chain?page=1&per_page=50
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "items": [
    {
      "id": "167123ff-409b-4628-9e64-339a0630a8f1",
      "block_index": 0,
      "block_hash": "00006dd853c03f28...",
      "previous_hash": "0000000000000000...",
      "evidence_hash": "12b2da69509c3432...",
      "evidence_id": null,
      "incident_id": null,
      "nonce": 106555,
      "mined_by": "raksha-genesis",
      "status": "confirmed",
      "timestamp": "2026-03-26T10:00:00Z",
      "created_at": "2026-03-26T10:00:00Z"
    }
  ],
  "total": 1,
  "pages": 1,
  "current_page": 1,
  "per_page": 50,
  "has_next": false,
  "has_prev": false
}
```

---

### Verify Chain

Verify blockchain integrity.

```http
GET /api/blockchain/verify
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "valid": true,
  "blocks_verified": 42,
  "last_block_hash": "0000abc123...",
  "verification_time_ms": 156
}
```

---

### Get Chain Stats

```http
GET /api/blockchain/stats
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "total_blocks": 42,
  "genesis_block_hash": "00006dd853c03f28...",
  "latest_block_hash": "0000abc123...",
  "total_evidence_records": 38,
  "chain_valid": true,
  "difficulty": 4
}
```

---

### Verify Evidence

Verify a specific evidence record against blockchain.

```http
POST /api/blockchain/verify/{evidence_id}
Authorization: Bearer <token>
Content-Type: application/json

{
  "hash": "abc123def456..."  // Optional, auto-computed if not provided
}
```

**Response (200 OK):**
```json
{
  "verified": true,
  "evidence_id": "880e8400-e29b-41d4-a716-446655440005",
  "stored_hash": "abc123def456...",
  "computed_hash": "abc123def456...",
  "block_index": 15,
  "block_hash": "0000xyz789...",
  "timestamp": "2026-03-26T10:35:00Z"
}
```

---

## Dashboard API

### Get Incidents

Get incidents (admin sees all, users see only their own).

```http
GET /api/dashboard/incidents?page=1&per_page=20&status=active
Authorization: Bearer <token>
```

**Query Parameters:**
- `page` - Page number (default: 1)
- `per_page` - Items per page (default: 20, max: 100)
- `status` - Filter by status: active, responding, resolved, all

**Response (200 OK):**
```json
{
  "items": [
    {
      "id": "660e8400-e29b-41d4-a716-446655440001",
      "user": {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "name": "Priya Sharma",
        "phone": "+919876543210"
      },
      "status": "active",
      "trigger_method": "button",
      "latitude": 19.0760,
      "longitude": 72.8777,
      "created_at": "2026-03-26T10:30:00Z"
    }
  ],
  "total": 1,
  "pages": 1,
  "current_page": 1
}
```

---

### Get Dashboard Stats

Admin only - get overall statistics.

```http
GET /api/dashboard/stats
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "total_users": 1500,
  "active_users": 1200,
  "total_incidents": 450,
  "active_incidents": 3,
  "resolved_incidents": 440,
  "total_evidence_files": 2100,
  "blockchain_blocks": 2150,
  "response_time_avg_minutes": 4.5
}
```

---

### Update Incident Status

Admin/Responder only.

```http
PUT /api/dashboard/incident/{incident_id}/status
Authorization: Bearer <token>
Content-Type: application/json

{
  "status": "responding",
  "notes": "Police dispatched"
}
```

---

## FIR API

### Compile FIR

Generate FIR document for an incident.

```http
POST /api/fir/compile/{incident_id}
Authorization: Bearer <token>
```

**Response (200 OK):**
```json
{
  "fir_data": {
    "incident_id": "660e8400-e29b-41d4-a716-446655440001",
    "complainant": {
      "name": "Priya Sharma",
      "phone": "+919876543210"
    },
    "incident_details": {
      "date": "2026-03-26",
      "time": "10:30:00",
      "location": {
        "latitude": 19.0760,
        "longitude": 72.8777,
        "address": "Near Marine Drive, Mumbai"
      }
    },
    "evidence_summary": {
      "audio_files": 2,
      "images": 1,
      "blockchain_verified": true
    },
    "blockchain_proof": {
      "block_hashes": ["0000abc...", "0000def..."],
      "verification_url": "https://api.raksha-sos.org/verify/..."
    }
  },
  "pdf_url": "https://storage.../fir_660e8400.pdf"
}
```

---

### Verify FIR

Public endpoint to verify FIR authenticity.

```http
GET /api/fir/verify/{verification_code}
```

**Response (200 OK):**
```json
{
  "verified": true,
  "incident_id": "660e8400-e29b-41d4-a716-446655440001",
  "generated_at": "2026-03-26T12:00:00Z",
  "blockchain_verified": true
}
```

---

## NGO API

### Register NGO

```http
POST /api/ngo/register
Content-Type: application/json

{
  "name": "Women Safety Foundation",
  "email": "contact@wsf.org",
  "phone": "+919876543210",
  "address": "Mumbai, Maharashtra",
  "registration_number": "MH123456",
  "coverage_areas": ["Mumbai", "Thane", "Navi Mumbai"]
}
```

**Rate Limit:** 5 requests/minute

---

### Get NGOs

```http
GET /api/ngo/list?city=Mumbai
Authorization: Bearer <token>
```

---

## Health API

### Health Check

Public endpoint to check system health.

```http
GET /health
```

**Response (200 OK):**
```json
{
  "status": "ok",
  "database": "ok",
  "redis": "ok",
  "blockchain": "ok",
  "blockchain_blocks": 42,
  "version": "2.0.0"
}
```

---

## Error Codes

| Code | Description |
|------|-------------|
| `400` | Bad Request - Invalid input data |
| `401` | Unauthorized - Missing or invalid token |
| `403` | Forbidden - Insufficient permissions |
| `404` | Not Found - Resource doesn't exist |
| `409` | Conflict - Resource already exists |
| `422` | Unprocessable Entity - Validation failed |
| `429` | Too Many Requests - Rate limit exceeded |
| `500` | Internal Server Error |
| `503` | Service Unavailable |

### Error Response Format

```json
{
  "error": "Error type",
  "message": "Detailed error message",
  "details": {
    "field": "Specific field error"
  }
}
```

---

## Rate Limits

| Endpoint | Limit |
|----------|-------|
| `/api/users/register` | 10/minute |
| `/api/users/verify-phone` | 5/minute |
| `/api/sos/trigger` | 10/minute |
| `/api/contacts/*` | 30/minute |
| `/api/evidence/upload` | 20/minute |
| `/api/ngo/register` | 5/minute |
| All other endpoints | 60/minute |

**Headers:**
```http
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 45
X-RateLimit-Reset: 1648300800
```

---

## Webhooks

### Exotel Webhook

Configure in Exotel dashboard:
- **URL:** `https://api.raksha-sos.org/api/sos/exotel-webhook`
- **Method:** POST
- **Events:** Missed Call

### Signature Verification

```python
import hmac
import hashlib

def verify_exotel_signature(payload, signature, token):
    computed = hmac.new(
        token.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(computed, signature)
```

---

## SDK Examples

### Python

```python
import requests

class RakshaClient:
    def __init__(self, base_url, token=None):
        self.base_url = base_url
        self.token = token
    
    def _headers(self):
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers
    
    def register(self, name, phone):
        resp = requests.post(
            f"{self.base_url}/api/users/register",
            json={"name": name, "phone": phone},
            headers=self._headers()
        )
        return resp.json()
    
    def trigger_sos(self, lat, lon, method="button"):
        resp = requests.post(
            f"{self.base_url}/api/sos/trigger",
            json={
                "latitude": lat,
                "longitude": lon,
                "trigger_method": method
            },
            headers=self._headers()
        )
        return resp.json()

# Usage
client = RakshaClient("https://api.raksha-sos.org", token="your-jwt")
result = client.trigger_sos(19.0760, 72.8777)
```

### JavaScript

```javascript
class RakshaClient {
  constructor(baseUrl, token = null) {
    this.baseUrl = baseUrl;
    this.token = token;
  }

  async request(method, endpoint, data = null) {
    const headers = { 'Content-Type': 'application/json' };
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      method,
      headers,
      body: data ? JSON.stringify(data) : null,
    });

    return response.json();
  }

  async triggerSOS(latitude, longitude, triggerMethod = 'button') {
    return this.request('POST', '/api/sos/trigger', {
      latitude,
      longitude,
      trigger_method: triggerMethod,
    });
  }
}

// Usage
const client = new RakshaClient('https://api.raksha-sos.org', 'your-jwt');
const result = await client.triggerSOS(19.0760, 72.8777);
```

---

## Postman Collection

Import this collection for easy API testing:

```json
{
  "info": {
    "name": "RAKSHA API",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "variable": [
    {
      "key": "baseUrl",
      "value": "https://api.raksha-sos.org"
    },
    {
      "key": "token",
      "value": ""
    }
  ],
  "auth": {
    "type": "bearer",
    "bearer": [{"key": "token", "value": "{{token}}"}]
  }
}
```

Download full collection: [RAKSHA.postman_collection.json](./RAKSHA.postman_collection.json)

---

**Version:** 2.1 | **Last Updated:** March 2026
