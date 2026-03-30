import logging
import secrets
import time
import json
import requests
from flask import current_app
from ..utils.retry import retry_with_backoff, CircuitBreakerOpenError

logger = logging.getLogger(__name__)

OTP_EXPIRY_SECONDS = 300  # 5 minutes
OTP_MAX_ATTEMPTS = 3
OTP_REDIS_PREFIX = 'raksha:otp:'


def _get_redis_client():
    """Get Redis client for OTP storage. Returns None if unavailable."""
    try:
        import redis
        redis_url = current_app.config.get('REDIS_URL', '')
        if redis_url:
            return redis.from_url(redis_url, decode_responses=True)
    except Exception as e:
        logger.warning(f"Redis unavailable for OTP storage: {e}")
    return None


def _get_otp_key(phone: str) -> str:
    """Generate Redis key for OTP storage."""
    return f"{OTP_REDIS_PREFIX}{phone}"


def generate_and_send_otp(phone: str) -> dict:
    """Generate a 6-digit OTP and send it via SMS. Uses Redis with TTL for storage."""
    otp = ''.join([str(secrets.randbelow(10)) for _ in range(6)])

    otp_data = {
        'otp': otp,
        'created_at': time.time(),
        'attempts': 0,
    }

    redis_client = _get_redis_client()
    if redis_client:
        try:
            key = _get_otp_key(phone)
            redis_client.setex(key, OTP_EXPIRY_SECONDS, json.dumps(otp_data))
        except Exception as e:
            logger.error(f"Failed to store OTP in Redis: {e}")
            return {'success': False, 'message': 'Failed to generate OTP'}
    else:
        logger.error("Redis not available for OTP storage - OTP functionality disabled")
        return {'success': False, 'message': 'OTP service unavailable'}

    result = send_sms(phone, f"[RAKSHA] Your OTP is {otp}. Valid for 5 minutes. Do not share.")
    if result['success']:
        return {'success': True, 'message': 'OTP sent'}

    # Clean up OTP if SMS failed
    if redis_client:
        try:
            redis_client.delete(_get_otp_key(phone))
        except Exception:
            pass
    return {'success': False, 'message': 'Failed to send OTP'}


def verify_otp_code(phone: str, otp: str) -> bool:
    """Verify OTP code against stored value with expiry and attempt limits."""
    if not otp or not otp.isdigit() or len(otp) != 6:
        return False

    redis_client = _get_redis_client()
    if not redis_client:
        logger.error("Redis not available for OTP verification")
        return False

    try:
        key = _get_otp_key(phone)
        data = redis_client.get(key)
        if not data:
            return False

        entry = json.loads(data)

        # Check expiry (Redis TTL handles this, but double-check)
        if time.time() - entry['created_at'] > OTP_EXPIRY_SECONDS:
            redis_client.delete(key)
            return False

        # Check max attempts
        entry['attempts'] += 1
        if entry['attempts'] > OTP_MAX_ATTEMPTS:
            redis_client.delete(key)
            return False

        # Update attempt count
        remaining_ttl = redis_client.ttl(key)
        if remaining_ttl > 0:
            redis_client.setex(key, remaining_ttl, json.dumps(entry))

        # Constant-time comparison
        import hmac as _hmac
        if _hmac.compare_digest(entry['otp'], otp):
            redis_client.delete(key)  # One-time use
            return True

        return False
    except Exception as e:
        logger.error(f"OTP verification error: {e}")
        return False


def send_sms(phone: str, message: str) -> dict:
    """
    Send SMS via MSG91 with Textlocal fallback.
    Both providers have retry + circuit breaker protection.
    """
    # Try MSG91 first
    try:
        result = _send_via_msg91(phone, message)
        if result['success']:
            return result
        logger.warning(f"MSG91 failed for {phone[-4:].rjust(len(phone), '*')}: {result.get('error')}")
    except CircuitBreakerOpenError:
        logger.warning("MSG91 circuit breaker OPEN, skipping to Textlocal")
    except Exception as e:
        logger.warning(f"MSG91 exception for {phone[-4:].rjust(len(phone), '*')}: {e}")

    # Fallback to Textlocal
    try:
        result = _send_via_textlocal(phone, message)
        if result['success']:
            return result
        logger.error(f"Textlocal also failed for {phone[-4:].rjust(len(phone), '*')}: {result.get('error')}")
        return result
    except CircuitBreakerOpenError:
        logger.error("Both SMS providers circuit breakers OPEN")
        return {'success': False, 'provider': 'none', 'error': 'All SMS providers unavailable'}
    except Exception as e:
        logger.error(f"All SMS providers failed: {e}")
        return {'success': False, 'provider': 'none', 'error': str(e)}


@retry_with_backoff(
    max_retries=2,
    base_delay=0.3,
    max_delay=3.0,
    exceptions=(requests.RequestException, requests.Timeout),
    circuit_breaker_name='msg91',
)
def _send_via_msg91(phone: str, message: str) -> dict:
    """Send SMS via MSG91 API with retry + circuit breaker."""
    api_key = current_app.config.get('MSG91_API_KEY', '')
    sender_id = current_app.config.get('MSG91_SENDER_ID', 'RAKSHA')

    if not api_key:
        return {'success': False, 'provider': 'msg91', 'error': 'No API key configured'}

    # Normalize phone to 91XXXXXXXXXX
    normalized = _normalize_phone(phone)

    payload = {
        'sender': sender_id,
        'route': '4',
        'country': '91',
        'sms': [{'message': message, 'to': [normalized]}],
    }
    resp = requests.post(
        'https://api.msg91.com/api/v2/sendsms',
        json=payload,
        headers={'authkey': api_key, 'Content-Type': 'application/json'},
        timeout=5,
    )
    if resp.status_code == 200:
        return {'success': True, 'provider': 'msg91'}
    return {'success': False, 'provider': 'msg91', 'error': resp.text}


@retry_with_backoff(
    max_retries=2,
    base_delay=0.3,
    max_delay=3.0,
    exceptions=(requests.RequestException, requests.Timeout),
    circuit_breaker_name='textlocal',
)
def _send_via_textlocal(phone: str, message: str) -> dict:
    """Send SMS via Textlocal API (fallback) with retry + circuit breaker."""
    api_key = current_app.config.get('TEXTLOCAL_API_KEY', '')

    if not api_key:
        return {'success': False, 'provider': 'textlocal', 'error': 'No API key configured'}

    normalized = _normalize_phone(phone)

    resp = requests.post(
        'https://api.textlocal.in/send/',
        data={
            'apikey': api_key,
            'numbers': normalized,
            'message': message,
            'sender': 'RAKSHA',
        },
        timeout=5,
    )
    data = resp.json()
    if data.get('status') == 'success':
        return {'success': True, 'provider': 'textlocal'}
    return {'success': False, 'provider': 'textlocal', 'error': str(data.get('errors', ''))}


def _normalize_phone(phone: str) -> str:
    """Normalize Indian phone number to 91XXXXXXXXXX format."""
    normalized = phone.lstrip('+').lstrip('0')
    if not normalized.startswith('91'):
        normalized = '91' + normalized.lstrip('91').lstrip('0')
    return normalized
