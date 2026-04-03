from flask import current_app


def _get_config(app=None):
    if app is not None:
        return app.config
    return current_app.config


def is_live_mode(app=None) -> bool:
    """Treat any non-debug, non-test environment as live."""
    config = _get_config(app)
    return not bool(config.get('DEBUG')) and not bool(config.get('TESTING'))


def is_demo_mode(app=None) -> bool:
    """Demo mode is allowed explicitly, or implicitly in debug/testing."""
    config = _get_config(app)
    return bool(config.get('ENABLE_DEMO_MODE')) or bool(config.get('DEBUG')) or bool(config.get('TESTING'))


def allow_local_storage_fallback(app=None) -> bool:
    """Local storage fallback is fine for dev/demo, but not for strict live mode."""
    config = _get_config(app)
    if 'ALLOW_LOCAL_STORAGE_FALLBACK' in config:
        return bool(config.get('ALLOW_LOCAL_STORAGE_FALLBACK'))
    return not is_live_mode(app)
