# RAKSHA SOS - Azure Quick Deploy Script (PowerShell)
# Usage: .\deploy-azure.ps1 [-Environment production]

param(
    [string]$Environment = "production"
)

$ErrorActionPreference = "Stop"

# Configuration
$ResourceGroup = "raksha-$Environment-rg"
$Location = "centralindia"
$DbServerName = "raksha-db-$Environment"
$DbName = "raksha"
$RedisName = "raksha-redis-$Environment"
$StorageAccount = "rakshastorage$Environment"
$AcrName = "rakshaacr$Environment"
$ContainerAppsEnv = "raksha-env-$Environment"
$AppName = "raksha-api"

Write-Host "========================================" -ForegroundColor Green
Write-Host "  RAKSHA SOS - Azure Deployment" -ForegroundColor Green
Write-Host "  Environment: $Environment" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

# Check Azure CLI login
Write-Host "`nChecking Azure login..." -ForegroundColor Yellow
$account = az account show 2>$null | ConvertFrom-Json
if (-not $account) {
    Write-Host "Not logged in to Azure. Running 'az login'..." -ForegroundColor Red
    az login
    $account = az account show | ConvertFrom-Json
}
Write-Host "Using subscription: $($account.name)" -ForegroundColor Green

# Step 1: Create Resource Group
Write-Host "`nStep 1: Creating Resource Group..." -ForegroundColor Yellow
az group create `
    --name $ResourceGroup `
    --location $Location `
    --tags Environment=$Environment Project=RAKSHA `
    --output none
Write-Host "✓ Resource Group created" -ForegroundColor Green

# Step 2: Create PostgreSQL
Write-Host "`nStep 2: Creating PostgreSQL Database..." -ForegroundColor Yellow
$DbAdmin = "rakshaadmin"
$DbPassword = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 24 | ForEach-Object {[char]$_})
Write-Host "Database password: $DbPassword" -ForegroundColor Yellow
Write-Host "⚠️  SAVE THIS PASSWORD SECURELY!" -ForegroundColor Red

az postgres flexible-server create `
    --resource-group $ResourceGroup `
    --name $DbServerName `
    --location $Location `
    --admin-user $DbAdmin `
    --admin-password $DbPassword `
    --sku-name Standard_B2s `
    --tier Burstable `
    --storage-size 32 `
    --version 15 `
    --public-access 0.0.0.0 `
    --high-availability Disabled `
    --output none

az postgres flexible-server db create `
    --resource-group $ResourceGroup `
    --server-name $DbServerName `
    --database-name $DbName `
    --output none
Write-Host "✓ PostgreSQL created" -ForegroundColor Green

$DatabaseUrl = "postgresql://${DbAdmin}:${DbPassword}@${DbServerName}.postgres.database.azure.com:5432/${DbName}?sslmode=require"

# Step 3: Create Redis
Write-Host "`nStep 3: Creating Redis Cache (this takes ~15 minutes)..." -ForegroundColor Yellow
az redis create `
    --resource-group $ResourceGroup `
    --name $RedisName `
    --location $Location `
    --sku Basic `
    --vm-size c0 `
    --enable-non-ssl-port false `
    --output none

Write-Host "Waiting for Redis provisioning..." -ForegroundColor Yellow
az redis wait --resource-group $ResourceGroup --name $RedisName --created

$RedisKey = az redis list-keys `
    --resource-group $ResourceGroup `
    --name $RedisName `
    --query primaryKey `
    --output tsv
$RedisUrl = "rediss://:${RedisKey}@${RedisName}.redis.cache.windows.net:6380/0"
Write-Host "✓ Redis created" -ForegroundColor Green

# Step 4: Create Blob Storage
Write-Host "`nStep 4: Creating Blob Storage..." -ForegroundColor Yellow
az storage account create `
    --resource-group $ResourceGroup `
    --name $StorageAccount `
    --location $Location `
    --sku Standard_LRS `
    --kind StorageV2 `
    --https-only true `
    --min-tls-version TLS1_2 `
    --output none

az storage container create `
    --account-name $StorageAccount `
    --name raksha-evidence `
    --public-access off `
    --output none 2>$null

$StorageConnection = az storage account show-connection-string `
    --resource-group $ResourceGroup `
    --name $StorageAccount `
    --query connectionString `
    --output tsv
Write-Host "✓ Blob Storage created" -ForegroundColor Green

# Step 5: Create Container Registry
Write-Host "`nStep 5: Creating Container Registry..." -ForegroundColor Yellow
az acr create `
    --resource-group $ResourceGroup `
    --name $AcrName `
    --sku Basic `
    --admin-enabled true `
    --output none

$AcrUsername = az acr credential show --name $AcrName --query username --output tsv
$AcrPassword = az acr credential show --name $AcrName --query "passwords[0].value" --output tsv
Write-Host "✓ Container Registry created" -ForegroundColor Green

# Step 6: Build and Push Docker Image
Write-Host "`nStep 6: Building and pushing Docker image..." -ForegroundColor Yellow
az acr login --name $AcrName

if (Test-Path "Dockerfile") {
    docker build -t "${AcrName}.azurecr.io/raksha-api:latest" .
    docker push "${AcrName}.azurecr.io/raksha-api:latest"
    Write-Host "✓ Docker image pushed" -ForegroundColor Green
} else {
    Write-Host "⚠️  No Dockerfile found. Skipping image build." -ForegroundColor Yellow
}

# Step 7: Create Container Apps Environment
Write-Host "`nStep 7: Creating Container Apps Environment..." -ForegroundColor Yellow
az containerapp env create `
    --resource-group $ResourceGroup `
    --name $ContainerAppsEnv `
    --location $Location `
    --output none
Write-Host "✓ Container Apps Environment created" -ForegroundColor Green

# Step 8: Generate Secrets
Write-Host "`nStep 8: Generating secrets..." -ForegroundColor Yellow
$JwtSecret = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes((New-Guid).ToString() + (New-Guid).ToString()))
$EncryptionKey = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes((New-Guid).ToString() + (New-Guid).ToString()))

# Step 9: Deploy Container App
Write-Host "`nStep 9: Deploying Container App..." -ForegroundColor Yellow
az containerapp create `
    --resource-group $ResourceGroup `
    --name $AppName `
    --environment $ContainerAppsEnv `
    --image "${AcrName}.azurecr.io/raksha-api:latest" `
    --registry-server "${AcrName}.azurecr.io" `
    --registry-username $AcrUsername `
    --registry-password $AcrPassword `
    --target-port 5000 `
    --ingress external `
    --min-replicas 1 `
    --max-replicas 10 `
    --cpu 0.5 `
    --memory 1.0Gi `
    --secrets "database-url=$DatabaseUrl" "redis-url=$RedisUrl" "storage-connection=$StorageConnection" "jwt-secret=$JwtSecret" "encryption-key=$EncryptionKey" `
    --env-vars "FLASK_ENV=production" "DATABASE_URL=secretref:database-url" "REDIS_URL=secretref:redis-url" "AZURE_STORAGE_CONNECTION_STRING=secretref:storage-connection" "JWT_SECRET_KEY=secretref:jwt-secret" "ENCRYPTION_KEY=secretref:encryption-key" `
    --output none

$AppUrl = az containerapp show `
    --resource-group $ResourceGroup `
    --name $AppName `
    --query "properties.configuration.ingress.fqdn" `
    --output tsv
Write-Host "✓ Container App deployed" -ForegroundColor Green

# Summary
Write-Host "`n========================================" -ForegroundColor Green
Write-Host "  Deployment Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "API URL: https://$AppUrl" -ForegroundColor Yellow
Write-Host "Health Check: https://$AppUrl/health" -ForegroundColor Yellow
Write-Host ""
Write-Host "⚠️  IMPORTANT: Save these credentials securely:" -ForegroundColor Red
Write-Host "Database Password: $DbPassword"
Write-Host "ACR Username: $AcrUsername"
Write-Host "ACR Password: $AcrPassword"
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "1. Configure SMS provider (Exotel) environment variables"
Write-Host "2. Update mobile app config with API URL"
Write-Host "3. Set up monitoring alerts"
Write-Host "4. Configure custom domain (optional)"
Write-Host ""
Write-Host "Test the deployment:"
Write-Host "  curl https://$AppUrl/health"

# Save configuration to file
$ConfigFile = "deployment-$Environment.env"
@"
# RAKSHA $Environment Deployment Configuration
# Generated: $(Get-Date)

# API
API_URL=https://$AppUrl

# Database
DATABASE_URL=$DatabaseUrl

# Redis
REDIS_URL=$RedisUrl

# Storage
AZURE_STORAGE_CONNECTION_STRING=$StorageConnection

# Container Registry
ACR_NAME=$AcrName
ACR_USERNAME=$AcrUsername
ACR_PASSWORD=$AcrPassword

# Secrets
JWT_SECRET=$JwtSecret
ENCRYPTION_KEY=$EncryptionKey
"@ | Out-File -FilePath $ConfigFile -Encoding UTF8

Write-Host "`nConfiguration saved to: $ConfigFile" -ForegroundColor Green
Write-Host "⚠️  Keep this file secure and do not commit to git!" -ForegroundColor Red
