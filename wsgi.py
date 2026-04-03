from app import create_app

app = create_app()

# Celery app for async task processing
celery_app = None
try:
    from celery import Celery

    def make_celery(flask_app):
        redis_url = flask_app.config.get('REDIS_URL', 'redis://localhost:6379/0')
        # Redis Cloud (rediss://) requires SSL transport options for Celery
        broker_transport_options = {}
        result_backend_transport_options = {}
        if redis_url.startswith('rediss://'):
            broker_transport_options = {'ssl_cert_reqs': 'none'}
            result_backend_transport_options = {'ssl_cert_reqs': 'none'}

        celery = Celery(
            flask_app.import_name,
            broker=redis_url,
            backend=redis_url,
        )
        celery.conf.update(
            task_serializer='json',
            accept_content=['json'],
            result_serializer='json',
            timezone='UTC',
            enable_utc=True,
            task_track_started=True,
            task_acks_late=True,
            worker_prefetch_multiplier=1,
            result_expires=3600,
            broker_transport_options=broker_transport_options,
            result_backend_transport_options=result_backend_transport_options,
            # Periodic tasks
            beat_schedule={
                'verify-blockchain-every-hour': {
                    'task': 'app.services.celery_tasks.verify_blockchain_integrity',
                    'schedule': 3600.0,
                },
                'cleanup-expired-otps': {
                    'task': 'app.services.celery_tasks.cleanup_expired_otps',
                    'schedule': 600.0,
                },
            },
        )

        class ContextTask(celery.Task):
            def __call__(self, *args, **kwargs):
                with flask_app.app_context():
                    return self.run(*args, **kwargs)

        celery.Task = ContextTask
        return celery

    celery_app = make_celery(app)
except ImportError:
    pass  # Celery not installed - async tasks use threading fallback

if __name__ == '__main__':
    app.run()
