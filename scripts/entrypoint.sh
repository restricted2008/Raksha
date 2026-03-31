#!/bin/bash
set -e

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "   RAKSHA SOS — Full Stack Startup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

export FLASK_APP=wsgi.py

# ── 1. Wait for PostgreSQL ──────────────────────────────────────────────
echo "⏳ Waiting for PostgreSQL..."
until python3 -c "
import psycopg2, os, sys
try:
    psycopg2.connect(os.environ['DATABASE_URL'])
    sys.exit(0)
except Exception:
    sys.exit(1)
" 2>/dev/null; do
    printf "."
    sleep 1
done
echo ""
echo "✅ PostgreSQL is ready"

# ── 2. Wait for Redis ───────────────────────────────────────────────────
echo "⏳ Waiting for Redis..."
until python3 -c "
import redis, os, sys
try:
    r = redis.from_url(os.environ.get('REDIS_URL', 'redis://redis:6379/0'))
    r.ping()
    sys.exit(0)
except Exception:
    sys.exit(1)
" 2>/dev/null; do
    printf "."
    sleep 1
done
echo ""
echo "✅ Redis is ready"

# ── 3. Create DB tables + blockchain genesis ────────────────────────────
echo "🗄️  Initializing database tables..."
python3 -c "
from app import create_app
app = create_app('development')
with app.app_context():
    from app.extensions import db
    db.create_all()
    print('  Tables created / verified')
    from app.services.blockchain_service import BlockchainService
    result = BlockchainService.create_genesis_block()
    if result:
        print('  Blockchain genesis block ready')
"
echo "✅ Database initialized"

# ── 4. Seed sample data ─────────────────────────────────────────────────
echo "🌱 Seeding sample data..."
python3 scripts/seed_db.py
echo "✅ Seed complete"

# ── 5. Start Gunicorn ───────────────────────────────────────────────────
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🚀 Starting Gunicorn on http://0.0.0.0:5000"
echo "   Blockchain : ENABLED (difficulty=2)"
echo "   Redis      : ${REDIS_URL}"
echo "   Database   : PostgreSQL"
echo "   Celery     : separate container"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

exec gunicorn \
    --bind 0.0.0.0:5000 \
    --workers 2 \
    --threads 2 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile - \
    --log-level info \
    wsgi:app
