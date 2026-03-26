# 🚀 RAKSHA Production Setup Guide

Complete guide to configure all services for production deployment.

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Database Setup (PostgreSQL)](#1-database-setup-postgresql)
3. [Redis Setup](#2-redis-setup)
4. [Azure Blob Storage](#3-azure-blob-storage)
5. [SMS Services](#4-sms-services)
6. [Email Configuration](#5-email-configuration)
7. [Security Keys](#6-security-keys)
8. [Complete .env Configuration](#7-complete-env-configuration)
9. [Docker Deployment](#8-docker-deployment)
10. [Verification Checklist](#9-verification-checklist)

---

## Prerequisites

- Python 3.11+
- Docker & Docker Compose (for containerized deployment)
- Azure account (for blob storage)
- SMS provider account (Exotel/MSG91/TextLocal)
- Domain with SSL certificate (for production)

---

## 1. Database Setup (PostgreSQL)

### Option A: Azure Database for PostgreSQL

1. **Create Azure PostgreSQL Server:**
   ```bash
   # Azure CLI
   az postgres flexible-server create \
     --resource-group raksha-rg \
     --name raksha-db-server \
     --location eastus \
     --admin-user rakshaadmin \
     --admin-password <STRONG_PASSWORD> \
     --sku-name Standard_B1ms \
     --tier Burstable \
     --version 15
   ```

2. **Create Database:**
   ```bash
   az postgres flexible-server db create \
     --resource-group raksha-rg \
     --server-name raksha-db-server \
     --database-name raksha_sos
   ```

3. **Configure Firewall:**
   ```bash
   # Allow Azure services
   az postgres flexible-server firewall-rule create \
     --resource-group raksha-rg \
     --name raksha-db-server \
     --rule-name AllowAzure \
     --start-ip-address 0.0.0.0 \
     --end-ip-address 0.0.0.0
   ```

4. **Connection String:**
   ```
   DATABASE_URL=postgresql://rakshaadmin:<PASSWORD>@raksha-db-server.postgres.database.azure.com:5432/raksha_sos?sslmode=require
   ```

### Option B: Local PostgreSQL (Docker)

```bash
docker run -d \
  --name raksha-postgres \
  -e POSTGRES_USER=raksha \
  -e POSTGRES_PASSWORD=raksha_secure_pwd \
  -e POSTGRES_DB=raksha_sos \
  -p 5432:5432 \
  -v raksha_pgdata:/var/lib/postgresql/data \
  postgres:15-alpine
```

**Connection String:**
```
DATABASE_URL=postgresql://raksha:raksha_secure_pwd@localhost:5432/raksha_sos
```

---

## 2. Redis Setup

### Option A: Azure Cache for Redis

1. **Create Redis Cache:**
   ```bash
   az redis create \
     --resource-group raksha-rg \
     --name raksha-redis \
     --location eastus \
     --sku Basic \
     --vm-size c0
   ```

2. **Get Connection String:**
   ```bash
   az redis show --resource-group raksha-rg --name raksha-redis --query "hostName"
   az redis list-keys --resource-group raksha-rg --name raksha-redis
   ```

3. **Connection String:**
   ```
   REDIS_URL=rediss://:ACCESS_KEY@raksha-redis.redis.cache.windows.net:6380/0
   RATELIMIT_STORAGE_URL=rediss://:ACCESS_KEY@raksha-redis.redis.cache.windows.net:6380/1
   ```
   > Note: Use `rediss://` (with 's') for SSL connection

### Option B: Local Redis (Docker)

```bash
docker run -d \
  --name raksha-redis \
  -p 6379:6379 \
  redis:7-alpine \
  redis-server --requirepass raksha_redis_pwd
```

**Connection String:**
```
REDIS_URL=redis://:raksha_redis_pwd@localhost:6379/0
RATELIMIT_STORAGE_URL=redis://:raksha_redis_pwd@localhost:6379/1
```

---

## 3. Azure Blob Storage

### Step 1: Create Storage Account

```bash
# Create resource group (if not exists)
az group create --name raksha-rg --location eastus

# Create storage account
az storage account create \
  --name rakshastorage \
  --resource-group raksha-rg \
  --location eastus \
  --sku Standard_LRS \
  --kind StorageV2 \
  --access-tier Hot
```

### Step 2: Create Container

```bash
az storage container create \
  --name raksha-evidence \
  --account-name rakshastorage \
  --auth-mode login
```

### Step 3: Get Connection String

```bash
az storage account show-connection-string \
  --name rakshastorage \
  --resource-group raksha-rg \
  --query connectionString \
  --output tsv
```

### Environment Variables:

```env
# Option 1: Connection String (recommended)
AZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol=https;AccountName=rakshastorage;AccountKey=YOUR_KEY;EndpointSuffix=core.windows.net

# Option 2: Separate credentials
AZURE_STORAGE_ACCOUNT_NAME=rakshastorage
AZURE_STORAGE_ACCOUNT_KEY=YOUR_ACCOUNT_KEY
AZURE_STORAGE_CONTAINER=raksha-evidence
```

### Step 4: Configure CORS (for direct uploads)

```bash
az storage cors add \
  --services b \
  --methods GET PUT POST \
  --origins "https://your-domain.com" \
  --allowed-headers "*" \
  --exposed-headers "*" \
  --max-age 3600 \
  --account-name rakshastorage
```

---

## 4. SMS Services

RAKSHA supports multiple SMS providers for redundancy.

### Option A: Exotel (Recommended for India)

1. **Sign up:** https://exotel.com
2. **Get credentials from Dashboard → API Settings**
3. **Configure Virtual Number for missed call SOS**

```env
EXOTEL_SID=your-exotel-sid
EXOTEL_TOKEN=your-exotel-token
EXOTEL_VIRTUAL_NUMBER=+91XXXXXXXXXX
```

**Webhook Configuration:**
- Set callback URL to: `https://your-domain.com/api/sos/exotel-webhook`
- Enable missed call notifications

### Option B: MSG91

1. **Sign up:** https://msg91.com
2. **Get API Key from Dashboard**
3. **Create Sender ID (e.g., RAKSHA)**

```env
MSG91_API_KEY=your-msg91-api-key
MSG91_SENDER_ID=RAKSHA
```

### Option C: TextLocal

1. **Sign up:** https://textlocal.in
2. **Get API Key**

```env
TEXTLOCAL_API_KEY=your-textlocal-api-key
```

### Option D: KooKoo (IVR)

1. **Sign up:** https://kookoo.in
2. **Get API credentials**

```env
KOOKOO_API_KEY=your-kookoo-api-key
```

---

## 5. Email Configuration

### Option A: Gmail SMTP

1. **Enable 2FA on Google Account**
2. **Generate App Password:** Google Account → Security → App Passwords
3. **Configure:**

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-16-char-app-password
MAIL_DEFAULT_SENDER=noreply@raksha-sos.org
NGO_ALERT_EMAILS=ngo1@example.com,ngo2@example.com
```

### Option B: Azure Communication Services

1. **Create Communication Services resource**
2. **Get connection string**

```env
AZURE_COMMUNICATION_CONNECTION_STRING=endpoint=https://your-resource.communication.azure.com/;accesskey=YOUR_KEY
```

### Option C: SendGrid

```env
SENDGRID_API_KEY=your-sendgrid-api-key
MAIL_DEFAULT_SENDER=noreply@raksha-sos.org
```

---

## 6. Security Keys

### Generate Secure Keys

```bash
# Python method
python -c "
import secrets
print('SECRET_KEY=' + secrets.token_hex(32))
print('JWT_SECRET_KEY=' + secrets.token_hex(32))
print('ENCRYPTION_KEY=' + secrets.token_urlsafe(32))
"
```

### Output Example:
```env
SECRET_KEY=a1b2c3d4e5f6...64-hex-characters...
JWT_SECRET_KEY=f6e5d4c3b2a1...64-hex-characters...
ENCRYPTION_KEY=base64-url-safe-32-bytes
```

> ⚠️ **CRITICAL:** Store these securely. Loss of ENCRYPTION_KEY means Aadhaar data cannot be verified!

---

## 7. Complete .env Configuration

Create `.env` file in project root:

```env
# ============================================================================
# RAKSHA SOS — Production Configuration
# ============================================================================

# ── Flask ──
FLASK_ENV=production
SECRET_KEY=<your-64-char-hex-secret>
JWT_SECRET_KEY=<your-64-char-hex-secret>
JWT_ACCESS_TOKEN_EXPIRES=3600

# ── Database (PostgreSQL) ──
DATABASE_URL=postgresql://user:password@host:5432/raksha_sos?sslmode=require

# ── Redis ──
REDIS_URL=rediss://:password@host:6380/0
RATELIMIT_STORAGE_URL=rediss://:password@host:6380/1
RATE_LIMIT_PER_MINUTE=60

# ── Blockchain ──
BLOCKCHAIN_ENABLED=true
BLOCKCHAIN_DIFFICULTY=4
BLOCKCHAIN_AUTO_ANCHOR=false

# ── Ethereum (optional) ──
# ETHEREUM_RPC_URL=https://rpc.sepolia.org
# ETHEREUM_PRIVATE_KEY=
# ETHEREUM_CHAIN_ID=11155111

# ── SMS Services ──
EXOTEL_SID=<your-exotel-sid>
EXOTEL_TOKEN=<your-exotel-token>
EXOTEL_VIRTUAL_NUMBER=+91XXXXXXXXXX
MSG91_API_KEY=<your-msg91-key>
MSG91_SENDER_ID=RAKSHA

# ── Email ──
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=<your-email>
SMTP_PASSWORD=<your-app-password>
MAIL_DEFAULT_SENDER=noreply@raksha-sos.org
NGO_ALERT_EMAILS=ngo1@example.com,ngo2@example.com

# ── Azure Storage ──
AZURE_STORAGE_CONNECTION_STRING=<your-connection-string>
AZURE_STORAGE_CONTAINER=raksha-evidence

# ── Security ──
ENCRYPTION_KEY=<your-32-byte-base64-key>

# ── CORS (comma-separated domains) ──
CORS_ORIGINS=https://raksha-sos.org,https://app.raksha-sos.org

# ── Logging ──
LOG_LEVEL=INFO
```

---

## 8. Docker Deployment

### Option A: Docker Compose (Recommended)

```bash
cd Raksha

# Build and start all services
docker-compose up -d --build

# View logs
docker-compose logs -f app

# Run database migrations
docker-compose exec app flask db upgrade
```

### Option B: Manual Docker Build

```bash
# Build image
docker build -t raksha-sos:latest .

# Run with environment file
docker run -d \
  --name raksha-app \
  --env-file .env \
  -p 5000:5000 \
  raksha-sos:latest
```

### Option C: Azure Container Apps

```bash
# Create Container App environment
az containerapp env create \
  --name raksha-env \
  --resource-group raksha-rg \
  --location eastus

# Deploy container
az containerapp create \
  --name raksha-app \
  --resource-group raksha-rg \
  --environment raksha-env \
  --image your-acr.azurecr.io/raksha:latest \
  --target-port 5000 \
  --ingress external \
  --env-vars-file .env
```

---

## 9. Verification Checklist

### Run Health Check

```bash
curl https://your-domain.com/health
```

**Expected Response:**
```json
{
  "status": "ok",
  "database": "ok",
  "redis": "ok",
  "blockchain": "ok",
  "blockchain_blocks": 1,
  "version": "2.0.0"
}
```

### Test Each Service

| Service | Test Command | Expected |
|---------|-------------|----------|
| **Database** | `flask db current` | Shows migration version |
| **Redis** | `redis-cli ping` | `PONG` |
| **Azure Storage** | Upload test file | 200 OK |
| **SMS** | Send test OTP | OTP received |
| **Email** | Send test email | Email received |
| **Blockchain** | `GET /api/blockchain/chain` | Genesis block |

### Security Verification

```bash
# Test CORS rejection
curl -H "Origin: https://evil.com" https://your-domain.com/api/users/register
# Should be blocked

# Test rate limiting
for i in {1..15}; do curl -X POST https://your-domain.com/api/users/register; done
# Should get 429 after limit

# Test without auth
curl https://your-domain.com/api/blockchain/chain
# Should get 401
```

---

## 🔐 Production Security Checklist

- [ ] `FLASK_ENV=production`
- [ ] `SECRET_KEY` is cryptographically random (64+ chars)
- [ ] `JWT_SECRET_KEY` is cryptographically random
- [ ] `ENCRYPTION_KEY` is set and backed up securely
- [ ] `EXOTEL_TOKEN` is set (required in production)
- [ ] `CORS_ORIGINS` does NOT contain `*`
- [ ] SSL/TLS enabled (HTTPS only)
- [ ] Database uses SSL (`?sslmode=require`)
- [ ] Redis uses SSL (`rediss://`)
- [ ] Firewall rules restrict database access
- [ ] Rate limiting is enabled
- [ ] Logging is configured (not DEBUG in production)

---

## 📞 Support

For issues:
1. Check logs: `docker-compose logs app`
2. Verify `.env` configuration
3. Run health check: `curl /health`
4. Open issue on GitHub

---

**Version:** 2.1 | **Last Updated:** March 2026
