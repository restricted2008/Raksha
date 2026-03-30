"""
Retry + circuit breaker utilities for critical service calls.
Designed for life-critical SOS dispatch where failure = someone doesn't get help.
"""
import time
import logging
import threading
from functools import wraps

logger = logging.getLogger(__name__)


class CircuitBreaker:
    """
    Circuit breaker pattern: prevents hammering a failed service.
    States: CLOSED (normal) -> OPEN (failing) -> HALF_OPEN (testing recovery).
    """
    CLOSED = 'closed'
    OPEN = 'open'
    HALF_OPEN = 'half_open'

    def __init__(self, name: str, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = self.CLOSED
        self.failure_count = 0
        self.last_failure_time = 0
        self._lock = threading.Lock()

    def can_execute(self) -> bool:
        with self._lock:
            if self.state == self.CLOSED:
                return True
            if self.state == self.OPEN:
                if time.time() - self.last_failure_time >= self.recovery_timeout:
                    self.state = self.HALF_OPEN
                    logger.info(f"Circuit breaker [{self.name}] transitioning to HALF_OPEN")
                    return True
                return False
            # HALF_OPEN: allow one test request
            return True

    def record_success(self):
        with self._lock:
            self.failure_count = 0
            if self.state == self.HALF_OPEN:
                self.state = self.CLOSED
                logger.info(f"Circuit breaker [{self.name}] recovered -> CLOSED")

    def record_failure(self):
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.failure_count >= self.failure_threshold:
                self.state = self.OPEN
                logger.warning(
                    f"Circuit breaker [{self.name}] OPEN after {self.failure_count} failures"
                )

    def get_status(self) -> dict:
        return {
            'name': self.name,
            'state': self.state,
            'failure_count': self.failure_count,
            'failure_threshold': self.failure_threshold,
        }


# Global circuit breakers for each external service
_breakers = {}
_breakers_lock = threading.Lock()


def get_breaker(name: str, **kwargs) -> CircuitBreaker:
    """Get or create a named circuit breaker."""
    with _breakers_lock:
        if name not in _breakers:
            _breakers[name] = CircuitBreaker(name, **kwargs)
        return _breakers[name]


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 10.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,),
    circuit_breaker_name: str = None,
):
    """
    Decorator: retry a function with exponential backoff + optional circuit breaker.

    Usage:
        @retry_with_backoff(max_retries=3, circuit_breaker_name='msg91')
        def send_sms_msg91(phone, message):
            ...
    """
    def decorator(fn):
        breaker = get_breaker(circuit_breaker_name) if circuit_breaker_name else None

        @wraps(fn)
        def wrapper(*args, **kwargs):
            if breaker and not breaker.can_execute():
                logger.warning(f"Circuit breaker [{breaker.name}] is OPEN, skipping {fn.__name__}")
                raise CircuitBreakerOpenError(f"Circuit breaker [{breaker.name}] is open")

            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    result = fn(*args, **kwargs)
                    if breaker:
                        breaker.record_success()
                    return result
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(base_delay * (backoff_factor ** attempt), max_delay)
                        logger.warning(
                            f"{fn.__name__} attempt {attempt + 1}/{max_retries + 1} failed: {e}. "
                            f"Retrying in {delay:.1f}s"
                        )
                        time.sleep(delay)
                    else:
                        logger.error(f"{fn.__name__} failed after {max_retries + 1} attempts: {e}")

            if breaker:
                breaker.record_failure()
            raise last_exception
        return wrapper
    return decorator


class CircuitBreakerOpenError(Exception):
    """Raised when a circuit breaker is open and the call is blocked."""
    pass
