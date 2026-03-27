#!/bin/bash
# RAKSHA SOS - Azure Quick Deploy Script
# Usage: ./deploy.sh [environment] 
# Example: ./deploy.sh production

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
ENVIRONMENT=${1:-production}
RESOURCE_GROUP="raksha-${ENVIRONMENT}-rg"
LOCATION="centralindia"
DB_SERVER_NAME="raksha-db-${ENVIRONMENT}"
DB_NAME="raksha"
REDIS_NAME="raksha-redis-${ENVIRONMENT}"
STORAGE_ACCOUNT="rakshastorage${ENVIRONMENT}"
ACR_NAME="rakshaacr${ENVIRONMENT}"
CONTAINERAPPS_ENV="raksha-env-${ENVIRONMENT}"
APP_NAME="raksha-api"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  RAKSHA SOS - Azure Deployment${NC}"
echo -e "${GREEN}  Environment: ${ENVIRONMENT}${NC}"
echo -e "${GREEN}========================================${NC}"

# Check Azure CLI login
echo -e "\n${YELLOW}Checking Azure login...${NC}"
if ! az account show &> /dev/null; then
    echo -e "${RED}Not logged in to Azure. Running 'az login'...${NC}"
    az login
fi

SUBSCRIPTION=$(az account show --query name -o tsv)
echo -e "${GREEN}Using subscription: ${SUBSCRIPTION}${NC}"

# Step 1: Create Resource Group
echo -e "\n${YELLOW}Step 1: Creating Resource Group...${NC}"
az group create \
    --name $RESOURCE_GROUP \
    --location $LOCATION \
    --tags Environment=$ENVIRONMENT Project=RAKSHA \
    --output none
echo -e "${GREEN}✓ Resource Group created${NC}"

# Step 2: Create PostgreSQL
echo -e "\n${YELLOW}Step 2: Creating PostgreSQL Database...${NC}"
DB_ADMIN="rakshaadmin"
DB_PASSWORD=$(openssl rand -base64 24 | tr -dc 'a-zA-Z0-9' | head -c 24)
echo -e "${YELLOW}Database password: ${DB_PASSWORD}${NC}"
echo -e "${RED}⚠️  SAVE THIS PASSWORD SECURELY!${NC}"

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
    --high-availability Disabled \
    --output none

az postgres flexible-server db create \
    --resource-group $RESOURCE_GROUP \
    --server-name $DB_SERVER_NAME \
    --database-name $DB_NAME \
    --output none
echo -e "${GREEN}✓ PostgreSQL created${NC}"

DATABASE_URL="postgresql://${DB_ADMIN}:${DB_PASSWORD}@${DB_SERVER_NAME}.postgres.database.azure.com:5432/${DB_NAME}?sslmode=require"

# Step 3: Create Redis
echo -e "\n${YELLOW}Step 3: Creating Redis Cache (this takes ~15 minutes)...${NC}"
az redis create \
    --resource-group $RESOURCE_GROUP \
    --name $REDIS_NAME \
    --location $LOCATION \
    --sku Basic \
    --vm-size c0 \
    --enable-non-ssl-port false \
    --output none

echo -e "${YELLOW}Waiting for Redis provisioning...${NC}"
az redis wait --resource-group $RESOURCE_GROUP --name $REDIS_NAME --created

REDIS_KEY=$(az redis list-keys \
    --resource-group $RESOURCE_GROUP \
    --name $REDIS_NAME \
    --query primaryKey \
    --output tsv)
REDIS_URL="rediss://:${REDIS_KEY}@${REDIS_NAME}.redis.cache.windows.net:6380/0"
echo -e "${GREEN}✓ Redis created${NC}"

# Step 4: Create Blob Storage
echo -e "\n${YELLOW}Step 4: Creating Blob Storage...${NC}"
az storage account create \
    --resource-group $RESOURCE_GROUP \
    --name $STORAGE_ACCOUNT \
    --location $LOCATION \
    --sku Standard_LRS \
    --kind StorageV2 \
    --https-only true \
    --min-tls-version TLS1_2 \
    --output none

az storage container create \
    --account-name $STORAGE_ACCOUNT \
    --name raksha-evidence \
    --public-access off \
    --auth-mode login \
    --output none 2>/dev/null || true

STORAGE_CONNECTION=$(az storage account show-connection-string \
    --resource-group $RESOURCE_GROUP \
    --name $STORAGE_ACCOUNT \
    --query connectionString \
    --output tsv)
echo -e "${GREEN}✓ Blob Storage created${NC}"

# Step 5: Create Container Registry
echo -e "\n${YELLOW}Step 5: Creating Container Registry...${NC}"
az acr create \
    --resource-group $RESOURCE_GROUP \
    --name $ACR_NAME \
    --sku Basic \
    --admin-enabled true \
    --output none

ACR_USERNAME=$(az acr credential show --name $ACR_NAME --query username --output tsv)
ACR_PASSWORD=$(az acr credential show --name $ACR_NAME --query "passwords[0].value" --output tsv)
echo -e "${GREEN}✓ Container Registry created${NC}"

# Step 6: Build and Push Docker Image
echo -e "\n${YELLOW}Step 6: Building and pushing Docker image...${NC}"
az acr login --name $ACR_NAME

if [ -f "Dockerfile" ]; then
    docker build -t ${ACR_NAME}.azurecr.io/raksha-api:latest .
    docker push ${ACR_NAME}.azurecr.io/raksha-api:latest
    echo -e "${GREEN}✓ Docker image pushed${NC}"
else
    echo -e "${YELLOW}⚠️  No Dockerfile found. Skipping image build.${NC}"
fi

# Step 7: Create Container Apps Environment
echo -e "\n${YELLOW}Step 7: Creating Container Apps Environment...${NC}"
az containerapp env create \
    --resource-group $RESOURCE_GROUP \
    --name $CONTAINERAPPS_ENV \
    --location $LOCATION \
    --output none
echo -e "${GREEN}✓ Container Apps Environment created${NC}"

# Step 8: Generate Secrets
echo -e "\n${YELLOW}Step 8: Generating secrets...${NC}"
JWT_SECRET=$(openssl rand -base64 32)
ENCRYPTION_KEY=$(openssl rand -base64 32)

# Step 9: Deploy Container App
echo -e "\n${YELLOW}Step 9: Deploying Container App...${NC}"
az containerapp create \
    --resource-group $RESOURCE_GROUP \
    --name $APP_NAME \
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
    --secrets \
        database-url="$DATABASE_URL" \
        redis-url="$REDIS_URL" \
        storage-connection="$STORAGE_CONNECTION" \
        jwt-secret="$JWT_SECRET" \
        encryption-key="$ENCRYPTION_KEY" \
    --env-vars \
        FLASK_ENV=production \
        DATABASE_URL=secretref:database-url \
        REDIS_URL=secretref:redis-url \
        AZURE_STORAGE_CONNECTION_STRING=secretref:storage-connection \
        JWT_SECRET_KEY=secretref:jwt-secret \
        ENCRYPTION_KEY=secretref:encryption-key \
    --output none

APP_URL=$(az containerapp show \
    --resource-group $RESOURCE_GROUP \
    --name $APP_NAME \
    --query "properties.configuration.ingress.fqdn" \
    --output tsv)
echo -e "${GREEN}✓ Container App deployed${NC}"

# Summary
echo -e "\n${GREEN}========================================${NC}"
echo -e "${GREEN}  Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo -e ""
echo -e "${YELLOW}API URL:${NC} https://${APP_URL}"
echo -e "${YELLOW}Health Check:${NC} https://${APP_URL}/health"
echo -e ""
echo -e "${YELLOW}Database URL:${NC} (stored as secret)"
echo -e "${YELLOW}Redis URL:${NC} (stored as secret)"
echo -e ""
echo -e "${RED}⚠️  IMPORTANT: Save these credentials securely:${NC}"
echo -e "Database Password: ${DB_PASSWORD}"
echo -e "ACR Username: ${ACR_USERNAME}"
echo -e "ACR Password: ${ACR_PASSWORD}"
echo -e ""
echo -e "${YELLOW}Next Steps:${NC}"
echo -e "1. Configure SMS provider (Exotel) environment variables"
echo -e "2. Update mobile app config with API URL"
echo -e "3. Set up monitoring alerts"
echo -e "4. Configure custom domain (optional)"
echo -e ""
echo -e "Test the deployment:"
echo -e "  curl https://${APP_URL}/health"
echo -e ""

# Save configuration to file
CONFIG_FILE="deployment-${ENVIRONMENT}.env"
cat > $CONFIG_FILE << EOF
# RAKSHA ${ENVIRONMENT} Deployment Configuration
# Generated: $(date)

# API
API_URL=https://${APP_URL}

# Database
DATABASE_URL=${DATABASE_URL}

# Redis  
REDIS_URL=${REDIS_URL}

# Storage
AZURE_STORAGE_CONNECTION_STRING=${STORAGE_CONNECTION}

# Container Registry
ACR_NAME=${ACR_NAME}
ACR_USERNAME=${ACR_USERNAME}
ACR_PASSWORD=${ACR_PASSWORD}

# Secrets
JWT_SECRET=${JWT_SECRET}
ENCRYPTION_KEY=${ENCRYPTION_KEY}
EOF

echo -e "${GREEN}Configuration saved to: ${CONFIG_FILE}${NC}"
echo -e "${RED}⚠️  Keep this file secure and do not commit to git!${NC}"
