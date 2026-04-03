# RAKSHA Backend - Student Hackathon Setup (Zero Budget)

This guide is for a working prototype with:
- Localhost development + Postman testing
- One-command Azure deployment using only Azure credits
- No paid third-party infra required for demo day

## 1) Localhost Development (Docker)

### Prerequisites
- Docker Desktop
- Git
- Python 3.11+ (only needed if you run tests outside Docker)

### Start the full backend stack
From repo root:

```powershell
docker compose -f docker-compose.dev.yml up --build
```

Services started:
- Flask API: `http://localhost:5000`
- PostgreSQL 15
- Redis 7
- Celery worker

### Reset everything (fresh start)

```powershell
docker compose -f docker-compose.dev.yml down -v
docker compose -f docker-compose.dev.yml up --build
```

### Quick health check

```powershell
Invoke-RestMethod http://localhost:5000/health
```

Expected: `status: ok` or `degraded` with JSON response.

## 2) Postman Setup (Localhost)

Use the files in `docs/`:
- `docs/raksha_postman_collection.json`
- `docs/raksha_local.postman_environment.json`

### Import and run
1. Open Postman.
2. Import both files.
3. Select environment: `RAKSHA Localhost`.
4. Run requests in this order:
   1. `Health Check`
   2. `Send OTP`
   3. `Verify OTP + Issue JWT`
   4. `Add Emergency Contact`
   5. `Trigger App SOS`
   6. `Get Incident Status`
   7. `Compile FIR`
   8. `Verify Blockchain Chain`

Notes:
- In dev, default OTP is fixed to `123456` (`DEV_FIXED_OTP` in `.env.dev`).
- JWT token and `incident_id` are auto-saved by Postman scripts in the collection.

## 3) Local Testing Guide (Backend)

### Run full test suite inside Docker

```powershell
docker compose -f docker-compose.dev.yml exec web python -m pytest tests/ -v --tb=short
```

### Run targeted smoke tests

```powershell
docker compose -f docker-compose.dev.yml exec web python -m pytest tests/test_health.py -v
docker compose -f docker-compose.dev.yml exec web python -m pytest tests/test_idempotency.py -v
docker compose -f docker-compose.dev.yml exec web python -m pytest tests/test_blockchain.py -v
```

### View logs while testing

```powershell
docker compose -f docker-compose.dev.yml logs -f web
docker compose -f docker-compose.dev.yml logs -f celery
```

## 4) Azure Prototype Deployment (Credits Only)

This deploy path is intentionally cheap and fast:
- Azure Container Apps (single web app)
- Azure Container Registry (for image)
- Azure Blob Storage (evidence files)
- SQLite for prototype DB (inside container)
- In-memory rate limit store for prototype

Use for hackathon demo/prototype, not production durability.

### Deploy command (PowerShell)

```powershell
.\azure\deploy_prototype.ps1 `
  -ResourceGroup "raksha-proto-rg" `
  -Location "centralindia" `
  -ContainerAppName "raksha-prototype" `
  -ContainerEnvName "raksha-proto-env"
```

The script will:
1. Create resource group
2. Create/reuse ACR
3. Build and push image in ACR
4. Create/reuse Container Apps environment
5. Create Blob Storage + `raksha-evidence` container
6. Create/update Container App with secure generated secrets
7. Print live URL and health endpoint

### After deployment

```powershell
az containerapp logs show --name raksha-prototype --resource-group raksha-proto-rg --follow
```

Test live endpoint:

```powershell
Invoke-RestMethod https://<your-fqdn>/health
```

## 5) Demo-Day Checklist

Before presenting:
1. `Health Check` passes.
2. Postman auth flow works (`Send OTP` -> `Verify OTP`).
3. `Trigger App SOS` returns `incident_id`.
4. `/simulate-call` works and logs show SOS pipeline.
5. `Compile FIR` returns a package for the created incident.
6. Blockchain verify endpoint returns valid chain JSON.

## 6) Troubleshooting

### Docker build fails
- Restart Docker Desktop.
- Re-run:
  ```powershell
  docker compose -f docker-compose.dev.yml down -v
  docker compose -f docker-compose.dev.yml up --build
  ```

### OTP endpoint fails locally
- Confirm `.env.dev` has:
  - `DEV_FIXED_OTP=123456`
- Restart stack after env change.

### Azure deployment fails on naming
- Storage/ACR names must be globally unique.
- Re-run script with a different `-AcrName` or app name.

### 401 in Postman
- Re-run `Verify OTP + Issue JWT` to refresh token.
- Ensure `Authorization: Bearer {{access_token}}` header is present.
