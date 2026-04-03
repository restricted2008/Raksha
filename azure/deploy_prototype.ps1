param(
    [string]$ResourceGroup = "raksha-proto-rg",
    [string]$Location = "centralindia",
    [string]$ContainerAppName = "raksha-prototype",
    [string]$ContainerEnvName = "raksha-proto-env",
    [string]$AcrName = "",
    [string]$ImageTag = "",
    [switch]$SkipImageBuild
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function New-RandomHex {
    param([int]$Bytes = 32)
    $buffer = New-Object byte[] $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($buffer)
    return ($buffer | ForEach-Object { $_.ToString("x2") }) -join ""
}

function New-RandomBase64 {
    param([int]$Bytes = 32)
    $buffer = New-Object byte[] $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($buffer)
    return [Convert]::ToBase64String($buffer)
}

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    throw "Azure CLI not found. Install: https://learn.microsoft.com/cli/azure/install-azure-cli"
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repoRoot

if ([string]::IsNullOrWhiteSpace($ImageTag)) {
    $ImageTag = "prototype-{0}" -f (Get-Date -Format "yyyyMMddHHmm")
}

if ([string]::IsNullOrWhiteSpace($AcrName)) {
    $AcrName = ("rakshaacr{0}" -f (Get-Random -Minimum 100000 -Maximum 999999)).ToLower()
}

# Storage account: lowercase letters + numbers only, max 24 chars
$storageBase = ("rakshaprotostg{0}" -f (Get-Random -Minimum 10000 -Maximum 99999)).ToLower()
$StorageAccountName = if ($storageBase.Length -gt 24) { $storageBase.Substring(0, 24) } else { $storageBase }

Write-Host "RAKSHA Prototype Deployment (Azure Credits Only)" -ForegroundColor Green
Write-Host "Resource Group : $ResourceGroup"
Write-Host "Location       : $Location"
Write-Host "Container App  : $ContainerAppName"
Write-Host "Environment    : $ContainerEnvName"
Write-Host "ACR            : $AcrName"
Write-Host "Image Tag      : $ImageTag"

Write-Step "Checking Azure login"
az account show -o none

Write-Step "Creating resource group (idempotent)"
az group create --name $ResourceGroup --location $Location --tags project=raksha profile=prototype -o none

Write-Step "Creating or reusing Azure Container Registry"
$acrExists = az acr show --name $AcrName --resource-group $ResourceGroup --query name -o tsv 2>$null
if (-not $acrExists) {
    az acr create `
        --name $AcrName `
        --resource-group $ResourceGroup `
        --location $Location `
        --sku Basic `
        --admin-enabled true `
        -o none
}

$acrLoginServer = az acr show --name $AcrName --resource-group $ResourceGroup --query loginServer -o tsv
$acrUsername = az acr credential show --name $AcrName --resource-group $ResourceGroup --query username -o tsv
$acrPassword = az acr credential show --name $AcrName --resource-group $ResourceGroup --query "passwords[0].value" -o tsv

if (-not $SkipImageBuild) {
    Write-Step "Building and pushing image in ACR (cloud build)"
    az acr build `
        --registry $AcrName `
        --image "raksha:$ImageTag" `
        --image "raksha:latest" `
        --file Dockerfile `
        . `
        -o none
}

Write-Step "Creating or reusing Container Apps environment"
$envExists = az containerapp env show --name $ContainerEnvName --resource-group $ResourceGroup --query name -o tsv 2>$null
if (-not $envExists) {
    az containerapp env create `
        --name $ContainerEnvName `
        --resource-group $ResourceGroup `
        --location $Location `
        --logs-destination none `
        -o none
}

Write-Step "Creating storage account + blob container for evidence"
az storage account create `
    --name $StorageAccountName `
    --resource-group $ResourceGroup `
    --location $Location `
    --sku Standard_LRS `
    --kind StorageV2 `
    --allow-blob-public-access false `
    --https-only true `
    --min-tls-version TLS1_2 `
    -o none

az storage container create `
    --name raksha-evidence `
    --account-name $StorageAccountName `
    --auth-mode login `
    -o none

$storageConnectionString = az storage account show-connection-string `
    --name $StorageAccountName `
    --resource-group $ResourceGroup `
    --query connectionString `
    -o tsv

$secretKey = New-RandomHex
$jwtSecretKey = New-RandomHex
$encryptionKey = New-RandomBase64
$databaseUrl = "sqlite:////tmp/raksha_prototype.db"
$imageRef = "$acrLoginServer/raksha:$ImageTag"

$secrets = @(
    "secretkey=$secretKey",
    "jwtkey=$jwtSecretKey",
    "enckey=$encryptionKey",
    "storageconn=$storageConnectionString"
)

$envVars = @(
    "FLASK_ENV=staging",
    "DATABASE_URL=$databaseUrl",
    "SECRET_KEY=secretref:secretkey",
    "JWT_SECRET_KEY=secretref:jwtkey",
    "ENCRYPTION_KEY=secretref:enckey",
    "AZURE_STORAGE_CONNECTION_STRING=secretref:storageconn",
    "AZURE_STORAGE_CONTAINER=raksha-evidence",
    "RATELIMIT_STORAGE_URI=memory://",
    "RATELIMIT_STORAGE_URL=memory://",
    "RATE_LIMIT_PER_MINUTE=120",
    "DEV_FIXED_OTP=123456",
    "BLOCKCHAIN_ENABLED=true",
    "BLOCKCHAIN_DIFFICULTY=2",
    "BLOCKCHAIN_AUTO_ANCHOR=false",
    "LOG_LEVEL=INFO",
    "CORS_ORIGINS=http://localhost:5000"
)

Write-Step "Creating or updating Container App"
$appExists = az containerapp show --name $ContainerAppName --resource-group $ResourceGroup --query name -o tsv 2>$null
if (-not $appExists) {
    az containerapp create `
        --name $ContainerAppName `
        --resource-group $ResourceGroup `
        --environment $ContainerEnvName `
        --image $imageRef `
        --ingress external `
        --target-port 5000 `
        --min-replicas 0 `
        --max-replicas 1 `
        --cpu 0.5 `
        --memory 1.0Gi `
        --registry-server $acrLoginServer `
        --registry-username $acrUsername `
        --registry-password $acrPassword `
        --secrets $secrets `
        --env-vars $envVars `
        -o none
}
else {
    az containerapp registry set `
        --name $ContainerAppName `
        --resource-group $ResourceGroup `
        --server $acrLoginServer `
        --username $acrUsername `
        --password $acrPassword `
        -o none

    az containerapp secret set `
        --name $ContainerAppName `
        --resource-group $ResourceGroup `
        --secrets $secrets `
        -o none

    az containerapp update `
        --name $ContainerAppName `
        --resource-group $ResourceGroup `
        --image $imageRef `
        --set-env-vars $envVars `
        --min-replicas 0 `
        --max-replicas 1 `
        --cpu 0.5 `
        --memory 1.0Gi `
        -o none
}

$fqdn = az containerapp show `
    --name $ContainerAppName `
    --resource-group $ResourceGroup `
    --query "properties.configuration.ingress.fqdn" `
    -o tsv

$url = "https://$fqdn"

Write-Step "Deployment complete"
Write-Host "App URL       : $url"
Write-Host "Health URL    : $url/health"
Write-Host "Simulate SOS  : $url/simulate-call?phone=9876543210"
Write-Host ""
Write-Host "Next command to tail logs:" -ForegroundColor Yellow
Write-Host "az containerapp logs show --name $ContainerAppName --resource-group $ResourceGroup --follow"
