"""Tests for retry + circuit breaker utility."""
import pytest
from app.utils.retry import (
    CircuitBreaker,
    retry_with_backoff,
    CircuitBreakerOpenError,
    get_breaker,
)


class TestCircuitBreaker:
    """Test circuit breaker state machine."""

    def test_initial_state_closed(self):
        cb = CircuitBreaker('test', failure_threshold=3, recovery_timeout=1)
        assert cb.state == CircuitBreaker.CLOSED
        assert cb.can_execute() is True

    def test_opens_after_threshold(self):
        cb = CircuitBreaker('test', failure_threshold=3, recovery_timeout=60)
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitBreaker.CLOSED
        cb.record_failure()  # 3rd failure
        assert cb.state == CircuitBreaker.OPEN
        assert cb.can_execute() is False

    def test_success_resets_count(self):
        cb = CircuitBreaker('test', failure_threshold=3)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()
        assert cb.failure_count == 0
        assert cb.state == CircuitBreaker.CLOSED

    def test_half_open_after_recovery_timeout(self):
        import time
        cb = CircuitBreaker('test', failure_threshold=1, recovery_timeout=0)
        cb.record_failure()  # Opens immediately
        assert cb.state == CircuitBreaker.OPEN
        # recovery_timeout=0 means immediate recovery
        time.sleep(0.01)
        assert cb.can_execute() is True
        assert cb.state == CircuitBreaker.HALF_OPEN

    def test_half_open_to_closed_on_success(self):
        import time
        cb = CircuitBreaker('test', failure_threshold=1, recovery_timeout=0)
        cb.record_failure()
        time.sleep(0.01)
        cb.can_execute()  # triggers HALF_OPEN
        cb.record_success()
        assert cb.state == CircuitBreaker.CLOSED

    def test_get_status(self):
        cb = CircuitBreaker('sms_provider', failure_threshold=5)
        status = cb.get_status()
        assert status['name'] == 'sms_provider'
        assert status['state'] == 'closed'
        assert status['failure_threshold'] == 5


class TestRetryWithBackoff:
    """Test retry decorator."""

    def test_succeeds_first_try(self):
        call_count = 0

        @retry_with_backoff(max_retries=3, base_delay=0.01)
        def succeed():
            nonlocal call_count
            call_count += 1
            return 'ok'

        result = succeed()
        assert result == 'ok'
        assert call_count == 1

    def test_retries_on_failure(self):
        call_count = 0

        @retry_with_backoff(max_retries=2, base_delay=0.01)
        def fail_twice():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("not yet")
            return 'ok'

        result = fail_twice()
        assert result == 'ok'
        assert call_count == 3

    def test_raises_after_all_retries(self):
        @retry_with_backoff(max_retries=1, base_delay=0.01, exceptions=(ValueError,))
        def always_fail():
            raise ValueError("always fails")

        with pytest.raises(ValueError):
            always_fail()

    def test_circuit_breaker_blocks_call(self):
        # Get a breaker and force it open
        breaker = get_breaker('test_block', failure_threshold=1, recovery_timeout=300)
        breaker.record_failure()  # Opens breaker

        @retry_with_backoff(max_retries=0, circuit_breaker_name='test_block')
        def should_not_run():
            return 'ran'

        with pytest.raises(CircuitBreakerOpenError):
            should_not_run()
