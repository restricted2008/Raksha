// ============================================================================
// RAKSHA SOS — Azure Container Apps Infrastructure (Bicep)
// Deploys: Container App + PostgreSQL + Blob Storage + Key Vault
// Redis: provided externally via Redis Cloud (free tier)
// Usage: az deployment group create -g raksha-rg -f azure/main.bicep --parameters azure/params.json
// ============================================================================

@description('Environment name (dev, staging, prod)')
param environment string = 'prod'

@description('Azure region')
param location string = resourceGroup().location

@description('Container image tag')
param imageTag string = 'latest'

@description('ACR login server')
param acrLoginServer string

@description('ACR admin username')
param acrUsername string = 'rakshaacr'

@description('ACR admin password')
@secure()
param acrPassword string

@description('PostgreSQL admin password')
@secure()
param dbPassword string

@description('Full Redis Cloud URL (rediss://default:<password>@<host>:<port>)')
@secure()
param redisUrl string

@description('Flask SECRET_KEY')
@secure()
param secretKey string

@description('JWT_SECRET_KEY')
@secure()
param jwtSecretKey string

@description('Fernet ENCRYPTION_KEY')
@secure()
param encryptionKey string

@description('Twilio Account SID')
param twilioAccountSid string = ''

@description('Twilio caller number (E.164)')
param twilioPhoneNumber string = ''

@description('Twilio Auth Token')
@secure()
param twilioAuthToken string = ''

@description('Exotel webhook token')
@secure()
param exotelToken string = ''

@description('KooKoo webhook API key')
@secure()
param kookooApiKey string = ''

var prefix = 'raksha-${environment}'
var tags = {
  project: 'raksha'
  environment: environment
}

// ── Log Analytics Workspace ──
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs'
  location: location
  tags: tags
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

// ── Container Apps Environment ──
resource containerEnv 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

// ── Azure Database for PostgreSQL Flexible Server ──
resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2023-12-01-preview' = {
  name: '${prefix}-db'
  location: location
  tags: tags
  sku: {
    name: 'Standard_B1ms'
    tier: 'Burstable'
  }
  properties: {
    version: '15'
    administratorLogin: 'raksha_admin'
    administratorLoginPassword: dbPassword
    storage: {
      storageSizeGB: 32
    }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: {
      mode: 'Disabled'
    }
  }
}

// PostgreSQL database
resource db 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2023-12-01-preview' = {
  parent: postgres
  name: 'raksha_db'
  properties: {
    charset: 'UTF8'
    collation: 'en_US.utf8'
  }
}

// PostgreSQL firewall rule — allow Azure services
resource dbFirewall 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2023-12-01-preview' = {
  parent: postgres
  name: 'AllowAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

// ── Storage Account (Evidence Blob Storage) ──
resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: replace('${prefix}stg', '-', '')
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    encryption: {
      services: {
        blob: { enabled: true }
      }
      keySource: 'Microsoft.Storage'
    }
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource evidenceContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobService
  name: 'raksha-evidence'
  properties: {
    publicAccess: 'None'
  }
}

// ── Key Vault ──
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: '${prefix}-kv'
  location: location
  tags: tags
  properties: {
    sku: { name: 'standard', family: 'A' }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7
  }
}

resource kvSecretKey 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'secret-key'
  properties: { value: secretKey }
}

resource kvJwtKey 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'jwt-secret-key'
  properties: { value: jwtSecretKey }
}

resource kvEncryptionKey 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'encryption-key'
  properties: { value: encryptionKey }
}

resource kvDbPassword 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'db-password'
  properties: { value: dbPassword }
}

// ── Container App: Web (Flask + Gunicorn) ──
resource webApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-web'
  location: location
  tags: tags
  properties: {
    managedEnvironmentId: containerEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 5000
        transport: 'http'
        corsPolicy: {
          allowedOrigins: [ 'https://raksha.app', '*' ]
          allowedMethods: [ 'GET', 'POST', 'PUT', 'DELETE', 'OPTIONS' ]
          allowedHeaders: [ 'Authorization', 'Content-Type' ]
        }
      }
      registries: [
        {
          server: acrLoginServer
          username: acrUsername
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        { name: 'acr-password', value: acrPassword }
        { name: 'db-url', value: 'postgresql://raksha_admin:${dbPassword}@${postgres.properties.fullyQualifiedDomainName}:5432/raksha_db?sslmode=require' }
        { name: 'redis-url', value: redisUrl }
        { name: 'secret-key', value: secretKey }
        { name: 'jwt-secret-key', value: jwtSecretKey }
        { name: 'encryption-key', value: encryptionKey }
        { name: 'storage-conn', value: 'DefaultEndpointsProtocol=https;AccountName=${storage.name};AccountKey=${storage.listKeys().keys[0].value};EndpointSuffix=core.windows.net' }
        { name: 'twilio-auth-token', value: twilioAuthToken }
        { name: 'exotel-token', value: exotelToken }
        { name: 'kookoo-api-key', value: kookooApiKey }
      ]
    }
    template: {
      containers: [
        {
          name: 'raksha-web'
          image: '${acrLoginServer}/raksha:${imageTag}'
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
          env: [
            { name: 'FLASK_ENV', value: 'production' }
            { name: 'DATABASE_URL', secretRef: 'db-url' }
            { name: 'REDIS_URL', secretRef: 'redis-url' }
            { name: 'RATELIMIT_STORAGE_URI', secretRef: 'redis-url' }
            { name: 'SECRET_KEY', secretRef: 'secret-key' }
            { name: 'JWT_SECRET_KEY', secretRef: 'jwt-secret-key' }
            { name: 'ENCRYPTION_KEY', secretRef: 'encryption-key' }
            { name: 'AZURE_STORAGE_CONNECTION_STRING', secretRef: 'storage-conn' }
            { name: 'AZURE_STORAGE_CONTAINER', value: 'raksha-evidence' }
            { name: 'TWILIO_ACCOUNT_SID', value: twilioAccountSid }
            { name: 'TWILIO_PHONE_NUMBER', value: twilioPhoneNumber }
            { name: 'TWILIO_AUTH_TOKEN', secretRef: 'twilio-auth-token' }
            { name: 'EXOTEL_TOKEN', secretRef: 'exotel-token' }
            { name: 'KOOKOO_API_KEY', secretRef: 'kookoo-api-key' }
            { name: 'BLOCKCHAIN_ENABLED', value: 'true' }
            { name: 'BLOCKCHAIN_DIFFICULTY', value: '4' }
            { name: 'CORS_ORIGINS', value: 'https://raksha.app' }
            { name: 'LOG_LEVEL', value: 'INFO' }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/health'
                port: 5000
              }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/health'
                port: 5000
              }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 5
        rules: [
          {
            name: 'http-scaling'
            http: {
              metadata: {
                concurrentRequests: '50'
              }
            }
          }
        ]
      }
    }
  }
  identity: {
    type: 'SystemAssigned'
  }
}

// ── Container App: Celery Worker ──
resource celeryApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-worker'
  location: location
  tags: tags
  properties: {
    managedEnvironmentId: containerEnv.id
    configuration: {
      registries: [
        {
          server: acrLoginServer
          username: acrUsername
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        { name: 'acr-password', value: acrPassword }
        { name: 'db-url', value: 'postgresql://raksha_admin:${dbPassword}@${postgres.properties.fullyQualifiedDomainName}:5432/raksha_db?sslmode=require' }
        { name: 'redis-url', value: redisUrl }
        { name: 'secret-key', value: secretKey }
        { name: 'jwt-secret-key', value: jwtSecretKey }
        { name: 'encryption-key', value: encryptionKey }
        { name: 'storage-conn', value: 'DefaultEndpointsProtocol=https;AccountName=${storage.name};AccountKey=${storage.listKeys().keys[0].value};EndpointSuffix=core.windows.net' }
        { name: 'twilio-auth-token', value: twilioAuthToken }
        { name: 'exotel-token', value: exotelToken }
        { name: 'kookoo-api-key', value: kookooApiKey }
      ]
    }
    template: {
      containers: [
        {
          name: 'raksha-worker'
          image: '${acrLoginServer}/raksha:${imageTag}'
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          command: [
            'celery'
            '-A'
            'wsgi.celery_app'
            'worker'
            '--loglevel=info'
            '--concurrency=2'
          ]
          env: [
            { name: 'FLASK_ENV', value: 'production' }
            { name: 'DATABASE_URL', secretRef: 'db-url' }
            { name: 'REDIS_URL', secretRef: 'redis-url' }
            { name: 'SECRET_KEY', secretRef: 'secret-key' }
            { name: 'JWT_SECRET_KEY', secretRef: 'jwt-secret-key' }
            { name: 'ENCRYPTION_KEY', secretRef: 'encryption-key' }
            { name: 'AZURE_STORAGE_CONNECTION_STRING', secretRef: 'storage-conn' }
            { name: 'TWILIO_ACCOUNT_SID', value: twilioAccountSid }
            { name: 'TWILIO_PHONE_NUMBER', value: twilioPhoneNumber }
            { name: 'TWILIO_AUTH_TOKEN', secretRef: 'twilio-auth-token' }
            { name: 'EXOTEL_TOKEN', secretRef: 'exotel-token' }
            { name: 'KOOKOO_API_KEY', secretRef: 'kookoo-api-key' }
            { name: 'BLOCKCHAIN_ENABLED', value: 'true' }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
    }
  }
  identity: {
    type: 'SystemAssigned'
  }
}

// ── Outputs ──
output webAppUrl string = 'https://${webApp.properties.configuration.ingress.fqdn}'
output webAppName string = webApp.name
output celeryAppName string = celeryApp.name
output postgresHost string = postgres.properties.fullyQualifiedDomainName
output storageAccount string = storage.name
output keyVaultName string = keyVault.name
