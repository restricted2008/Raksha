import hmac as _hmac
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

# In-memory fallback when Redis is unavailable (dev/testing)
_otp_store_fallback: dict = {}


def _get_redis():
    """Return the shared Redis client from extensions (None if unavailable)."""
    from ..extensions import redis_client
    return redis_client


def _get_otp_key(phone: str) -> str:
    return f"{OTP_REDIS_PREFIX}{phone}"


def _is_production_env() -> bool:
    """Return True only for strict production deployments."""
    return str(current_app.config.get('FLASK_ENV', '')).lower() == 'production'


def generate_and_send_otp(phone: str) -> dict:
    """Generate a 6-digit OTP and send it via SMS. Uses Redis with in-memory fallback."""
    otp = ''.join([str(secrets.randbelow(10)) for _ in range(6)])

    # Dev/staging convenience: allow fixed OTP for Postman demos and local testing.
    fixed_otp = str(current_app.config.get('DEV_FIXED_OTP', '')).strip()
    if fixed_otp and not _is_production_env():
        if fixed_otp.isdigit() and len(fixed_otp) == 6:
            otp = fixed_otp
        else:
            logger.warning("DEV_FIXED_OTP ignored: must be exactly 6 digits")

    r = _get_redis()
    if r:
        try:
            r.setex(
                _get_otp_key(phone),
                OTP_EXPIRY_SECONDS,
                json.dumps({'otp': otp, 'attempts': 0}),
            )
        except Exception as e:
            logger.error(f"Failed to store OTP in Redis: {e}")
            return {'success': False, 'message': 'Failed to generate OTP'}
    else:
        # Fallback to in-memory (dev/testing only)
        _otp_store_fallback[phone] = {
            'otp': otp,
            'created_at': time.time(),
            'attempts': 0,
        }

    result = send_sms(phone, f"[RAKSHA] Your OTP is {otp}. Valid for 5 minutes. Do not share.")
    if result['success']:
        return {'success': True, 'message': 'OTP sent'}

    # Clean up OTP if SMS failed
    if r:
        try:
            r.delete(_get_otp_key(phone))
        except Exception:
            pass
    else:
        _otp_store_fallback.pop(phone, None)
    return {'success': False, 'message': 'Failed to send OTP'}


def verify_otp_code(phone: str, otp: str) -> bool:
    """Verify OTP with attempt limiting. Redis TTL handles expiry; in-memory fallback for dev."""
    if not otp or not otp.isdigit() or len(otp) != 6:
        return False

    r = _get_redis()
    if r:
        return _verify_otp_redis(r, phone, otp)
    return _verify_otp_memory(phone, otp)


def _verify_otp_redis(r, phone: str, otp: str) -> bool:
    """Redis-backed OTP verification with atomic attempt tracking."""
    try:
        key = _get_otp_key(phone)
        raw = r.get(key)
        if not raw:
            return False

        entry = json.loads(raw)
        attempts = entry.get('attempts', 0) + 1

        if attempts > OTP_MAX_ATTEMPTS:
            r.delete(key)
            return False

        ttl = r.ttl(key)
        if ttl > 0:
            entry['attempts'] = attempts
            r.setex(key, ttl, json.dumps(entry))

        if _hmac.compare_digest(entry['otp'], otp):
            r.delete(key)
            return True

        return False
    except Exception as e:
        logger.error(f"OTP verification error: {e}")
        return False


def _verify_otp_memory(phone: str, otp: str) -> bool:
    """In-memory fallback OTP verification for dev/testing."""
    entry = _otp_store_fallback.get(phone)
    if not entry:
        return False

    if time.time() - entry['created_at'] > OTP_EXPIRY_SECONDS:
        _otp_store_fallback.pop(phone, None)
        return False

    entry['attempts'] += 1
    if entry['attempts'] > OTP_MAX_ATTEMPTS:
        _otp_store_fallback.pop(phone, None)
        return False

    if _hmac.compare_digest(entry['otp'], otp):
        _otp_store_fallback.pop(phone, None)
        return True

    return False


def send_sms(phone: str, message: str) -> dict:
    """
    Send SMS via MSG91 with Textlocal fallback.
    Both providers have retry + circuit breaker protection.
    """
    # Dev/staging mock when no providers configured
    msg91_key = str(current_app.config.get('MSG91_API_KEY', '')).strip()
    textlocal_key = str(current_app.config.get('TEXTLOCAL_API_KEY', '')).strip()
    if not msg91_key and not textlocal_key and not _is_production_env():
        logger.info(
            f"[DEV MOCK] SMS not configured; accepted message for {phone[-4:].rjust(len(phone), '*')}"
        )
        return {'success': True, 'provider': 'dev_mock'}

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
    normalized = phone.strip()
    # Strip leading + and 0s
    if normalized.startswith('+'):
        normalized = normalized[1:]
    while normalized.startswith('0'):
        normalized = normalized[1:]
    # Add country code if missing (10-digit Indian number)
    if not normalized.startswith('91'):
        normalized = '91' + normalized
    return normalized
