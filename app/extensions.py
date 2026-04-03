import redis as _redis_lib
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_cors import CORS
from flask_mail import Mail

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
limiter = Limiter(key_func=get_remote_address)
cors = CORS()
mail = Mail()

# Redis client — set by init_redis() inside create_app()
redis_client: '_redis_lib.Redis | None' = None


def init_redis(app):
    """
    Initialize Redis connection from app config.
    Falls back gracefully to None (in-memory OTP store) if Redis is unavailable.
    Accepts 'memory://' as a signal to skip Redis entirely.
    """
    global redis_client
    redis_url = app.config.get('REDIS_URL', 'redis://localhost:6379/0')
    
    # Skip Redis if explicitly configured for in-memory mode
    if not redis_url or redis_url.startswith('memory://') or redis_url == 'memory':
        app.logger.info("Redis disabled — using in-memory fallback")
        redis_client = None
        return
    
    try:
        client = _redis_lib.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=3,
            socket_connect_timeout=3,
            retry_on_timeout=True,
        )
        client.ping()
        redis_client = client
        # Mask password in log output
        safe_url = redis_url.split('@')[-1] if '@' in redis_url else redis_url
        app.logger.info(f"Redis connected: {safe_url}")
    except (_redis_lib.ConnectionError, _redis_lib.TimeoutError, ValueError) as e:
        app.logger.warning(f"Redis unavailable — using in-memory fallback: {e}")
        redis_client = None
