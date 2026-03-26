# 📱 RAKSHA Device & Deployment Guide

How to deploy RAKSHA so it works on any device — from ₹500 basic phones to smartphones.

---

## 🎯 How RAKSHA Works

```
┌─────────────────────────────────────────────────────────────────────┐
│                         RAKSHA ECOSYSTEM                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   👩 VICTIM                    ☁️ RAKSHA SERVER                     │
│   (Any Phone)                  (Your Deployment)                    │
│       │                              │                              │
│       │ 1. Missed Call               │                              │
│       │    to Virtual Number         │                              │
│       ▼                              │                              │
│   📞 EXOTEL/KOOKOO ──────────────────┤                              │
│   (Telephony Provider)               │                              │
│       │                              │                              │
│       │ 2. Webhook: "Missed call     │                              │
│       │    from +91XXXXXXXXXX"       │                              │
│       ▼                              ▼                              │
│   ┌─────────────────────────────────────────────┐                   │
│   │           RAKSHA BACKEND                    │                   │
│   │  • Identify user by phone                   │                   │
│   │  • Get GPS from last known / cell tower     │                   │
│   │  • Create incident                          │                   │
│   │  • Record on blockchain                     │                   │
│   │  • Trigger alerts                           │                   │
│   └─────────────────────────────────────────────┘                   │
│       │           │              │           │                      │
│       ▼           ▼              ▼           ▼                      │
│   📱 SMS      📧 Email       🚔 Police    📊 Dashboard              │
│   to Family   to NGOs        API Alert    (Real-time)               │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📞 Part 1: Basic Phone Setup (₹500 Phone - No Internet)

### How It Works for Basic Phones

1. **User registers** (one-time, via USSD/SMS or web)
2. **Saves the SOS number** in their phone
3. **In emergency**: Just dial the number and hang up (missed call)
4. **RAKSHA receives webhook** and triggers all alerts automatically

### Step 1: Get a Virtual Number (Exotel)

1. **Sign up at Exotel:** https://exotel.com
2. **Purchase a Virtual Number** (DID)
   - Choose a number easy to remember: e.g., `1800-XXX-XXXX` or `+91-XXX-XXX-XXXX`
3. **Configure Missed Call Webhook:**

   ```
   Exotel Dashboard → App Bazaar → Create App
   
   App Type: Passthru
   Webhook URL: https://your-domain.com/api/sos/exotel-webhook
   Method: POST
   Events: ☑️ Missed Call
   ```

4. **Webhook Payload (what Exotel sends):**
   ```json
   {
     "CallSid": "unique-call-id",
     "From": "+919876543210",
     "To": "+911800123456",
     "Status": "missed",
     "Direction": "incoming"
   }
   ```

### Step 2: Alternative - KooKoo IVR

For voice-based registration and SOS:

```
KooKoo Dashboard → Create App

Webhook URL: https://your-domain.com/api/sos/kookoo-webhook
```

### Step 3: User Registration (No Internet Options)

#### Option A: USSD Registration (Partner with Telecom)
```
User dials: *123*RAKSHA#
→ Enter Name
→ Enter Emergency Contact 1
→ Enter Emergency Contact 2
→ Registration Complete!
```

#### Option B: SMS Registration
```
User sends SMS to shortcode:
"REGISTER Priya 9876543210 9123456789"

System replies:
"Welcome to RAKSHA, Priya! In emergency, give a missed call to 1800-XXX-XXXX"
```

#### Option C: Assisted Registration (NGO/Police Station)
- NGO worker uses web dashboard to register users
- User just provides phone number and emergency contacts

---

## 📱 Part 2: Smartphone App Deployment

### Android App (React Native / Flutter)

#### Features:
- One-tap SOS button
- Automatic GPS location
- Audio/video recording
- Evidence upload
- Contact management
- Incident history

#### Build & Deploy:

```bash
# Clone the mobile app repo (if separate)
git clone https://github.com/your-org/raksha-mobile

# Install dependencies
npm install

# Configure API endpoint
# Edit src/config.js:
export const API_URL = 'https://your-domain.com';

# Build for Android
npx react-native run-android --variant=release

# Generate APK
cd android && ./gradlew assembleRelease
```

#### Distribution Options:

| Method | Pros | Cons |
|--------|------|------|
| **Google Play Store** | Wide reach, auto-updates | Review process, fees |
| **Direct APK** | Immediate, no fees | Manual updates |
| **PWA** | No install needed | Limited features |

### iOS App

```bash
# Build for iOS
npx react-native run-ios --configuration Release

# Archive and upload to App Store Connect
```

### Progressive Web App (PWA)

Users can "install" the web app on their phone:

```javascript
// In your frontend (add to index.html)
<link rel="manifest" href="/manifest.json">

// manifest.json
{
  "name": "RAKSHA SOS",
  "short_name": "RAKSHA",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#dc2626",
  "theme_color": "#dc2626",
  "icons": [
    {
      "src": "/icon-192.png",
      "sizes": "192x192",
      "type": "image/png"
    }
  ]
}
```

---

## 💻 Part 3: Web Dashboard Deployment

### For NGOs, Police, Administrators

#### Access URL:
```
https://your-domain.com/dashboard
```

#### User Roles:

| Role | Access |
|------|--------|
| **Admin** | Full access, user management, system config |
| **NGO** | View incidents in their area, respond to alerts |
| **Police** | View incidents, update status, access FIR data |
| **User** | View own incidents, manage contacts |

#### Embed in Existing Systems:

```html
<!-- Embed RAKSHA dashboard in iframe -->
<iframe 
  src="https://your-domain.com/dashboard/embed?token=API_KEY"
  width="100%" 
  height="600"
  frameborder="0">
</iframe>
```

---

## 🔗 Part 4: API Integration for Third Parties

### Police/Emergency Services Integration

```python
# Example: Integrate with Police Control Room

import requests

RAKSHA_API = "https://your-domain.com/api"
API_KEY = "your-police-api-key"

# Get real-time incidents
response = requests.get(
    f"{RAKSHA_API}/dashboard/incidents",
    headers={"Authorization": f"Bearer {API_KEY}"},
    params={"status": "active", "district": "Mumbai"}
)

incidents = response.json()
for incident in incidents['items']:
    print(f"SOS from {incident['user']['phone']} at {incident['location']}")
```

### Hospital Integration

```python
# Alert nearby hospitals
response = requests.post(
    f"{RAKSHA_API}/alerts/hospital",
    headers={"Authorization": f"Bearer {API_KEY}"},
    json={
        "incident_id": "uuid",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "radius_km": 5
    }
)
```

---

## 📡 Part 5: Complete Deployment Architecture

### Production Setup (Azure)

```
┌─────────────────────────────────────────────────────────────────┐
│                     AZURE CLOUD                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐      │
│   │   Azure     │     │   Azure     │     │   Azure     │      │
│   │   Front     │────▶│  Container  │────▶│  Database   │      │
│   │   Door      │     │    Apps     │     │  PostgreSQL │      │
│   │   (CDN)     │     │  (RAKSHA)   │     │             │      │
│   └─────────────┘     └──────┬──────┘     └─────────────┘      │
│                              │                                  │
│                              ▼                                  │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐      │
│   │   Azure     │     │   Azure     │     │   Azure     │      │
│   │   Cache     │◀───▶│    Blob     │     │   Monitor   │      │
│   │   (Redis)   │     │   Storage   │     │   (Logs)    │      │
│   └─────────────┘     └─────────────┘     └─────────────┘      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
           │                    │                    │
           ▼                    ▼                    ▼
      ┌─────────┐         ┌─────────┐         ┌─────────┐
      │ Exotel  │         │  MSG91  │         │  Email  │
      │ (Calls) │         │  (SMS)  │         │ (SMTP)  │
      └─────────┘         └─────────┘         └─────────┘
```

### Deploy Script

```bash
#!/bin/bash
# deploy.sh - One-click Azure deployment

# Variables
RESOURCE_GROUP="raksha-prod"
LOCATION="centralindia"  # Choose nearest to users

# 1. Create Resource Group
az group create --name $RESOURCE_GROUP --location $LOCATION

# 2. Create PostgreSQL
az postgres flexible-server create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-db \
  --location $LOCATION \
  --admin-user rakshaadmin \
  --admin-password $(openssl rand -base64 24) \
  --sku-name Standard_B1ms

# 3. Create Redis
az redis create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-cache \
  --location $LOCATION \
  --sku Basic \
  --vm-size c0

# 4. Create Storage Account
az storage account create \
  --resource-group $RESOURCE_GROUP \
  --name rakshaevidence \
  --location $LOCATION \
  --sku Standard_LRS

# 5. Create Container App
az containerapp create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --image ghcr.io/your-org/raksha:latest \
  --target-port 5000 \
  --ingress external \
  --env-vars-file .env.production

echo "✅ Deployment complete!"
echo "API URL: https://raksha-api.azurecontainerapps.io"
```

---

## 👥 Part 6: User Onboarding Flow

### For Basic Phone Users (No Internet)

```
┌────────────────────────────────────────────────────┐
│           USER ONBOARDING (BASIC PHONE)            │
├────────────────────────────────────────────────────┤
│                                                    │
│  1. 📍 Visit Registration Camp (NGO/Police)       │
│     └── Or call helpline: 1800-XXX-XXXX           │
│                                                    │
│  2. 📝 Provide Details:                           │
│     • Name                                         │
│     • Phone Number                                 │
│     • Emergency Contact 1 (Name + Phone)          │
│     • Emergency Contact 2 (Name + Phone)          │
│     • Home Address (optional)                      │
│                                                    │
│  3. 📞 Save SOS Number in Phone                   │
│     • Speed dial: Press & hold "1" = SOS          │
│     • Or save as "RAKSHA SOS"                     │
│                                                    │
│  4. ✅ Test (Give missed call, contacts receive   │
│     test alert)                                    │
│                                                    │
│  5. 🎉 Done! In emergency, just dial & hang up    │
│                                                    │
└────────────────────────────────────────────────────┘
```

### For Smartphone Users

```
┌────────────────────────────────────────────────────┐
│         USER ONBOARDING (SMARTPHONE APP)           │
├────────────────────────────────────────────────────┤
│                                                    │
│  1. 📲 Download App                               │
│     • Play Store: "RAKSHA SOS"                    │
│     • Or scan QR code                             │
│                                                    │
│  2. 📱 Open App → "Register"                      │
│     • Enter phone number                          │
│     • Receive OTP via SMS                         │
│     • Verify OTP                                  │
│                                                    │
│  3. 👤 Complete Profile                           │
│     • Name                                         │
│     • Photo (optional)                            │
│     • Medical info (optional)                     │
│                                                    │
│  4. 👨‍👩‍👧 Add Emergency Contacts                    │
│     • Import from phone contacts                  │
│     • Add at least 2 contacts                     │
│     • Contacts receive invite SMS                 │
│                                                    │
│  5. 📍 Enable Permissions                         │
│     • Location (Always)                           │
│     • Microphone (for audio evidence)             │
│     • Camera (optional)                           │
│                                                    │
│  6. 🧪 Test SOS                                   │
│     • Tap "Test SOS" button                       │
│     • Contacts receive test notification          │
│                                                    │
│  7. ✅ Ready!                                     │
│     • SOS: Shake phone OR tap button OR power 5x  │
│                                                    │
└────────────────────────────────────────────────────┘
```

---

## 🚨 Part 7: SOS Trigger Methods

| Method | Device | How It Works |
|--------|--------|--------------|
| **Missed Call** | Any phone | Dial SOS number, hang up |
| **App Button** | Smartphone | Tap big red SOS button |
| **Shake** | Smartphone | Shake phone 3 times |
| **Power Button** | Android | Press power 5 times quickly |
| **Voice** | Smartphone | Shout "RAKSHA HELP" |
| **Widget** | Android | Home screen one-tap widget |
| **Watch** | Smartwatch | Tap complication |
| **SMS** | Any phone | Send "SOS" to shortcode |

---

## 🔧 Part 8: Testing the Complete Flow

### Test 1: Basic Phone SOS

```bash
# 1. Register a test user
curl -X POST https://your-domain.com/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Test User", "phone": "+919876543210"}'

# 2. Add emergency contact
curl -X POST https://your-domain.com/api/contacts \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "Emergency Contact", "phone": "+919123456789", "relationship": "friend"}'

# 3. Simulate Exotel webhook (missed call)
curl -X POST https://your-domain.com/api/sos/exotel-webhook \
  -H "Content-Type: application/json" \
  -H "X-Exotel-Signature: $SIGNATURE" \
  -d '{"From": "+919876543210", "CallSid": "test123", "Status": "missed"}'

# 4. Check incident was created
curl https://your-domain.com/api/dashboard/incidents \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

### Test 2: Smartphone App SOS

```bash
# 1. Trigger SOS with location
curl -X POST https://your-domain.com/api/sos/trigger \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "latitude": 19.0760,
    "longitude": 72.8777,
    "accuracy": 10,
    "trigger_method": "button"
  }'

# 2. Upload evidence
curl -X POST https://your-domain.com/api/evidence/upload \
  -H "Authorization: Bearer $USER_TOKEN" \
  -F "incident_id=uuid" \
  -F "file=@recording.mp3" \
  -F "type=audio"
```

### Test 3: Verify Alerts Sent

```bash
# Check SMS was sent (MSG91 dashboard or logs)
# Check email was sent (check inbox)
# Check dashboard shows incident
# Check blockchain has evidence hash
```

---

## 📊 Monitoring & Analytics

### Key Metrics to Track

```sql
-- Daily SOS triggers
SELECT DATE(created_at), COUNT(*) 
FROM incidents 
GROUP BY DATE(created_at);

-- Response time (time to first responder)
SELECT AVG(EXTRACT(EPOCH FROM (responded_at - created_at))) / 60 as avg_minutes
FROM incidents 
WHERE responded_at IS NOT NULL;

-- Top incident locations
SELECT city, COUNT(*) 
FROM incidents 
GROUP BY city 
ORDER BY COUNT(*) DESC;
```

### Alerts Setup

```yaml
# Azure Monitor Alert Rules
- name: High SOS Volume
  condition: incidents_per_hour > 100
  action: notify_ops_team

- name: API Latency
  condition: response_time_p95 > 2000ms
  action: scale_up_containers

- name: SMS Delivery Failure
  condition: sms_failure_rate > 5%
  action: switch_to_backup_provider
```

---

## ✅ Go-Live Checklist

### Infrastructure
- [ ] PostgreSQL database provisioned
- [ ] Redis cache provisioned
- [ ] Azure Blob storage configured
- [ ] SSL certificate installed
- [ ] Domain configured

### Telephony
- [ ] Exotel account created
- [ ] Virtual number purchased
- [ ] Webhook URL configured
- [ ] Missed call tested

### SMS/Email
- [ ] MSG91/TextLocal configured
- [ ] SMTP configured
- [ ] Test SMS sent
- [ ] Test email sent

### Application
- [ ] Docker container deployed
- [ ] Environment variables set
- [ ] Database migrations run
- [ ] Health check passing

### Security
- [ ] ENCRYPTION_KEY backed up securely
- [ ] CORS origins configured
- [ ] Rate limiting enabled
- [ ] Firewall rules set

### Testing
- [ ] Basic phone SOS tested
- [ ] Smartphone app tested
- [ ] Dashboard accessible
- [ ] Blockchain recording

### Documentation
- [ ] User guide prepared
- [ ] NGO training materials
- [ ] Police SOP documented

---

**🚀 Ready to save lives!**

For support: support@raksha-sos.org
