#!/usr/bin/env bash
# ============================================================================
# RAKSHA SOS — Azure Deployment Script
# Deploys to Azure Container Apps with PostgreSQL, Redis, Blob Storage
#
# Prerequisites:
#   1. Azure CLI installed and logged in (az login)
#   2. Docker installed
#   3. Copy params.example.json -> params.json and fill in secrets
#
# Usage:
#   chmod +x azure/deploy.sh
#   ./azure/deploy.sh [environment]     # default: prod
# ============================================================================

set -euo pipefail

ENV="${1:-prod}"
RG="raksha-${ENV}-rg"
ACR_NAME="rakshaacr"
LOCATION="centralindia"
IMAGE_TAG="${GITHUB_SHA:-$(git rev-parse --short HEAD 2>/dev/null || echo latest)}"

echo "╔══════════════════════════════════════════╗"
echo "║  RAKSHA SOS — Azure Deployment           ║"
echo "║  Environment: ${ENV}                     ║"
echo "║  Image Tag:   ${IMAGE_TAG}               ║"
echo "╚══════════════════════════════════════════╝"

# ── Step 1: Create resource group ──
echo "[1/5] Creating resource group..."
az group create --name "$RG" --location "$LOCATION" --tags project=raksha environment="$ENV" -o none

# ── Step 2: Create ACR (if not exists) ──
echo "[2/5] Ensuring container registry..."
az acr show --name "$ACR_NAME" -o none 2>/dev/null || \
  az acr create --name "$ACR_NAME" --resource-group "$RG" --sku Basic --admin-enabled true -o none

# ── Step 3: Build and push Docker image ──
echo "[3/5] Building and pushing Docker image..."
ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
az acr login --name "$ACR_NAME"
docker build -t "${ACR_LOGIN_SERVER}/raksha:${IMAGE_TAG}" -t "${ACR_LOGIN_SERVER}/raksha:latest" .
docker push "${ACR_LOGIN_SERVER}/raksha:${IMAGE_TAG}"
docker push "${ACR_LOGIN_SERVER}/raksha:latest"

# ── Step 4: Deploy infrastructure ──
echo "[4/5] Deploying Azure infrastructure (Bicep)..."
if [ ! -f "azure/params.json" ]; then
  echo "ERROR: azure/params.json not found. Copy params.example.json and fill in values."
  exit 1
fi

az deployment group create \
  --resource-group "$RG" \
  --template-file azure/main.bicep \
  --parameters @azure/params.json \
  --parameters imageTag="$IMAGE_TAG" acrLoginServer="$ACR_LOGIN_SERVER" \
  -o none

# ── Step 5: Get deployment outputs ──
echo "[5/5] Deployment complete!"
echo ""
WEB_URL=$(az deployment group show --resource-group "$RG" --name main --query properties.outputs.webAppUrl.value -o tsv 2>/dev/null || echo "pending...")
echo "════════════════════════════════════════════"
echo "  Web App URL:  ${WEB_URL}"
echo "  Health Check: ${WEB_URL}/health"
echo "════════════════════════════════════════════"
echo ""
echo "Next steps:"
echo "  1. Configure custom domain + SSL certificate"
echo "  2. Set remaining secrets in Key Vault (MSG91, Exotel, etc.)"
echo "  3. Run database migrations: az containerapp exec -n raksha-${ENV}-web -g $RG --command 'flask db upgrade'"
echo "  4. Seed database: az containerapp exec -n raksha-${ENV}-web -g $RG --command 'python scripts/seed_db.py'"
