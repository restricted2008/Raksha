# 🚀 RAKSHA Complete Azure Deployment Guide

Step-by-step guide to deploy RAKSHA SOS platform to Microsoft Azure with all services configured.

---

## 📋 Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Azure Account Setup](#2-azure-account-setup)
3. [Resource Group Creation](#3-resource-group-creation)
4. [PostgreSQL Database](#4-postgresql-database)
5. [Redis Cache](#5-redis-cache)
6. [Azure Blob Storage](#6-azure-blob-storage)
7. [Container Registry](#7-container-registry)
8. [Container Apps Deployment](#8-container-apps-deployment)
9. [Custom Domain & SSL](#9-custom-domain--ssl)
10. [Environment Variables](#10-environment-variables)
11. [SMS & Email Services](#11-sms--email-services)
12. [Monitoring & Alerts](#12-monitoring--alerts)
13. [CI/CD Pipeline](#13-cicd-pipeline)
14. [Post-Deployment Verification](#14-post-deployment-verification)
15. [Cost Optimization](#15-cost-optimization)
16. [Troubleshooting](#16-troubleshooting)

---

## 1. Prerequisites

### Required Tools

```bash
# Install Azure CLI
# Windows (PowerShell as Admin)
winget install Microsoft.AzureCLI

# macOS
brew install azure-cli

# Linux
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Verify installation
az --version
```

### Required Accounts
- **Azure Account** with active subscription
- **GitHub Account** (for CI/CD)
- **Exotel Account** (for SMS/calls in India)
- **Domain Name** (optional but recommended)

### Login to Azure

```bash
# Login to Azure
az login

# Set default subscription (if you have multiple)
az account list --output table
az account set --subscription "Your-Subscription-Name"

# Verify
az account show
```

---

## 2. Azure Account Setup

### Create Service Principal (for CI/CD)

```bash
# Create service principal for GitHub Actions
az ad sp create-for-rbac \
  --name "raksha-github-actions" \
  --role contributor \
  --scopes /subscriptions/YOUR_SUBSCRIPTION_ID \
  --sdk-auth

# Save the JSON output - you'll need it for GitHub secrets
```

### Enable Required Providers

```bash
# Register required resource providers
az provider register --namespace Microsoft.ContainerRegistry
az provider register --namespace Microsoft.App
az provider register --namespace Microsoft.DBforPostgreSQL
az provider register --namespace Microsoft.Cache
az provider register --namespace Microsoft.Storage
az provider register --namespace Microsoft.OperationalInsights
```

---

## 3. Resource Group Creation

```bash
# Set variables (customize these)
RESOURCE_GROUP="raksha-prod"
LOCATION="centralindia"  # Choose: centralindia, southindia, or nearest to users

# Create resource group
az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION \
  --tags project=raksha environment=production

# Verify
az group show --name $RESOURCE_GROUP
```

---

## 4. PostgreSQL Database

### Create PostgreSQL Flexible Server

```bash
# Generate secure password
DB_PASSWORD=$(openssl rand -base64 24 | tr -dc 'a-zA-Z0-9' | head -c 24)
echo "Save this password securely: $DB_PASSWORD"

# Create PostgreSQL server
az postgres flexible-server create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-db-server \
  --location $LOCATION \
  --admin-user rakshaadmin \
  --admin-password "$DB_PASSWORD" \
  --sku-name Standard_B1ms \
  --tier Burstable \
  --storage-size 32 \
  --version 15 \
  --high-availability Disabled \
  --tags project=raksha

# Create database
az postgres flexible-server db create \
  --resource-group $RESOURCE_GROUP \
  --server-name raksha-db-server \
  --database-name raksha_sos

# Configure firewall (allow Azure services)
az postgres flexible-server firewall-rule create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-db-server \
  --rule-name AllowAzureServices \
  --start-ip-address 0.0.0.0 \
  --end-ip-address 0.0.0.0

# Enable required extensions
az postgres flexible-server parameter set \
  --resource-group $RESOURCE_GROUP \
  --server-name raksha-db-server \
  --name azure.extensions \
  --value "UUID-OSSP"
```

### Get Connection String

```bash
# Get server hostname
DB_HOST=$(az postgres flexible-server show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-db-server \
  --query fullyQualifiedDomainName \
  --output tsv)

echo "DATABASE_URL=postgresql://rakshaadmin:${DB_PASSWORD}@${DB_HOST}:5432/raksha_sos?sslmode=require"
```

---

## 5. Redis Cache

### Create Azure Cache for Redis

```bash
# Create Redis cache (Basic tier for dev, Standard for prod)
az redis create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-redis \
  --location $LOCATION \
  --sku Basic \
  --vm-size c0 \
  --tags project=raksha

# Wait for deployment (takes 15-20 minutes)
az redis show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-redis \
  --query provisioningState

# Get Redis connection details
REDIS_HOST=$(az redis show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-redis \
  --query hostName \
  --output tsv)

REDIS_KEY=$(az redis list-keys \
  --resource-group $RESOURCE_GROUP \
  --name raksha-redis \
  --query primaryKey \
  --output tsv)

REDIS_PORT=$(az redis show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-redis \
  --query sslPort \
  --output tsv)

echo "REDIS_URL=rediss://:${REDIS_KEY}@${REDIS_HOST}:${REDIS_PORT}/0"
```

---

## 6. Azure Blob Storage

### Create Storage Account

```bash
# Create storage account (name must be globally unique)
STORAGE_ACCOUNT="rakshaevidence$(openssl rand -hex 4)"

az storage account create \
  --resource-group $RESOURCE_GROUP \
  --name $STORAGE_ACCOUNT \
  --location $LOCATION \
  --sku Standard_LRS \
  --kind StorageV2 \
  --access-tier Hot \
  --https-only true \
  --min-tls-version TLS1_2 \
  --tags project=raksha

# Create container for evidence files
az storage container create \
  --account-name $STORAGE_ACCOUNT \
  --name raksha-evidence \
  --auth-mode login

# Get connection string
STORAGE_CONNECTION=$(az storage account show-connection-string \
  --resource-group $RESOURCE_GROUP \
  --name $STORAGE_ACCOUNT \
  --query connectionString \
  --output tsv)

echo "AZURE_STORAGE_CONNECTION_STRING=$STORAGE_CONNECTION"
```

### Configure CORS (for direct uploads)

```bash
az storage cors add \
  --account-name $STORAGE_ACCOUNT \
  --services b \
  --methods GET PUT POST DELETE HEAD OPTIONS \
  --origins "https://api.raksha-sos.org" "https://raksha-sos.org" \
  --allowed-headers "*" \
  --exposed-headers "*" \
  --max-age 3600
```

---

## 7. Container Registry

### Create Azure Container Registry

```bash
# Create container registry
az acr create \
  --resource-group $RESOURCE_GROUP \
  --name raksharegistry \
  --sku Basic \
  --admin-enabled true \
  --tags project=raksha

# Get registry credentials
ACR_SERVER=$(az acr show \
  --resource-group $RESOURCE_GROUP \
  --name raksharegistry \
  --query loginServer \
  --output tsv)

ACR_USERNAME=$(az acr credential show \
  --resource-group $RESOURCE_GROUP \
  --name raksharegistry \
  --query username \
  --output tsv)

ACR_PASSWORD=$(az acr credential show \
  --resource-group $RESOURCE_GROUP \
  --name raksharegistry \
  --query "passwords[0].value" \
  --output tsv)

echo "ACR Server: $ACR_SERVER"
echo "ACR Username: $ACR_USERNAME"
```

### Build and Push Docker Image

```bash
# Login to ACR
az acr login --name raksharegistry

# Build and push image
cd /path/to/Raksha

# Option 1: Build locally and push
docker build -t raksharegistry.azurecr.io/raksha-api:latest .
docker push raksharegistry.azurecr.io/raksha-api:latest

# Option 2: Build in Azure (recommended)
az acr build \
  --registry raksharegistry \
  --image raksha-api:latest \
  --image raksha-api:v1.0.0 \
  .
```

---

## 8. Container Apps Deployment

### Create Container Apps Environment

```bash
# Create Log Analytics workspace
az monitor log-analytics workspace create \
  --resource-group $RESOURCE_GROUP \
  --workspace-name raksha-logs \
  --location $LOCATION

LOG_WORKSPACE_ID=$(az monitor log-analytics workspace show \
  --resource-group $RESOURCE_GROUP \
  --workspace-name raksha-logs \
  --query customerId \
  --output tsv)

LOG_WORKSPACE_KEY=$(az monitor log-analytics workspace get-shared-keys \
  --resource-group $RESOURCE_GROUP \
  --workspace-name raksha-logs \
  --query primarySharedKey \
  --output tsv)

# Create Container Apps environment
az containerapp env create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-env \
  --location $LOCATION \
  --logs-workspace-id $LOG_WORKSPACE_ID \
  --logs-workspace-key $LOG_WORKSPACE_KEY
```

### Deploy Container App

```bash
# Generate secrets
SECRET_KEY=$(openssl rand -hex 32)
JWT_SECRET=$(openssl rand -hex 32)
ENCRYPTION_KEY=$(openssl rand -base64 32 | tr -d '\n')

# Create the container app
az containerapp create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --environment raksha-env \
  --image raksharegistry.azurecr.io/raksha-api:latest \
  --registry-server $ACR_SERVER \
  --registry-username $ACR_USERNAME \
  --registry-password $ACR_PASSWORD \
  --target-port 5000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 10 \
  --cpu 0.5 \
  --memory 1Gi \
  --env-vars \
    "FLASK_ENV=production" \
    "DATABASE_URL=postgresql://rakshaadmin:${DB_PASSWORD}@${DB_HOST}:5432/raksha_sos?sslmode=require" \
    "REDIS_URL=rediss://:${REDIS_KEY}@${REDIS_HOST}:${REDIS_PORT}/0" \
    "RATELIMIT_STORAGE_URL=rediss://:${REDIS_KEY}@${REDIS_HOST}:${REDIS_PORT}/1" \
    "AZURE_STORAGE_CONNECTION_STRING=${STORAGE_CONNECTION}" \
    "AZURE_STORAGE_CONTAINER=raksha-evidence" \
    "SECRET_KEY=${SECRET_KEY}" \
    "JWT_SECRET_KEY=${JWT_SECRET}" \
    "ENCRYPTION_KEY=${ENCRYPTION_KEY}" \
    "CORS_ORIGINS=https://raksha-sos.org,https://app.raksha-sos.org" \
    "LOG_LEVEL=INFO" \
    "BLOCKCHAIN_ENABLED=true" \
    "BLOCKCHAIN_DIFFICULTY=4"

# Get the app URL
APP_URL=$(az containerapp show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --query properties.configuration.ingress.fqdn \
  --output tsv)

echo "App deployed at: https://$APP_URL"
```

### Run Database Migrations

```bash
# Execute migration command in container
az containerapp exec \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --command "flask db upgrade"
```

---

## 9. Custom Domain & SSL

### Add Custom Domain

```bash
# Add custom domain
az containerapp hostname add \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --hostname api.raksha-sos.org

# Get TXT record for verification
az containerapp hostname show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --hostname api.raksha-sos.org
```

### DNS Configuration

Add these records to your DNS provider:

```
Type    Name    Value
CNAME   api     raksha-api.<region>.azurecontainerapps.io
TXT     asuid   <verification-id-from-above>
```

### Enable Managed Certificate

```bash
# After DNS propagation, bind certificate
az containerapp hostname bind \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --hostname api.raksha-sos.org \
  --environment raksha-env \
  --validation-method CNAME
```

---

## 10. Environment Variables

### Complete Environment Configuration

```bash
# Update all environment variables
az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --set-env-vars \
    "FLASK_ENV=production" \
    "SECRET_KEY=secretref:secret-key" \
    "JWT_SECRET_KEY=secretref:jwt-secret" \
    "JWT_ACCESS_TOKEN_EXPIRES=3600" \
    "DATABASE_URL=secretref:database-url" \
    "REDIS_URL=secretref:redis-url" \
    "RATELIMIT_STORAGE_URL=secretref:ratelimit-url" \
    "RATE_LIMIT_PER_MINUTE=60" \
    "AZURE_STORAGE_CONNECTION_STRING=secretref:storage-connection" \
    "AZURE_STORAGE_CONTAINER=raksha-evidence" \
    "ENCRYPTION_KEY=secretref:encryption-key" \
    "EXOTEL_SID=secretref:exotel-sid" \
    "EXOTEL_TOKEN=secretref:exotel-token" \
    "EXOTEL_VIRTUAL_NUMBER=+91XXXXXXXXXX" \
    "MSG91_API_KEY=secretref:msg91-key" \
    "MSG91_SENDER_ID=RAKSHA" \
    "SMTP_HOST=smtp.gmail.com" \
    "SMTP_PORT=587" \
    "SMTP_USERNAME=secretref:smtp-user" \
    "SMTP_PASSWORD=secretref:smtp-pass" \
    "MAIL_DEFAULT_SENDER=noreply@raksha-sos.org" \
    "NGO_ALERT_EMAILS=ngo@example.com" \
    "CORS_ORIGINS=https://raksha-sos.org,https://app.raksha-sos.org" \
    "LOG_LEVEL=INFO" \
    "BLOCKCHAIN_ENABLED=true" \
    "BLOCKCHAIN_DIFFICULTY=4"
```

### Store Secrets Securely

```bash
# Create secrets
az containerapp secret set \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --secrets \
    "secret-key=${SECRET_KEY}" \
    "jwt-secret=${JWT_SECRET}" \
    "encryption-key=${ENCRYPTION_KEY}" \
    "database-url=postgresql://rakshaadmin:${DB_PASSWORD}@${DB_HOST}:5432/raksha_sos?sslmode=require" \
    "redis-url=rediss://:${REDIS_KEY}@${REDIS_HOST}:${REDIS_PORT}/0" \
    "ratelimit-url=rediss://:${REDIS_KEY}@${REDIS_HOST}:${REDIS_PORT}/1" \
    "storage-connection=${STORAGE_CONNECTION}"
```

---

## 11. SMS & Email Services

### Exotel Setup (India)

1. **Create Account:** https://exotel.com/signup
2. **Get Credentials:** Dashboard → API Settings
3. **Purchase Virtual Number** for missed call SOS
4. **Configure Webhook:**
   ```
   Dashboard → App Bazaar → Create App
   Type: Passthru
   URL: https://api.raksha-sos.org/api/sos/exotel-webhook
   Method: POST
   Events: Missed Call ✓
   ```

### MSG91 Setup (Backup SMS)

1. **Create Account:** https://msg91.com
2. **Get API Key:** Dashboard → API Keys
3. **Create Sender ID:** "RAKSHA" (requires DLT registration in India)
4. **Register Templates** for OTP and alerts

### Email Setup (Gmail SMTP)

1. **Enable 2FA** on Google Account
2. **Generate App Password:**
   - Google Account → Security → App Passwords
   - Select "Mail" → Generate
3. **Use the 16-character password** as SMTP_PASSWORD

### Alternative: Azure Communication Services

```bash
# Create Communication Services
az communication create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-comm \
  --data-location India

# Get connection string
az communication list-key \
  --resource-group $RESOURCE_GROUP \
  --name raksha-comm
```

---

## 12. Monitoring & Alerts

### Create Alert Rules

```bash
# High CPU alert
az monitor metrics alert create \
  --resource-group $RESOURCE_GROUP \
  --name "raksha-high-cpu" \
  --scopes "/subscriptions/YOUR_SUB/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.App/containerApps/raksha-api" \
  --condition "avg Percentage CPU > 80" \
  --window-size 5m \
  --evaluation-frequency 1m \
  --action-group "/subscriptions/YOUR_SUB/resourceGroups/$RESOURCE_GROUP/providers/microsoft.insights/actionGroups/raksha-alerts"

# High memory alert
az monitor metrics alert create \
  --resource-group $RESOURCE_GROUP \
  --name "raksha-high-memory" \
  --scopes "/subscriptions/YOUR_SUB/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.App/containerApps/raksha-api" \
  --condition "avg Memory Working Set Bytes > 800000000" \
  --window-size 5m

# Create action group for notifications
az monitor action-group create \
  --resource-group $RESOURCE_GROUP \
  --name raksha-alerts \
  --short-name RakshaAlert \
  --email devops@raksha-sos.org \
  --sms "+91XXXXXXXXXX"
```

### Application Insights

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

# Add to container app
az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --set-env-vars "APPINSIGHTS_INSTRUMENTATIONKEY=$APPINSIGHTS_KEY"
```

---

## 13. CI/CD Pipeline

### GitHub Actions Workflow

Create `.github/workflows/deploy.yml`:

```yaml
name: Deploy to Azure

on:
  push:
    branches: [main]
  workflow_dispatch:

env:
  AZURE_CONTAINER_REGISTRY: raksharegistry.azurecr.io
  IMAGE_NAME: raksha-api
  RESOURCE_GROUP: raksha-prod
  CONTAINER_APP: raksha-api

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      redis:
        image: redis:7-alpine
        ports:
          - 6379:6379
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          
      - name: Install dependencies
        run: pip install -r requirements.txt
        
      - name: Run tests
        run: pytest tests/ -v
        env:
          FLASK_ENV: testing
          REDIS_URL: redis://localhost:6379/0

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
        uses: azure/docker-login@v1
        with:
          login-server: ${{ env.AZURE_CONTAINER_REGISTRY }}
          username: ${{ secrets.ACR_USERNAME }}
          password: ${{ secrets.ACR_PASSWORD }}
          
      - name: Build and push image
        run: |
          docker build -t ${{ env.AZURE_CONTAINER_REGISTRY }}/${{ env.IMAGE_NAME }}:${{ github.sha }} .
          docker build -t ${{ env.AZURE_CONTAINER_REGISTRY }}/${{ env.IMAGE_NAME }}:latest .
          docker push ${{ env.AZURE_CONTAINER_REGISTRY }}/${{ env.IMAGE_NAME }}:${{ github.sha }}
          docker push ${{ env.AZURE_CONTAINER_REGISTRY }}/${{ env.IMAGE_NAME }}:latest
          
      - name: Deploy to Container Apps
        uses: azure/container-apps-deploy-action@v1
        with:
          resourceGroup: ${{ env.RESOURCE_GROUP }}
          containerAppName: ${{ env.CONTAINER_APP }}
          imageToDeploy: ${{ env.AZURE_CONTAINER_REGISTRY }}/${{ env.IMAGE_NAME }}:${{ github.sha }}
```

### GitHub Secrets Required

Add these secrets to your GitHub repository:

| Secret | Description |
|--------|-------------|
| `AZURE_CREDENTIALS` | Service principal JSON from step 2 |
| `ACR_USERNAME` | Container registry username |
| `ACR_PASSWORD` | Container registry password |

---

## 14. Post-Deployment Verification

### Health Check

```bash
# Test health endpoint
curl https://api.raksha-sos.org/health

# Expected response:
{
  "status": "ok",
  "database": "ok",
  "redis": "ok",
  "blockchain": "ok",
  "blockchain_blocks": 1,
  "version": "2.0.0"
}
```

### API Tests

```bash
# Test user registration
curl -X POST https://api.raksha-sos.org/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Test User", "phone": "+919876543210"}'

# Test blockchain (requires auth)
TOKEN="your-jwt-token"
curl https://api.raksha-sos.org/api/blockchain/chain \
  -H "Authorization: Bearer $TOKEN"
```

### Database Verification

```bash
# Connect to database (use Azure Portal or psql)
psql "postgresql://rakshaadmin:PASSWORD@raksha-db-server.postgres.database.azure.com:5432/raksha_sos?sslmode=require"

# Check tables
\dt

# Check genesis block
SELECT * FROM evidence_block WHERE block_index = 0;
```

### Security Checklist

```bash
# Test CORS (should fail from unauthorized origin)
curl -H "Origin: https://evil.com" \
  -X OPTIONS \
  https://api.raksha-sos.org/api/users/register

# Test rate limiting
for i in {1..15}; do
  curl -X POST https://api.raksha-sos.org/api/users/register \
    -H "Content-Type: application/json" \
    -d '{"name": "Test", "phone": "+919876543210"}'
done
# Should get 429 after limit
```

---

## 15. Cost Optimization

### Estimated Monthly Costs (Production)

| Resource | SKU | Est. Cost (INR) |
|----------|-----|-----------------|
| Container Apps | 0.5 vCPU, 1GB | ₹2,500/mo |
| PostgreSQL | B1ms (1 vCore) | ₹3,000/mo |
| Redis | Basic C0 | ₹1,200/mo |
| Storage | LRS 50GB | ₹100/mo |
| Container Registry | Basic | ₹400/mo |
| **Total** | | **~₹7,200/mo** |

### Cost Saving Tips

1. **Use Reserved Instances** for PostgreSQL (1-year = 40% savings)
2. **Auto-scaling** to 0 during low traffic
3. **Basic Redis** for dev, Standard for prod
4. **Lifecycle policies** for blob storage

```bash
# Set auto-scaling to 0 for dev
az containerapp update \
  --resource-group raksha-dev \
  --name raksha-api \
  --min-replicas 0 \
  --max-replicas 3
```

---

## 16. Troubleshooting

### View Logs

```bash
# Stream live logs
az containerapp logs show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --follow

# Query historical logs
az containerapp logs show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --tail 100
```

### Common Issues

#### 1. Database Connection Failed
```bash
# Check firewall rules
az postgres flexible-server firewall-rule list \
  --resource-group $RESOURCE_GROUP \
  --name raksha-db-server

# Add container app outbound IPs
az containerapp show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --query outboundIpAddresses
```

#### 2. Redis Connection Failed
```bash
# Check if SSL is required (Azure Redis requires SSL)
# Ensure URL starts with rediss:// (not redis://)

# Test connectivity
az redis show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-redis \
  --query sslPort
```

#### 3. Container Won't Start
```bash
# Check revision status
az containerapp revision list \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api

# Get detailed logs
az containerapp logs show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --revision <revision-name>
```

#### 4. 502 Bad Gateway
```bash
# Check if app is listening on correct port
# Dockerfile should EXPOSE 5000
# Container app target-port should be 5000

az containerapp show \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --query properties.configuration.ingress
```

---

## Quick Reference Commands

```bash
# View all resources
az resource list --resource-group $RESOURCE_GROUP --output table

# Restart container app
az containerapp revision restart \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api

# Scale manually
az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --min-replicas 2 \
  --max-replicas 5

# Update image
az containerapp update \
  --resource-group $RESOURCE_GROUP \
  --name raksha-api \
  --image raksharegistry.azurecr.io/raksha-api:v2.0.0

# Delete everything (WARNING: irreversible)
az group delete --name $RESOURCE_GROUP --yes --no-wait
```

---

## Support

- **Azure Issues:** https://portal.azure.com → Support + Troubleshooting
- **RAKSHA Issues:** https://github.com/DaredragonDevill/RAKSHA/issues
- **Email:** support@raksha-sos.org

---

**Version:** 2.1 | **Last Updated:** March 2026
