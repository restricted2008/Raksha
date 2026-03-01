import logging
import requests
from flask import current_app

logger = logging.getLogger(__name__)


def send_sms(phone: str, message: str) -> dict:
    """Send SMS via MSG91 with Textlocal fallback."""
    result = _send_via_msg91(phone, message)
    if not result['success']:
        logger.warning(f"MSG91 failed for {phone}, trying Textlocal")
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
