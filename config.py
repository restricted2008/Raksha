import os
from datetime import timedelta


class Config:
    """Base configuration."""
    SECRET_KEY = os.environ.get('SECRET_KEY') or os.urandom(32).hex()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 300,
        'pool_pre_ping': True,
        'pool_size': 10,
        'max_overflow': 20,
    }

    # JWT
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or os.urandom(32).hex()
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(seconds=int(os.environ.get('JWT_ACCESS_TOKEN_EXPIRES', 3600)))

    # Redis
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    # Flask-Limiter expects RATELIMIT_STORAGE_URI; keep URL alias for backward compatibility
    RATELIMIT_STORAGE_URI = os.environ.get(
        'RATELIMIT_STORAGE_URI',
        os.environ.get('RATELIMIT_STORAGE_URL', os.environ.get('REDIS_URL', 'memory://')),
    )
    RATELIMIT_STORAGE_URL = RATELIMIT_STORAGE_URI

    # SMS - MSG91
    MSG91_API_KEY = os.environ.get('MSG91_API_KEY', '')
    MSG91_SENDER_ID = os.environ.get('MSG91_SENDER_ID', 'RAKSHA')

    # SMS - Textlocal (fallback)
    TEXTLOCAL_API_KEY = os.environ.get('TEXTLOCAL_API_KEY', '')

    # Exotel (missed call detection)
    EXOTEL_SID = os.environ.get('EXOTEL_SID', '')
    EXOTEL_TOKEN = os.environ.get('EXOTEL_TOKEN', '')
    EXOTEL_VIRTUAL_NUMBER = os.environ.get('EXOTEL_VIRTUAL_NUMBER', '')

    # Twilio (voice webhook)
    TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', '')
    TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', '')
    TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER', '')

    # KooKoo (fallback IVR)
    KOOKOO_API_KEY = os.environ.get('KOOKOO_API_KEY', '')
    SOS_VOICE_PROVIDER_ORDER = os.environ.get(
        'SOS_VOICE_PROVIDER_ORDER',
        'twilio,kookoo',
    )

    # Azure Blob Storage
    AZURE_STORAGE_CONNECTION_STRING = os.environ.get('AZURE_STORAGE_CONNECTION_STRING', '')
    AZURE_STORAGE_ACCOUNT_NAME = os.environ.get('AZURE_STORAGE_ACCOUNT_NAME', '')
    AZURE_STORAGE_ACCOUNT_KEY = os.environ.get('AZURE_STORAGE_ACCOUNT_KEY', '')
    AZURE_STORAGE_CONTAINER = os.environ.get('AZURE_STORAGE_CONTAINER', 'raksha-evidence')

    # Firebase
    FIREBASE_CREDENTIALS_PATH = os.environ.get('FIREBASE_CREDENTIALS_PATH', '')

    # UIDAI Aadhaar API
    UIDAI_API_URL = os.environ.get('UIDAI_API_URL', 'https://api.uidai.gov.in')

    # Aadhaar Verification - Setu (primary)
    SETU_CLIENT_ID = os.environ.get('SETU_CLIENT_ID', '')
    SETU_CLIENT_SECRET = os.environ.get('SETU_CLIENT_SECRET', '')
    SETU_PRODUCT_INSTANCE_ID = os.environ.get('SETU_PRODUCT_INSTANCE_ID', '')

    # Aadhaar Verification - Signzy (fallback)
    SIGNZY_API_KEY = os.environ.get('SIGNZY_API_KEY', '')
    SIGNZY_USERNAME = os.environ.get('SIGNZY_USERNAME', '')

    # Location Services
    OPENCELLID_API_KEY = os.environ.get('OPENCELLID_API_KEY', '')
    GOOGLE_GEOLOCATION_API_KEY = os.environ.get('GOOGLE_GEOLOCATION_API_KEY', '')
    GOOGLE_PLACES_API_KEY = os.environ.get('GOOGLE_PLACES_API_KEY', '')

    # Mail
    MAIL_SERVER = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('SMTP_PORT', 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('SMTP_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('SMTP_USERNAME', 'raksha@example.com')

    # Encryption
    ENCRYPTION_KEY = os.environ.get('ENCRYPTION_KEY', '')

    # NGO Alerts
    NGO_ALERT_EMAILS = [e.strip() for e in os.environ.get('NGO_ALERT_EMAILS', '').split(',') if e.strip()]

    # Rate limiting
    RATE_LIMIT_PER_MINUTE = int(os.environ.get('RATE_LIMIT_PER_MINUTE', 60))
    RATELIMIT_DEFAULT = f"{os.environ.get('RATE_LIMIT_PER_MINUTE', 60)}/minute"

    # Development QoL
    DEV_FIXED_OTP = os.environ.get('DEV_FIXED_OTP', '')
    ENABLE_DEMO_MODE = os.environ.get('ENABLE_DEMO_MODE', 'false').lower() == 'true'
    ALLOW_LOCAL_STORAGE_FALLBACK = (
        os.environ.get('ALLOW_LOCAL_STORAGE_FALLBACK', 'false').lower() == 'true'
    )

    # Integration reliability
    APP_SOS_IDEMPOTENCY_TTL_SECONDS = int(os.environ.get('APP_SOS_IDEMPOTENCY_TTL_SECONDS', 300))
    WEBHOOK_SOS_IDEMPOTENCY_TTL_SECONDS = int(
        os.environ.get('WEBHOOK_SOS_IDEMPOTENCY_TTL_SECONDS', 86400)
    )

    # Logging
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')

    # CORS - NEVER default to '*' in production
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'https://raksha.app').split(',')

    # Blockchain
    BLOCKCHAIN_ENABLED = os.environ.get('BLOCKCHAIN_ENABLED', 'true').lower() == 'true'
    BLOCKCHAIN_DIFFICULTY = int(os.environ.get('BLOCKCHAIN_DIFFICULTY', 4))
    BLOCKCHAIN_AUTO_ANCHOR = os.environ.get('BLOCKCHAIN_AUTO_ANCHOR', 'false').lower() == 'true'

    # Ethereum (optional anchoring)
    ETHEREUM_RPC_URL = os.environ.get('ETHEREUM_RPC_URL', '')
    ETHEREUM_PRIVATE_KEY = os.environ.get('ETHEREUM_PRIVATE_KEY', '')
    ETHEREUM_CHAIN_ID = int(os.environ.get('ETHEREUM_CHAIN_ID', 11155111))  # Sepolia testnet


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///raksha_dev.db')
    RATELIMIT_STORAGE_URI = os.environ.get('RATELIMIT_STORAGE_URI', 'memory://')
    RATELIMIT_STORAGE_URL = RATELIMIT_STORAGE_URI
    ENABLE_DEMO_MODE = os.environ.get('ENABLE_DEMO_MODE', 'true').lower() == 'true'
    ALLOW_LOCAL_STORAGE_FALLBACK = True
    MAIL_SUPPRESS_SEND = True  # Prevent SMTP errors in dev/demo


class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_ENGINE_OPTIONS = {}  # SQLite does not support pool_size/max_overflow
    RATELIMIT_STORAGE_URI = 'memory://'
    RATELIMIT_STORAGE_URL = RATELIMIT_STORAGE_URI
    RATELIMIT_ENABLED = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
    WTF_CSRF_ENABLED = False
    MAIL_SUPPRESS_SEND = True
    ENABLE_DEMO_MODE = True
    ALLOW_LOCAL_STORAGE_FALLBACK = True


class StagingConfig(Config):
    """Staging configuration."""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', '')


class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', '')
    RATELIMIT_DEFAULT = "30/minute"
    RATELIMIT_STORAGE_URI = os.environ.get(
        'RATELIMIT_STORAGE_URI',
        os.environ.get('RATELIMIT_STORAGE_URL', os.environ.get('REDIS_URL', 'redis://redis:6379/0')),
    )
    RATELIMIT_STORAGE_URL = RATELIMIT_STORAGE_URI
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PREFERRED_URL_SCHEME = 'https'
    ENABLE_DEMO_MODE = os.environ.get('ENABLE_DEMO_MODE', 'false').lower() == 'true'
    ALLOW_LOCAL_STORAGE_FALLBACK = (
        os.environ.get('ALLOW_LOCAL_STORAGE_FALLBACK', 'false').lower() == 'true'
    )


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'staging': StagingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig,
}
