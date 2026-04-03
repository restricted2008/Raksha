# 🚀 RAKSHA - Complete Local Setup Guide

## Make EVERYTHING Functional - No Bullshit Guide

---

## 📋 Prerequisites

### 1. Install Required Software

```powershell
# Check you have these installed
python --version    # Need 3.10+
docker --version    # Need Docker Desktop
git --version       # Git
```

### 2. Install PostgreSQL (Option A - Docker - RECOMMENDED)
```powershell
# Just use Docker - it handles everything
docker pull postgres:15
docker pull redis:7
```

### 2. Install PostgreSQL (Option B - Local Install)
```powershell
# Download from https://www.postgresql.org/download/windows/
# During install: set password to 'raksha123', port 5432
```

---

## 🔧 OPTION 1: Full Docker Setup (EASIEST)

### Step 1: Start Docker Desktop
Open Docker Desktop and wait for it to be running.

### Step 2: Create Environment File
```powershell
cd C:\Users\jainn\OneDrive\Desktop\Raksha\Raksha

# Create .env file
@"
# Database
POSTGRES_USER=raksha
POSTGRES_PASSWORD=raksha123
POSTGRES_DB=raksha_db
DATABASE_URL=postgresql://raksha:raksha123@db:5432/raksha_db

# Redis
REDIS_URL=redis://redis:6379/0

# Flask
FLASK_ENV=development
SECRET_KEY=super-secret-key-change-in-production

# JWT
JWT_SECRET_KEY=jwt-secret-key-change-in-production

# Twilio (Get from https://console.twilio.com)
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_PHONE_NUMBER=+1234567890

# KooKoo Fallback (Get from https://www.kookoo.in)
KOOKOO_API_KEY=your_kookoo_key
KOOKOO_PHONE_NUMBER=+911234567890

# Google Places API (Get from https://console.cloud.google.com)
GOOGLE_PLACES_API_KEY=your_google_api_key

# Voice Provider Order
SOS_VOICE_PROVIDER_ORDER=twilio,kookoo
"@ | Out-File -FilePath .env -Encoding UTF8
```

### Step 3: Start Everything
```powershell
# Start all services
docker compose -f docker-compose.dev.yml up --build

# OR in background
docker compose -f docker-compose.dev.yml up --build -d
```

### Step 4: Seed Database
```powershell
# In another terminal
docker compose -f docker-compose.dev.yml exec web python scripts/seed_db.py
```

### Step 5: Access
- Main Dashboard: http://localhost:5000
- Health Check: http://localhost:5000/health

---

## 🔧 OPTION 2: Local Development (Without Docker)

### Step 1: Install Dependencies
```powershell
cd C:\Users\jainn\OneDrive\Desktop\Raksha\Raksha

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install packages
pip install -r requirements.txt
```

### Step 2: Install & Start PostgreSQL
```powershell
# If using local PostgreSQL, create database
psql -U postgres -c "CREATE USER raksha WITH PASSWORD 'raksha123';"
psql -U postgres -c "CREATE DATABASE raksha_db OWNER raksha;"
```

### Step 3: Install & Start Redis
```powershell
# Option A: Use Docker for Redis only
docker run -d --name redis -p 6379:6379 redis:7

# Option B: Download Redis for Windows
# https://github.com/microsoftarchive/redis/releases
```

### Step 4: Set Environment Variables
```powershell
# Set for current session
$env:FLASK_ENV = "development"
$env:DATABASE_URL = "postgresql://raksha:raksha123@localhost:5432/raksha_db"
$env:REDIS_URL = "redis://localhost:6379/0"
$env:SECRET_KEY = "dev-secret-key"
$env:JWT_SECRET_KEY = "jwt-dev-secret"

# API Keys (get real ones or use demo mode)
$env:TWILIO_ACCOUNT_SID = "demo"
$env:TWILIO_AUTH_TOKEN = "demo"
$env:GOOGLE_PLACES_API_KEY = "demo"
```

### Step 5: Initialize Database
```powershell
# Run migrations
flask db upgrade

# OR create tables directly
python -c "from app import create_app; from app.extensions import db; app = create_app(); app.app_context().push(); db.create_all(); print('Tables created!')"

# Seed demo data
python scripts/seed_db.py
```

### Step 6: Start Server
```powershell
python wsgi.py
```

---

## 🔑 GET API KEYS (Make Features Actually Work)

### 1. Twilio (Voice Calls & SMS) - FREE TRIAL
1. Go to https://www.twilio.com/try-twilio
2. Sign up → Verify phone → Get free credits
3. Go to Console Dashboard
4. Copy: Account SID, Auth Token
5. Get a phone number (free trial gives one)

```powershell
$env:TWILIO_ACCOUNT_SID = "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
$env:TWILIO_AUTH_TOKEN = "your_auth_token_here"
$env:TWILIO_PHONE_NUMBER = "+1234567890"
```

### 2. Google Places API (Nearest Police Station)
1. Go to https://console.cloud.google.com
2. Create new project → "Raksha"
3. Enable APIs: Places API, Maps JavaScript API
4. Create credentials → API Key
5. Restrict key to Places API only

```powershell
$env:GOOGLE_PLACES_API_KEY = "AIzaSy..."
```

### 3. Google Maps (Heatmaps & Location)
Same API key as above, just enable Maps JavaScript API

### 4. Firebase (Push Notifications) - OPTIONAL
1. Go to https://console.firebase.google.com
2. Create project → Add Android/iOS app
3. Download google-services.json
4. Get Server Key from Project Settings → Cloud Messaging

---

## 🗺️ MAKE HEATMAPS WORK

### Step 1: Add Google Maps API Key to Frontend
Edit `app/templates/consumer/heatmap.html`:
```html
<script src="https://maps.googleapis.com/maps/api/js?key=YOUR_API_KEY&libraries=visualization"></script>
```

### Step 2: Seed Location Data
```powershell
# The seed script creates demo incidents with coordinates
python scripts/seed_db.py
```

### Step 3: Test Heatmap API
```powershell
curl http://localhost:5000/api/heatmap/data
```

---

## ⛓️ MAKE BLOCKCHAIN WORK

Blockchain is ALREADY working locally! It uses an in-memory chain.

### Verify Blockchain Status
```powershell
# Check health
curl http://localhost:5000/health

# Verify chain
curl http://localhost:5000/api/blockchain/chain/verify

# View chain
curl http://localhost:5000/api/blockchain/chain
```

### How It Works
1. When SOS triggered → Evidence created → Hashed → Added to blockchain
2. Each block contains: evidence hash, timestamp, previous block hash
3. Chain is verified by recalculating hashes

### For Production (Persistent Blockchain)
Edit `config.py` to use a persistent store:
```python
BLOCKCHAIN_STORAGE = 'postgresql'  # Instead of 'memory'
```

---

## 📱 MAKE SOS TRIGGER WORK

### Option A: Simulate (No Phone Needed)
```powershell
# Simulate missed call
curl "http://localhost:5000/simulate-call?phone=9876543210"

# Or use the consumer portal demo
# Go to: http://localhost:5000/consumer/demo
```

### Option B: Real Twilio Webhook
1. Install ngrok: https://ngrok.com/download
2. Expose local server:
```powershell
ngrok http 5000
```
3. Copy the ngrok URL (e.g., https://abc123.ngrok.io)
4. In Twilio Console → Phone Numbers → Your Number → Voice webhook:
   - Set URL: `https://abc123.ngrok.io/api/sos/voice/twilio`
   - Method: POST
5. Call your Twilio number → Hang up → SOS triggered!

### Option C: Consumer API (Code 000)
```powershell
# Login first
$token = (curl -X POST http://localhost:5000/api/auth/login -H "Content-Type: application/json" -d '{"phone":"+919876543210","otp":"123456"}' | ConvertFrom-Json).access_token

# Trigger SOS with code 000
curl -X POST http://localhost:5000/api/consumer/sos/trigger -H "Authorization: Bearer $token" -H "Content-Type: application/json" -d '{"code":"000","latitude":19.076,"longitude":72.877}'
```

---

## 👮 MAKE POLICE STATION FINDER WORK

### With Google Places API
```powershell
# Set API key
$env:GOOGLE_PLACES_API_KEY = "AIzaSy..."

# Test endpoint
curl "http://localhost:5000/api/police/nearest-stations?lat=19.076&lng=72.877"
```

### Without API (Demo Mode)
The system falls back to demo police stations automatically:
- Mumbai Central PS
- Bandra PS
- Andheri PS
- etc.

---

## 📊 SEED DEMO DATA

```powershell
# Full seed with users, incidents, evidence
python scripts/seed_db.py

# This creates:
# - 10 demo users
# - 5 government users (police, admin)
# - 20 demo incidents with locations
# - Evidence records with blockchain entries
# - Emergency contacts
```

### Demo Login Credentials
After seeding:
- **Consumer:** Phone `+919999999999`, any OTP
- **Police:** Email `officer@police.gov.in`, Password `demo123`
- **Government:** Email `admin@gov.in`, Password `demo123`

---

## 🧪 VERIFY EVERYTHING WORKS

### Run Full Test Suite
```powershell
python -m pytest tests/ -v
```

### Check All Endpoints
```powershell
# Health
curl http://localhost:5000/health

# Blockchain
curl http://localhost:5000/api/blockchain/chain/verify

# Heatmap data
curl http://localhost:5000/api/heatmap/data

# Simulate SOS
curl "http://localhost:5000/simulate-call?phone=9876543210"
```

### Check All Portals
- Main: http://localhost:5000
- Consumer: http://localhost:5000/consumer/
- Police: http://localhost:5000/api/police/login
- Government: http://localhost:5000/govt/
- NGO: http://localhost:5000/ngo/
- Heatmap: http://localhost:5000/consumer/heatmap

---

## 🚨 TROUBLESHOOTING

### "Database connection error"
```powershell
# Check PostgreSQL is running
docker ps | Select-String postgres

# Or for local PostgreSQL
pg_isready -h localhost -p 5432
```

### "Redis unavailable"
```powershell
# Start Redis container
docker run -d --name redis -p 6379:6379 redis:7

# Check it's running
docker ps | Select-String redis
```

### "Twilio webhook not working"
1. Check ngrok is running
2. Verify webhook URL in Twilio console
3. Check ngrok web interface: http://localhost:4040

### "Google Maps not loading"
1. Check API key is set
2. Verify APIs enabled in Google Console
3. Check browser console for errors

### "Blockchain not syncing"
```powershell
# Reset blockchain
curl -X POST http://localhost:5000/api/blockchain/reset

# Re-verify
curl http://localhost:5000/api/blockchain/chain/verify
```

---

## 📁 FILE STRUCTURE REFERENCE

```
Raksha/
├── app/
│   ├── api/              # All API endpoints
│   │   ├── sos.py        # SOS trigger endpoints
│   │   ├── police_portal.py
│   │   ├── consumer_api.py
│   │   ├── fir.py        # Blockchain evidence
│   │   └── heatmap.py
│   ├── models/           # Database models
│   ├── services/         # Business logic
│   │   ├── alert_service.py
│   │   ├── blockchain_service.py
│   │   └── police_station_service.py
│   └── templates/        # HTML templates
├── scripts/
│   └── seed_db.py        # Database seeder
├── tests/                # All tests
├── docker-compose.dev.yml
├── requirements.txt
└── wsgi.py               # Entry point
```

---

## ✅ CHECKLIST

- [ ] Docker Desktop running
- [ ] PostgreSQL accessible
- [ ] Redis accessible  
- [ ] Database seeded
- [ ] Twilio API keys (for real calls)
- [ ] Google API key (for maps/places)
- [ ] All tests passing
- [ ] Health check returns "ok"
- [ ] Can access all portals

---

**Now go make it work! 🚀**
