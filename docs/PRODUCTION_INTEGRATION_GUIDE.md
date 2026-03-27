# 🚀 RAKSHA SOS - Complete Production Integration Guide

> **Comprehensive guide for deploying RAKSHA to production with Azure services**

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Prerequisites](#2-prerequisites)
3. [Azure Infrastructure Setup](#3-azure-infrastructure-setup)
4. [Backend API Deployment](#4-backend-api-deployment)
5. [Mobile App Configuration](#5-mobile-app-configuration)
6. [SMS & Communication Setup](#6-sms--communication-setup)
7. [CI/CD Pipeline](#7-cicd-pipeline)
8. [Monitoring & Alerting](#8-monitoring--alerting)
9. [Security Hardening](#9-security-hardening)
10. [Production Checklist](#10-production-checklist)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              RAKSHA SOS Architecture                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                 │
│  │   iOS App    │     │ Android App  │     │   Web App    │                 │
│  │  (App Store) │     │(Play Store)  │     │  (Optional)  │                 │
│  └──────┬───────┘     └──────┬───────┘     └──────┬───────┘                 │
│         │                    │                    │                          │
│         └────────────────────┼────────────────────┘                          │
│                              │                                               │
│                              ▼                                               │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                    Azure Front Door / CDN                              │  │
│  │                    (SSL Termination, WAF, DDoS Protection)            │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                              │                                               │
│                              ▼                                               │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                 Azure Container Apps (API)                             │  │
│  │  ┌─────────────────────────────────────────────────────────────────┐  │  │
│  │  │  Flask Application                                               │  │  │
│  │  │  ├── /api/users     - Authentication & Profile                  │  │  │
│  │  │  ├── /api/sos       - SOS Trigger & Management                  │  │  │
│  │  │  ├── /api/contacts  - Emergency Contacts                        │  │  │
│  │  │  ├── /api/evidence  - Evidence Upload                           │  │  │
│  │  │  ├── /api/dashboard - Incident Management                       │  │  │
│  │  │  ├── /api/fir       - FIR Generation                            │  │  │
│  │  │  ├── /api/ngo       - NGO Directory                             │  │  │
│  │  │  └── /api/blockchain - Evidence Verification                    │  │  │
│  │  └─────────────────────────────────────────────────────────────────┘  │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│         │              │              │              │                       │
│         ▼              ▼              ▼              ▼                       │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐                 │
│  │ PostgreSQL│  │   Redis   │  │   Blob    │  │  Exotel/  │                 │
│  │ Flexible  │  │   Cache   │  │  Storage  │  │  MSG91    │                 │
│  │  Server   │  │           │  │           │  │   SMS     │                 │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Components

| Component | Azure Service | Purpose |
|-----------|---------------|---------|
| API Server | Container Apps | Flask backend |
| Database | PostgreSQL Flexible Server | User data, incidents |
| Cache | Azure Cache for Redis | OTP storage, rate limiting |
| File Storage | Blob Storage | Evidence files |
| CDN/WAF | Front Door | SSL, caching, protection |
| Secrets | Key Vault | Secure configuration |
| Monitoring | Application Insights | Logs, metrics, alerts |
| CI/CD | GitHub Actions | Automated deployment |

---

## 2. Prerequisites

### 2.1 Accounts Required

| Account | Purpose | Sign Up |
|---------|---------|---------|
| Azure | Cloud infrastructure | [portal.azure.com](https://portal.azure.com) |
| GitHub | Source code & CI/CD | [github.com](https://github.com) |
| Exotel | SMS (India) | [exotel.com](https://exotel.com) |
| MSG91 | Backup SMS | [msg91.com](https://msg91.com) |
| Apple Developer | iOS deployment | [developer.apple.com](https://developer.apple.com) |
| Google Play | Android deployment | [play.google.com/console](https://play.google.com/console) |

### 2.2 Tools Required

```bash
# Azure CLI
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Docker
sudo apt-get install docker.io docker-compose

# Node.js 18+
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs

# Python 3.11+
sudo apt-get install python3.11 python3.11-venv

# Verify installations
az --version
docker --version
node --version
python3 --version
```

### 2.3 Azure CLI Login

```bash
# Login to Azure
az login

# Set subscription (if multiple)
az account set --subscription "Your-Subscription-Name"

# Verify
az account show
```

---

## 3. Azure Infrastructure Setup

### 3.1 Create Resource Group

```bash
# Variables
export RESOURCE_GROUP="raksha-prod-rg"
export LOCATION="centralindia"  # Or your preferred region

# Create resource group
az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION \
  --tags Environment=Production Project=RAKSHA
```

### 3.2 Create PostgreSQL Database

```bash
# Variables
export DB_SERVER_NAME="raksha-db-prod"
export DB_NAME="raksha"
export DB_ADMIN="rakshaadmin"
export DB_PASSWORD=$(openssl rand -base64 24)  # Save this securely!

# Create PostgreSQL Flexible Server
az postgres flexible-server create \
  --resource-group $RESOURCE_GROUP \
  --name $DB_SERVER_NAME \
  --location $LOCATION \
  --admin-user $DB_ADMIN \
  --admin-password "$DB_PASSWORD" \
  --sku-name Standard_B2s \
  --tier Burstable \
  --storage-size 32 \
  --version 15 \
  --public-access 0.0.0.0 \
  --high-availability Disabled

# Create database
az postgres flexible-server db create \
  --resource-group $RESOURCE_GROUP \
  --server-name $DB_SERVER_NAME \
  --database-name $DB_NAME

# Enable required extensions
az postgres flexible-server parameter set \
  --resource-group $RESOURCE_GROUP \
  --server-name $DB_SERVER_NAME \
  --name azure.extensions \
  --value "UUID-OSSP,PGCRYPTO"

# Get connection string
echo "Database URL: postgresql://${DB_ADMIN}:${DB_PASSWORD}@${DB_SERVER_NAME}.postgres.database.azure.com:5432/${DB_NAME}?sslmode=require"
```

### 3.3 Create Redis Cache

```bash
# Variables
export REDIS_NAME="raksha-redis-prod"

# Create Redis Cache
az redis create \
  --resource-group $RESOURCE_GROUP \
  --name $REDIS_NAME \
  --location $LOCATION \
  --sku Basic \
  --vm-size c0 \
  --enable-non-ssl-port false

# Get connection details (wait for provisioning ~15 min)
az redis show \
  --resource-group $RESOURCE_GROUP \
  --name $REDIS_NAME \
  --query "[hostName,sslPort]" \
  --output tsv

# Get access key
REDIS_KEY=$(az redis list-keys \
  --resource-group $RESOURCE_GROUP \
  --name $REDIS_NAME \
  --query primaryKey \
  --output tsv)

echo "Redis URL: rediss://:${REDIS_KEY}@${REDIS_NAME}.redis.cache.windows.net:6380/0"
```

### 3.4 Create Blob Storage

```bash
# Variables
export STORAGE_ACCOUNT="rakshastorageprod"
export CONTAINER_NAME="raksha-evidence"

# Create storage account
az storage account create \
  --resource-group $RESOURCE_GROUP \
  --name $STORAGE_ACCOUNT \
  --location $LOCATION \
  --sku Standard_LRS \
  --kind StorageV2 \
  --https-only true \
  --min-tls-version TLS1_2

# Create container
az storage container create \
  --account-name $STORAGE_ACCOUNT \
  --name $CONTAINER_NAME \
  --public-access off

# Get connection string
STORAGE_CONNECTION=$(az storage account show-connection-string \
  --resource-group $RESOURCE_GROUP \
  --name $STORAGE_ACCOUNT \
  --query connectionString \
  --output tsv)

echo "Storage Connection: $STORAGE_CONNECTION"
```

### 3.5 Create Container Registry

```bash
# Variables
export ACR_NAME="rakshaacr"

# Create Azure Container Registry
az acr create \
  --resource-group $RESOURCE_GROUP \
  --name $ACR_NAME \
  --sku Basic \
  --admin-enabled true

# Get credentials
az acr credential show \
  --name $ACR_NAME \
  --query "[username,passwords[0].value]" \
  --output tsv

# Login to ACR
az acr login --name $ACR_NAME
```

### 3.6 Create Container Apps Environment

```bash
# Variables
export CONTAINERAPPS_ENV="raksha-env-prod"

# Create Container Apps Environment
az containerapp env create \
  --resource-group $RESOURCE_GROUP \
  --name $CONTAINERAPPS_ENV \
  --location $LOCATION

# Verify
az containerapp env show \
  --resource-group $RESOURCE_GROUP \
  --name $CONTAINERAPPS_ENV
```

### 3.7 Create Key Vault (for secrets)

```bash
# Variables
export KEYVAULT_NAME="raksha-kv-prod"

# Create Key Vault
az keyvault create \
  --resource-group $RESOURCE_GROUP \
  --name $KEYVAULT_NAME \
  --location $LOCATION \
  --enable-rbac-authorization false

# Store secrets
az keyvault secret set --vault-name $KEYVAULT_NAME --name "DatabaseUrl" --value "$DATABASE_URL"
az keyvault secret set --vault-name $KEYVAULT_NAME --name "RedisUrl" --value "$REDIS_URL"
az keyvault secret set --vault-name $KEYVAULT_NAME --name "StorageConnection" --value "$STORAGE_CONNECTION"
az keyvault secret set --vault-name $KEYVAULT_NAME --name "JwtSecret" --value "$(openssl rand -base64 32)"
az keyvault secret set --vault-name $KEYVAULT_NAME --name "EncryptionKey" --value "$(openssl rand -base64 32)"
```

---

## 4. Backend API Deployment

### 4.1 Build Docker Image

```bash
cd /path/to/raksha

# Build image
docker build -t raksha-api:latest .

# Tag for ACR
docker tag raksha-api:latest ${ACR_NAME}.azurecr.io/raksha-api:latest
docker tag raksha-api:latest ${ACR_NAME}.azurecr.io/raksha-api:v1.0.0

# Push to ACR
docker push ${ACR_NAME}.azurecr.io/raksha-api:latest
docker push ${ACR_NAME}.azurecr.io/raksha-api:v1.0.0
```

### 4.2 Deploy to Container Apps

```bash
# Get ACR credentials
ACR_USERNAME=$(az acr credential show --name $ACR_NAME --query username --output tsv)
ACR_PASSWORD=$(az acr credential show --name $ACR_NAME --query "passwords[0].value" --output tsv)

# Create Container App
az containerapp create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --environment $CONTAINERAPPS_ENV \
  --image ${ACR_NAME}.azurecr.io/raksha-api:latest \
  --registry-server ${ACR_NAME}.azurecr.io \
  --registry-username $ACR_USERNAME \
  --registry-password $ACR_PASSWORD \
  --target-port 5000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 10 \
  --cpu 0.5 \
  --memory 1.0Gi \
  --env-vars \
    FLASK_ENV=production \
    DATABASE_URL=secretref:database-url \
    REDIS_URL=secretref:redis-url \
    AZURE_STORAGE_CONNECTION_STRING=secretref:storage-connection \
    JWT_SECRET_KEY=secretref:jwt-secret \
    ENCRYPTION_KEY=secretref:encryption-key \
    EXOTEL_SID=your-exotel-sid \
    EXOTEL_TOKEN=secretref:exotel-token \
    EXOTEL_SUBDOMAIN=your-subdomain \
    EXOTEL_CALLER_ID=your-caller-id
```

### 4.3 Configure Secrets

```bash
# Add secrets to Container App
az containerapp secret set \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --secrets \
    database-url="$DATABASE_URL" \
    redis-url="$REDIS_URL" \
    storage-connection="$STORAGE_CONNECTION" \
    jwt-secret="$(openssl rand -base64 32)" \
    encryption-key="$(openssl rand -base64 32)" \
    exotel-token="your-exotel-token"
```

### 4.4 Initialize Database

```bash
# Connect to database and run migrations
PGPASSWORD=$DB_PASSWORD psql \
  -h ${DB_SERVER_NAME}.postgres.database.azure.com \
  -U $DB_ADMIN \
  -d $DB_NAME \
  -c "CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";"

# Run Flask migrations (from local or CI)
export DATABASE_URL="postgresql://${DB_ADMIN}:${DB_PASSWORD}@${DB_SERVER_NAME}.postgres.database.azure.com:5432/${DB_NAME}?sslmode=require"
flask db upgrade
```

### 4.5 Verify Deployment

```bash
# Get app URL
APP_URL=$(az containerapp show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --query "properties.configuration.ingress.fqdn" \
  --output tsv)

echo "API URL: https://${APP_URL}"

# Test health endpoint
curl https://${APP_URL}/health

# Expected response:
# {"status": "healthy", "database": "connected", "redis": "connected"}
```

---

## 5. Mobile App Configuration

### 5.1 Update API Configuration

Edit `mobile/src/config.ts`:

```typescript
export const API_CONFIG = {
  BASE_URL: __DEV__
    ? Platform.select({
        ios: 'http://localhost:5000',
        android: 'http://10.0.2.2:5000',
        default: 'http://localhost:5000',
      })
    : 'https://raksha-api.azurecontainerapps.io', // Your Container App URL
  
  TIMEOUT: 30000,
  RETRY_ATTEMPTS: 3,
  // ... rest of config
};
```

### 5.2 Android Production Build

#### Generate Signing Key
```bash
cd mobile/android/app

# Generate keystore (save password securely!)
keytool -genkeypair \
  -v \
  -storetype PKCS12 \
  -keystore raksha-release-key.keystore \
  -alias raksha-key-alias \
  -keyalg RSA \
  -keysize 2048 \
  -validity 10000
```

#### Configure Gradle
Edit `mobile/android/gradle.properties`:
```properties
MYAPP_RELEASE_STORE_FILE=raksha-release-key.keystore
MYAPP_RELEASE_KEY_ALIAS=raksha-key-alias
MYAPP_RELEASE_STORE_PASSWORD=your-store-password
MYAPP_RELEASE_KEY_PASSWORD=your-key-password
```

Edit `mobile/android/app/build.gradle`:
```gradle
android {
    signingConfigs {
        release {
            if (project.hasProperty('MYAPP_RELEASE_STORE_FILE')) {
                storeFile file(MYAPP_RELEASE_STORE_FILE)
                storePassword MYAPP_RELEASE_STORE_PASSWORD
                keyAlias MYAPP_RELEASE_KEY_ALIAS
                keyPassword MYAPP_RELEASE_KEY_PASSWORD
            }
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release
            minifyEnabled true
            proguardFiles getDefaultProguardFile('proguard-android.txt'), 'proguard-rules.pro'
        }
    }
}
```

#### Build APK/AAB
```bash
cd mobile/android

# Build APK
./gradlew assembleRelease

# Build App Bundle (for Play Store)
./gradlew bundleRelease

# Outputs:
# APK: app/build/outputs/apk/release/app-release.apk
# AAB: app/build/outputs/bundle/release/app-release.aab
```

### 5.3 iOS Production Build

#### Configure Signing
1. Open `mobile/ios/RakshaSOS.xcworkspace` in Xcode
2. Select project → Signing & Capabilities
3. Select your Team
4. Set Bundle Identifier: `org.raksha.sos`

#### Archive & Upload
1. Select "Any iOS Device" as target
2. Product → Archive
3. Window → Organizer → Distribute App
4. Select "App Store Connect" → Upload

### 5.4 Push Notification Setup

#### iOS (APNs)
1. Create APNs Key in Apple Developer Portal
2. Download `.p8` file
3. Note Key ID and Team ID

#### Android (FCM)
1. Create project in Firebase Console
2. Download `google-services.json`
3. Place in `mobile/android/app/`

---

## 6. SMS & Communication Setup

### 6.1 Exotel Configuration (Primary)

1. **Sign up** at [exotel.com](https://exotel.com)
2. **Verify** your business documents
3. **Create Application** in dashboard
4. **Get Credentials:**
   - SID (Account SID)
   - Token (API Token)
   - Subdomain
   - Virtual Number (Caller ID)

```bash
# Add to Container App secrets
az containerapp secret set \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --secrets \
    exotel-sid="your-sid" \
    exotel-token="your-token"

# Update environment variables
az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --set-env-vars \
    EXOTEL_SID=your-sid \
    EXOTEL_TOKEN=secretref:exotel-token \
    EXOTEL_SUBDOMAIN=your-subdomain \
    EXOTEL_CALLER_ID=your-virtual-number
```

### 6.2 MSG91 Configuration (Backup)

1. **Sign up** at [msg91.com](https://msg91.com)
2. **Create Template** for OTP messages
3. **Get Auth Key** from dashboard

```bash
# Add MSG91 secrets
az containerapp secret set \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --secrets \
    msg91-authkey="your-auth-key"

az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --set-env-vars \
    MSG91_AUTH_KEY=secretref:msg91-authkey \
    MSG91_TEMPLATE_ID=your-template-id \
    MSG91_SENDER_ID=RAKSHA
```

### 6.3 OTP Template (Example)

```
Your RAKSHA SOS verification code is: {{otp}}. 
Valid for 10 minutes. Do not share this code.
```

---

## 7. CI/CD Pipeline

### 7.1 GitHub Actions Workflow

Create `.github/workflows/deploy.yml`:

```yaml
name: Deploy to Azure

on:
  push:
    branches: [main]
  workflow_dispatch:

env:
  AZURE_CONTAINER_REGISTRY: rakshaacr.azurecr.io
  CONTAINER_APP_NAME: raksha-api
  RESOURCE_GROUP: raksha-prod-rg

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install pytest pytest-cov flake8
      
      - name: Lint
        run: flake8 app/ --max-line-length=120
      
      - name: Test
        env:
          FLASK_ENV: testing
          DATABASE_URL: sqlite:///:memory:
        run: pytest tests/ -v --cov=app --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml

  build-and-deploy:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Login to Azure
        uses: azure/login@v1
        with:
          creds: ${{ secrets.AZURE_CREDENTIALS }}
      
      - name: Login to ACR
        run: |
          az acr login --name rakshaacr
      
      - name: Build and push image
        run: |
          docker build -t ${{ env.AZURE_CONTAINER_REGISTRY }}/raksha-api:${{ github.sha }} .
          docker build -t ${{ env.AZURE_CONTAINER_REGISTRY }}/raksha-api:latest .
          docker push ${{ env.AZURE_CONTAINER_REGISTRY }}/raksha-api:${{ github.sha }}
          docker push ${{ env.AZURE_CONTAINER_REGISTRY }}/raksha-api:latest
      
      - name: Deploy to Container Apps
        run: |
          az containerapp update \
            --resource-group ${{ env.RESOURCE_GROUP }} \
            --name ${{ env.CONTAINER_APP_NAME }} \
            --image ${{ env.AZURE_CONTAINER_REGISTRY }}/raksha-api:${{ github.sha }}

  mobile-build:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: '18'
          cache: 'npm'
          cache-dependency-path: mobile/package-lock.json
      
      - name: Install dependencies
        working-directory: mobile
        run: npm ci
      
      - name: Setup Java
        uses: actions/setup-java@v4
        with:
          distribution: 'temurin'
          java-version: '17'
      
      - name: Build Android APK
        working-directory: mobile/android
        run: ./gradlew assembleRelease
      
      - name: Upload APK
        uses: actions/upload-artifact@v4
        with:
          name: app-release.apk
          path: mobile/android/app/build/outputs/apk/release/app-release.apk
```

### 7.2 Create Azure Service Principal

```bash
# Create service principal for GitHub Actions
az ad sp create-for-rbac \
  --name "raksha-github-actions" \
  --role contributor \
  --scopes /subscriptions/{subscription-id}/resourceGroups/$RESOURCE_GROUP \
  --sdk-auth

# Copy the JSON output to GitHub secret: AZURE_CREDENTIALS
```

### 7.3 GitHub Secrets Required

| Secret | Description |
|--------|-------------|
| `AZURE_CREDENTIALS` | Service principal JSON |
| `ACR_USERNAME` | Container Registry username |
| `ACR_PASSWORD` | Container Registry password |
| `ANDROID_KEYSTORE_BASE64` | Base64 encoded keystore |
| `ANDROID_KEYSTORE_PASSWORD` | Keystore password |
| `ANDROID_KEY_PASSWORD` | Key password |

---

## 8. Monitoring & Alerting

### 8.1 Create Application Insights

```bash
# Create Application Insights
az monitor app-insights component create \
  --resource-group $RESOURCE_GROUP \
  --app raksha-insights \
  --location $LOCATION \
  --kind web \
  --application-type web

# Get instrumentation key
APPINSIGHTS_KEY=$(az monitor app-insights component show \
  --resource-group $RESOURCE_GROUP \
  --app raksha-insights \
  --query instrumentationKey \
  --output tsv)

# Add to Container App
az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --set-env-vars \
    APPINSIGHTS_INSTRUMENTATIONKEY=$APPINSIGHTS_KEY
```

### 8.2 Create Alert Rules

```bash
# Alert on high error rate (>5%)
az monitor metrics alert create \
  --resource-group $RESOURCE_GROUP \
  --name "High Error Rate" \
  --scopes /subscriptions/{sub}/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.App/containerApps/raksha-api \
  --condition "avg requests/failed > 5" \
  --window-size 5m \
  --evaluation-frequency 1m \
  --severity 2 \
  --action-group /subscriptions/{sub}/resourceGroups/$RESOURCE_GROUP/providers/microsoft.insights/actionGroups/raksha-alerts

# Alert on high response time (>2s)
az monitor metrics alert create \
  --resource-group $RESOURCE_GROUP \
  --name "High Latency" \
  --scopes /subscriptions/{sub}/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.App/containerApps/raksha-api \
  --condition "avg requests/duration > 2000" \
  --window-size 5m \
  --severity 3

# Alert on SOS triggers (for monitoring)
az monitor metrics alert create \
  --resource-group $RESOURCE_GROUP \
  --name "SOS Triggered" \
  --description "An SOS alert was triggered" \
  --scopes /subscriptions/{sub}/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.App/containerApps/raksha-api \
  --condition "count customMetrics/sos_triggered > 0" \
  --window-size 1m \
  --severity 4
```

### 8.3 Log Analytics Queries

```kusto
// SOS triggers per hour
customMetrics
| where name == "sos_triggered"
| summarize count() by bin(timestamp, 1h)
| render timechart

// Failed API requests
requests
| where success == false
| summarize count() by bin(timestamp, 5m), resultCode
| render timechart

// Response time percentiles
requests
| summarize 
    p50 = percentile(duration, 50),
    p95 = percentile(duration, 95),
    p99 = percentile(duration, 99)
  by bin(timestamp, 5m)
| render timechart

// User registrations
customEvents
| where name == "user_registered"
| summarize count() by bin(timestamp, 1d)
| render columnchart
```

---

## 9. Security Hardening

### 9.1 Network Security

```bash
# Enable VNet integration (for production)
az containerapp env update \
  --resource-group $RESOURCE_GROUP \
  --name $CONTAINERAPPS_ENV \
  --internal-only false \
  --infrastructure-subnet-resource-id /subscriptions/{sub}/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.Network/virtualNetworks/raksha-vnet/subnets/container-apps

# Restrict database access
az postgres flexible-server firewall-rule create \
  --resource-group $RESOURCE_GROUP \
  --name $DB_SERVER_NAME \
  --rule-name "AllowContainerApps" \
  --start-ip-address <container-app-outbound-ip> \
  --end-ip-address <container-app-outbound-ip>

# Delete allow all rule
az postgres flexible-server firewall-rule delete \
  --resource-group $RESOURCE_GROUP \
  --name $DB_SERVER_NAME \
  --rule-name "AllowAll" \
  --yes
```

### 9.2 API Security Headers

Ensure in `app/__init__.py`:

```python
@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Content-Security-Policy'] = "default-src 'self'"
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response
```

### 9.3 Rate Limiting

```python
# Already implemented in app with Flask-Limiter
# Limits:
# - Registration: 5/hour
# - OTP verification: 10/hour
# - SOS trigger: 10/minute
# - General API: 100/minute
```

### 9.4 Secret Rotation

```bash
# Rotate JWT secret (quarterly)
NEW_JWT_SECRET=$(openssl rand -base64 32)
az containerapp secret set \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --secrets jwt-secret="$NEW_JWT_SECRET"

# Rotate database password (quarterly)
NEW_DB_PASSWORD=$(openssl rand -base64 24)
az postgres flexible-server update \
  --resource-group $RESOURCE_GROUP \
  --name $DB_SERVER_NAME \
  --admin-password "$NEW_DB_PASSWORD"
# Update DATABASE_URL secret
```

---

## 10. Production Checklist

### Pre-Launch Checklist

#### Infrastructure
- [ ] PostgreSQL Flexible Server provisioned
- [ ] Redis Cache provisioned
- [ ] Blob Storage configured
- [ ] Container Registry created
- [ ] Container Apps deployed
- [ ] Custom domain configured
- [ ] SSL certificate active
- [ ] Key Vault secrets stored

#### Security
- [ ] ENCRYPTION_KEY set (not default)
- [ ] JWT_SECRET_KEY set (not default)
- [ ] Database firewall configured
- [ ] CORS origins restricted
- [ ] Rate limiting enabled
- [ ] HTTPS enforced
- [ ] Security headers configured

#### SMS Services
- [ ] Exotel account verified
- [ ] SMS templates approved
- [ ] Virtual number assigned
- [ ] Webhook signature validation enabled
- [ ] Backup SMS provider (MSG91) configured

#### Monitoring
- [ ] Application Insights enabled
- [ ] Error rate alerts configured
- [ ] Latency alerts configured
- [ ] Log Analytics workspace setup
- [ ] Dashboard created

#### Mobile Apps
- [ ] Production API URL configured
- [ ] Android signed with release key
- [ ] iOS provisioning profile configured
- [ ] Push notifications working
- [ ] Deep links configured

#### CI/CD
- [ ] GitHub Actions workflow active
- [ ] Azure service principal created
- [ ] Secrets configured in GitHub
- [ ] Automated tests passing

### Post-Launch Monitoring

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| API Uptime | 99.9% | < 99% |
| Response Time (p95) | < 500ms | > 2000ms |
| Error Rate | < 0.1% | > 1% |
| SOS Delivery Time | < 5s | > 10s |
| SMS Delivery Rate | > 99% | < 95% |

---

## 11. Troubleshooting

### Common Issues

#### API not responding
```bash
# Check container logs
az containerapp logs show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --tail 100

# Check container status
az containerapp show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --query "properties.runningStatus"
```

#### Database connection failed
```bash
# Test connection
psql "postgresql://${DB_ADMIN}@${DB_SERVER_NAME}.postgres.database.azure.com:5432/${DB_NAME}?sslmode=require"

# Check firewall rules
az postgres flexible-server firewall-rule list \
  --resource-group $RESOURCE_GROUP \
  --name $DB_SERVER_NAME
```

#### Redis connection failed
```bash
# Test connection
redis-cli -h ${REDIS_NAME}.redis.cache.windows.net -p 6380 -a $REDIS_KEY --tls PING

# Check status
az redis show \
  --resource-group $RESOURCE_GROUP \
  --name $REDIS_NAME \
  --query "provisioningState"
```

#### SMS not sending
```bash
# Check Exotel logs
curl -X GET "https://$EXOTEL_SID:$EXOTEL_TOKEN@api.exotel.com/v1/Accounts/$EXOTEL_SID/Calls" | jq

# Verify webhook
curl -X POST https://your-api/api/sms/status \
  -H "Content-Type: application/json" \
  -d '{"status": "test"}'
```

#### Mobile app connection issues
```bash
# Verify API is accessible
curl -v https://raksha-api.azurecontainerapps.io/health

# Check CORS headers
curl -I -X OPTIONS https://raksha-api.azurecontainerapps.io/api/users/register \
  -H "Origin: http://localhost" \
  -H "Access-Control-Request-Method: POST"
```

---

## Quick Reference

### Essential URLs

| Service | URL |
|---------|-----|
| API | https://raksha-api.azurecontainerapps.io |
| Azure Portal | https://portal.azure.com |
| Container Logs | Azure Portal → Container Apps → Logs |
| Database | Azure Portal → PostgreSQL → Query Editor |

### Essential Commands

```bash
# View logs
az containerapp logs show -g raksha-prod-rg -n raksha-api --tail 50

# Restart app
az containerapp revision restart -g raksha-prod-rg -n raksha-api

# Scale app
az containerapp update -g raksha-prod-rg -n raksha-api --min-replicas 2 --max-replicas 10

# Update image
az containerapp update -g raksha-prod-rg -n raksha-api --image rakshaacr.azurecr.io/raksha-api:v1.0.1
```

### Support Contacts

- **Azure Support**: [azure.microsoft.com/support](https://azure.microsoft.com/support)
- **Exotel Support**: support@exotel.com
- **RAKSHA Team**: support@raksha-sos.org

---

**Last Updated:** March 2026  
**Version:** 1.0.0
