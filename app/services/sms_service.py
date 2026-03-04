import logging
import secrets
import time
import requests
from flask import current_app

logger = logging.getLogger(__name__)

# In-memory OTP store (production: use Redis with TTL)
_otp_store: dict[str, dict] = {}
OTP_EXPIRY_SECONDS = 300  # 5 minutes
OTP_MAX_ATTEMPTS = 3


def generate_and_send_otp(phone: str) -> dict:
    """Generate a 6-digit OTP and send it via SMS."""
    otp = ''.join([str(secrets.randbelow(10)) for _ in range(6)])
    _otp_store[phone] = {
        'otp': otp,
        'created_at': time.time(),
        'attempts': 0,
    }
    result = send_sms(phone, f"[RAKSHA] Your OTP is {otp}. Valid for 5 minutes. Do not share.")
    if result['success']:
        return {'success': True, 'message': 'OTP sent'}
    return {'success': False, 'message': 'Failed to send OTP'}


def verify_otp_code(phone: str, otp: str) -> bool:
    """Verify OTP code against stored value with expiry and attempt limits."""
    if not otp or not otp.isdigit() or len(otp) != 6:
        return False

    entry = _otp_store.get(phone)
    if not entry:
        return False

    # Check expiry
    if time.time() - entry['created_at'] > OTP_EXPIRY_SECONDS:
        del _otp_store[phone]
        return False

    # Check max attempts
    entry['attempts'] += 1
    if entry['attempts'] > OTP_MAX_ATTEMPTS:
        del _otp_store[phone]
        return False

    # Constant-time comparison
    import hmac as _hmac
    if _hmac.compare_digest(entry['otp'], otp):
        del _otp_store[phone]  # One-time use
        return True

    return False


def send_sms(phone: str, message: str) -> dict:
    """Send SMS via MSG91 with Textlocal fallback."""
    result = _send_via_msg91(phone, message)
    if not result['success']:
        logger.warning(f"MSG91 failed for {phone[-4:].rjust(len(phone), '*')}, trying Textlocal")
        result = _send_via_textlocal(phone, message)
    return result


def _send_via_msg91(phone: str, message: str) -> dict:
    """Send SMS via MSG91 API."""
    api_key = current_app.config.get('MSG91_API_KEY', '')
    sender_id = current_app.config.get('MSG91_SENDER_ID', 'RAKSHA')

    if not api_key:
        return {'success': False, 'provider': 'msg91', 'error': 'No API key configured'}

    # Normalize phone to 91XXXXXXXXXX
    normalized = phone.lstrip('+').lstrip('0')
    if not normalized.startswith('91'):
        normalized = '91' + normalized.lstrip('91').lstrip('0')

    try:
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
    except requests.RequestException as e:
        logger.error(f"MSG91 request error: {e}")
        return {'success': False, 'provider': 'msg91', 'error': str(e)}


def _send_via_textlocal(phone: str, message: str) -> dict:
    """Send SMS via Textlocal API (fallback)."""
    api_key = current_app.config.get('TEXTLOCAL_API_KEY', '')

    if not api_key:
        return {'success': False, 'provider': 'textlocal', 'error': 'No API key configured'}

    normalized = phone.lstrip('+')
    if not normalized.startswith('91'):
        normalized = '91' + normalized.lstrip('0')

    try:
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
    except requests.RequestException as e:
        logger.error(f"Textlocal request error: {e}")
        return {'success': False, 'provider': 'textlocal', 'error': str(e)}
