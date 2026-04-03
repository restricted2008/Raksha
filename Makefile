# ──────────────────────────────────────────────────────────────────────────
# RAKSHA SOS — Developer Makefile
# ──────────────────────────────────────────────────────────────────────────

DC = docker compose -f docker-compose.dev.yml

.PHONY: dev down restart logs ps build shell test seed simulate status

## Start full stack (Postgres + Redis + Flask/Gunicorn + Celery)
dev:
	$(DC) up --build

## Start in detached (background) mode
up:
	$(DC) up --build -d

## Stop all containers
down:
	$(DC) down

## Stop and remove volumes (fresh start)
clean:
	$(DC) down -v

## Restart web service only
restart:
	$(DC) restart web

## Stream all logs
logs:
	$(DC) logs -f

## Web container logs only
logs-web:
	$(DC) logs -f web

## Celery worker logs only
logs-celery:
	$(DC) logs -f celery

## Show running containers
ps:
	$(DC) ps

## Rebuild images
build:
	$(DC) build --no-cache

## Open bash shell inside web container
shell:
	$(DC) exec web bash

## Run full test suite inside container
test:
	$(DC) exec web python -m pytest tests/ -v --tb=short

## Re-seed the database
seed:
	$(DC) exec web python scripts/seed_db.py

## Check health endpoint
status:
	@curl -s http://localhost:5000/health | python3 -m json.tool

## Simulate a fake missed call (usage: make simulate PHONE=9999999999)
PHONE ?= 9999999999
simulate:
	@echo "Simulating missed call from $(PHONE)..."
	@curl -s "http://localhost:5000/simulate-call?phone=$(PHONE)" | python3 -m json.tool

## Send fake Exotel webhook directly via script
webhook:
	$(DC) exec web python scripts/fake_exotel_webhook.py $(PHONE)

## Verify blockchain integrity
blockchain:
	@curl -s http://localhost:5000/api/blockchain/chain/verify | python3 -m json.tool

## Open psql shell
psql:
	$(DC) exec db psql -U raksha -d raksha_db

## Open redis-cli
redis:
	$(DC) exec redis redis-cli
