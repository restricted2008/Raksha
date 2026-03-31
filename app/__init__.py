import logging
import os
from flask import Flask
from .extensions import db, migrate, jwt, limiter, cors, mail, init_redis
from config import config


def create_app(config_name=None):
    """Application factory."""
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config.get(config_name, config['default']))

    # Production-grade logging
    log_format = '%(asctime)s %(levelname)s %(name)s [%(filename)s:%(lineno)d] %(message)s'
    logging.basicConfig(
        level=getattr(logging, app.config.get('LOG_LEVEL', 'INFO')),
        format=log_format,
    )

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)

    # SECURITY: CORS must never default to wildcard in production
    cors_origins = app.config.get('CORS_ORIGINS', [])
    if not cors_origins or cors_origins == ['*'] or '*' in cors_origins:
        if app.config.get('FLASK_ENV') == 'production':
            app.logger.error("CRITICAL: CORS_ORIGINS not properly configured for production")
            cors_origins = []  # Deny all cross-origin requests
        else:
            app.logger.warning("CORS_ORIGINS not configured - using restrictive default for development")
            cors_origins = ['http://localhost:3000', 'http://127.0.0.1:3000']
    cors.init_app(app, resources={r"/api/*": {"origins": cors_origins}})
    mail.init_app(app)
    init_redis(app)

    # Register blueprints
    from .api import register_blueprints
    register_blueprints(app)

    # Error handlers
    register_error_handlers(app)

    # Initialize database tables and blockchain genesis
    with app.app_context():
        # Import all models to ensure they're registered with SQLAlchemy
        from . import models  # noqa: F401
        db.create_all()

        # Initialize blockchain genesis block
        if app.config.get('BLOCKCHAIN_ENABLED', True):
            try:
                from .services.blockchain_service import BlockchainService
                BlockchainService.create_genesis_block()
                app.logger.info("Blockchain genesis block initialized")
            except Exception as e:
                app.logger.warning(f"Blockchain genesis init skipped: {e}")

    app.logger.info(f"RAKSHA app created [{config_name}] | Blockchain: {app.config.get('BLOCKCHAIN_ENABLED', True)}")
    return app


def register_error_handlers(app):
    """Register global error handlers."""

    @app.errorhandler(400)
    def bad_request(e):
        return {'error': 'Bad request', 'message': 'Invalid request'}, 400

    @app.errorhandler(401)
    def unauthorized(e):
        return {'error': 'Unauthorized', 'message': 'Authentication required'}, 401

    @app.errorhandler(403)
    def forbidden(e):
        return {'error': 'Forbidden', 'message': 'Access denied'}, 403

    @app.errorhandler(404)
    def not_found(e):
        return {'error': 'Not found', 'message': 'Resource not found'}, 404

    @app.errorhandler(429)
    def rate_limit_exceeded(e):
        return {'error': 'Rate limit exceeded', 'message': 'Too many requests'}, 429

    @app.errorhandler(500)
    def internal_error(e):
        app.logger.error(f"Internal server error: {e}")
        return {'error': 'Internal server error'}, 500
