"""
Fake Exotel webhook simulator — DEMO USE ONLY.

Exposes GET /simulate-call?phone=9999999999 which internally fires a
realistic Exotel-style POST to /api/sos so judges see the full flow
without a real Exotel account.

Remove or gate behind FLASK_ENV != 'production' before go-live.
"""
import uuid
import time
import logging
import threading
import hmac
import hashlib
from datetime import datetime, timezone
from urllib.parse import urlencode

import requests
from flask import Blueprint, request, jsonify, current_app
from ..utils.runtime import is_demo_mode

logger = logging.getLogger(__name__)

simulate_bp = Blueprint('simulate', __name__)

# Virtual number Exotel would rent to Raksha
_VIRTUAL_NUMBER = '08047192589'


def _exotel_payload(phone: str) -> dict:
    """Build a payload that looks exactly like an Exotel missed-call webhook."""
    # Normalize phone: strip leading 0 / +91 / 91
    raw = phone.strip().lstrip('+')
    if raw.startswith('91') and len(raw) == 12:
        raw = raw[2:]
    elif raw.startswith('0') and len(raw) == 11:
        raw = raw[1:]

    call_sid = f"CA{uuid.uuid4().hex[:28].upper()}"  # Exotel-style SID

    return {
        # ── Core fields Exotel always sends ──
        'CallSid': call_sid,
        'CallFrom': f'+91{raw}',           # E.164 format
        'From': f'+91{raw}',
        'To': _VIRTUAL_NUMBER,
        'Direction': 'inbound',
        'Status': 'no-answer',             # Exotel uses "no-answer" for missed
        'CallStatus': 'no-answer',
        'CallType': 'incomplete',

        # ── Telecom metadata (circle / tower) ──
        'CircleName': 'MH',                # Maharashtra — realistic for demo
        'CurrentTime': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),

        # ── Pricing / account fields (Exotel sends these) ──
        'AccountSid': 'raksha_demo_account',
        'ApplicationSid': 'raksha_sos_app',
    }


def _send_fake_webhook(app, phone: str) -> None:
    """
    Runs in a background thread.
    Mimics the 1–2 s telecom propagation delay, then POSTs to /api/sos.
    """
    masked = f"{'*' * (len(phone) - 4)}{phone[-4:]}"

    with app.app_context():
        base_url = app.config.get('BASE_URL', 'http://localhost:5000')
        target = f"{base_url}/api/sos"
        exotel_token = app.config.get('EXOTEL_TOKEN', '')

    logger.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    logger.info(f"[EXOTEL-SIM] 📞 Incoming call from +91{masked}")
    logger.info(f"[EXOTEL-SIM]    Virtual number : {_VIRTUAL_NUMBER}")
    logger.info("[EXOTEL-SIM]    Call direction : inbound")

    # ── Realistic telecom delay ──
    delay = 1.5
    logger.info(f"[EXOTEL-SIM]    Telecom delay  : {delay}s (simulated)")
    time.sleep(delay)

    logger.info("[EXOTEL-SIM] 📵 Call dropped → Status: no-answer")
    logger.info(f"[EXOTEL-SIM] 🚨 Triggering SOS webhook → {target}")

    payload = _exotel_payload(phone)
    encoded_body = urlencode(payload).encode()
    headers = {
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent': 'ExotelWebhook/1.0',
        'X-Exotel-Sim': 'true',
    }
    if exotel_token:
        headers['X-Exotel-Signature'] = hmac.new(
            exotel_token.encode(), encoded_body, hashlib.sha256
        ).hexdigest()

    try:
        resp = requests.post(
            target,
            data=payload,                      # form-encoded — exactly like Exotel
            headers=headers,
            timeout=10,
        )
        logger.info(f"[EXOTEL-SIM] ✅ Webhook delivered — HTTP {resp.status_code}")
        logger.info(f"[EXOTEL-SIM]    Response       : {resp.text[:120]}")
        logger.info(f"[EXOTEL-SIM] 📡 Dispatching alerts for +91{masked} ...")
        logger.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    except requests.RequestException as exc:
        logger.error(f"[EXOTEL-SIM] ❌ Webhook delivery failed: {exc}")


@simulate_bp.route('/simulate-call', methods=['GET'])
def simulate_call():
    """
    Simulate a missed call from any phone number.

    GET /simulate-call?phone=9999999999

    Fires a fake Exotel webhook in the background and returns immediately
    so the demo UI stays snappy.

    Disabled in production — returns 404.
    """
    if not is_demo_mode():
        return jsonify({'error': 'Not found'}), 404

    phone = request.args.get('phone', '').strip()
    if not phone or not phone.isdigit() or len(phone) != 10:
        return jsonify({
            'error': 'Provide a valid 10-digit Indian mobile number',
            'example': '/simulate-call?phone=9999999999',
        }), 400

    app = current_app._get_current_object()
    thread = threading.Thread(
        target=_send_fake_webhook,
        args=(app, phone),
        daemon=True,
    )
    thread.start()

    logger.info(f"[EXOTEL-SIM] Simulation started for phone +91{phone[-4:].rjust(10, '*')}")

    return jsonify({
        'status': 'simulating',
        'message': f'Fake Exotel missed-call webhook fired for +91{phone}',
        'delay_seconds': 1.5,
        'webhook_target': '/api/sos',
        'note': 'Check server logs for real-time telecom simulation output',
    }), 202
