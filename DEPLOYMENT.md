# RAKSHA Azure Deployment Guide
===============================
Generated: 2026-04-03 22:33:02

## 🌐 Live URLs

- **Main Dashboard**: https://raksha-prod-web.yellowbush-d4b10064.centralindia.azurecontainerapps.io
- **Police Portal**: https://raksha-prod-web.yellowbush-d4b10064.centralindia.azurecontainerapps.io/police/
- **Government Portal**: https://raksha-prod-web.yellowbush-d4b10064.centralindia.azurecontainerapps.io/government/  
- **NGO Portal**: https://raksha-prod-web.yellowbush-d4b10064.centralindia.azurecontainerapps.io/ngo/
- **Health Check**: https://raksha-prod-web.yellowbush-d4b10064.centralindia.azurecontainerapps.io/health

## ☁️ Azure Resources

| Resource | Name | Purpose |
|----------|------|---------|
| Container Registry | rakshaacr.azurecr.io | Docker images |
| Web App | raksha-prod-web | Flask application |
| Celery Worker | raksha-prod-worker | Background tasks |
| PostgreSQL | raksha-prod-db.postgres.database.azure.com | Database |
| Storage | rakshaprodstg | Evidence blob storage |
| Key Vault | raksha-prod-kv | Secrets management |

## 🔑 Required API Keys (Configure in Azure)

To enable full functionality, add these secrets in Azure Container Apps:

### 1. Twilio (Primary Voice/SMS)
`ash
az containerapp secret set --name raksha-prod-web --resource-group raksha-rg --secrets \
    twilio-auth-token="YOUR_TWILIO_AUTH_TOKEN"

# Also set as environment variable:
az containerapp update --name raksha-prod-web --resource-group raksha-rg \
    --set-env-vars TWILIO_ACCOUNT_SID=ACxxxx TWILIO_PHONE_NUMBER=+91xxxxxxxxxx
`

### 2. KooKoo (Fallback IVR)
`ash
az containerapp secret set --name raksha-prod-web --resource-group raksha-rg --secrets \
    kookoo-api-key="YOUR_KOOKOO_API_KEY"
`

### 3. Redis (Optional - for rate limiting at scale)
Get a free Redis from https://redis.io/cloud or use Azure Cache for Redis:
`ash
az containerapp secret set --name raksha-prod-web --resource-group raksha-rg --secrets \
    redis-url="rediss://default:PASSWORD@HOST:PORT"
`

### 4. Google Places API (Police Station Finder)
`ash
az containerapp update --name raksha-prod-web --resource-group raksha-rg \
    --set-env-vars GOOGLE_PLACES_API_KEY=YOUR_KEY
`

## 🔄 Deployment Commands

### Rebuild and Deploy
`ash
# Build locally
docker build -t rakshaacr.azurecr.io/raksha:latest .

# Push to ACR  
az acr login --name rakshaacr
docker push rakshaacr.azurecr.io/raksha:latest

# Update container app
az containerapp update --name raksha-prod-web --resource-group raksha-rg \
    --image rakshaacr.azurecr.io/raksha:latest
`

### View Logs
`ash
az containerapp logs show --name raksha-prod-web --resource-group raksha-rg --tail 100
`

### Restart App
`ash
az containerapp revision restart --name raksha-prod-web --resource-group raksha-rg \
    --revision $(az containerapp revision list --name raksha-prod-web --resource-group raksha-rg --query "[0].name" -o tsv)
`

## 📊 Monitoring

- **Azure Portal**: https://portal.azure.com/#@/resource/subscriptions/63ba1493-ac8c-4646-8d7d-e8547a627765/resourceGroups/raksha-rg
- **Container App Logs**: Use z containerapp logs show or Azure Portal
- **Health Endpoint**: https://raksha-prod-web.yellowbush-d4b10064.centralindia.azurecontainerapps.io/health

## 💰 Estimated Monthly Cost

| Service | Tier | Est. Cost |
|---------|------|-----------|
| Container Apps (Web) | 1 vCPU, 2GB | ~$50 |
| Container Apps (Worker) | 0.5 vCPU, 1GB | ~$25 |
| PostgreSQL | B1ms | ~$30 |
| Storage | Standard LRS | ~$5 |
| Container Registry | Basic | ~$5 |
| **Total** | | **~$115/month** |

## ⚠️ Important Notes

1. **Redis**: Currently using in-memory rate limiting. For production scale, add Redis.
2. **SSL**: Azure Container Apps provides automatic HTTPS.
3. **Scaling**: Auto-scales 1-5 replicas based on HTTP traffic.
4. **Backups**: PostgreSQL has 7-day backup retention.

---
Deployed by Copilot CLI | Azure Subscription: Azure subscription 1
