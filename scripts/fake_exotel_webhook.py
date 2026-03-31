#!/usr/bin/env python3
"""
Fake Exotel Webhook Sender — DEMO USE ONLY
==========================================
Sends a realistic Exotel-style missed-call webhook to the Raksha /api/sos
endpoint so you can demo the full SOS flow without a real Exotel account.

Usage:
    python scripts/fake_exotel_webhook.py [phone] [base_url]

Examples:
    python scripts/fake_exotel_webhook.py 9999999999
    python scripts/fake_exotel_webhook.py 9999999999 http://localhost:5000
    python scripts/fake_exotel_webhook.py 9999999999 https://raksha.azurewebsites.net
"""

import sys
import time
import uuid
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

# ── Config ────────────────────────────────────────────────────────────────────
DEFAULT_PHONE    = '9999999999'
DEFAULT_BASE_URL = 'http://localhost:5000'
VIRTUAL_NUMBER   = '08047192589'    # Exotel virtual number assigned to Raksha
TELECOM_DELAY    = 1.5              # seconds — simulates real network propagation
# ──────────────────────────────────────────────────────────────────────────────


def mask(phone: str) -> str:
    return f"{'*' * (len(phone) - 4)}{phone[-4:]}"


def build_payload(phone: str) -> dict:
    """Construct a payload that mirrors a real Exotel missed-call webhook."""
    raw = phone.strip().lstrip('+')
    if raw.startswith('91') and len(raw) == 12:
        raw = raw[2:]
    elif raw.startswith('0') and len(raw) == 11:
        raw = raw[1:]

    call_sid = f"CA{uuid.uuid4().hex[:28].upper()}"

    return {
        'CallSid':        call_sid,
        'CallFrom':       f'+91{raw}',
        'From':           f'+91{raw}',
        'To':             VIRTUAL_NUMBER,
        'Direction':      'inbound',
        'Status':         'no-answer',
        'CallStatus':     'no-answer',
        'CallType':       'incomplete',
        'CircleName':     'MH',
        'CurrentTime':    datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
        'AccountSid':     'raksha_demo_account',
        'ApplicationSid': 'raksha_sos_app',
    }


def send(phone: str, base_url: str) -> None:
    target = f"{base_url.rstrip('/')}/api/sos"

    print()
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("   RAKSHA — Fake Exotel Webhook Sender (DEMO)")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"   Target     : {target}")
    print(f"   Phone      : +91{phone}  (masked: +91{mask(phone)})")
    print(f"   Virtual No : {VIRTUAL_NUMBER}")
    print()

    payload = build_payload(phone)

    print(f"📞  Incoming call from +91{mask(phone)}")
    print(f"    CallSid   : {payload['CallSid']}")
    print(f"    Direction : {payload['Direction']}")
    print(f"    Status    : {payload['Status']}")
    print()
    print(f"⏳  Simulating telecom delay ({TELECOM_DELAY}s) ...")
    time.sleep(TELECOM_DELAY)

    print(f"📵  Call dropped → Status: no-answer")
    print(f"🚨  Triggering SOS webhook → {target}")
    print()

    # ── Send form-encoded POST (exactly what Exotel does) ──
    encoded = urllib.parse.urlencode(payload).encode('utf-8')
    req = urllib.request.Request(
        target,
        data=encoded,
        headers={
            'Content-Type': 'application/x-www-form-urlencoded',
            'User-Agent':   'ExotelWebhook/1.0',
            'X-Exotel-Sim': 'true',
        },
        method='POST',
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode('utf-8')
            status_code = resp.status
            print(f"✅  Webhook delivered — HTTP {status_code}")
            try:
                parsed = json.loads(body)
                print(f"    incident_id : {parsed.get('incident_id', 'N/A')}")
                print(f"    status      : {parsed.get('status', 'N/A')}")
            except json.JSONDecodeError:
                print(f"    Response    : {body[:120]}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode('utf-8')
        print(f"❌  HTTP {exc.code} — {body[:200]}")
    except Exception as exc:
        print(f"❌  Request failed: {exc}")
        print("    Is the server running?")

    print()
    print("📡  Alerts dispatching in background ...")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print()


if __name__ == '__main__':
    phone    = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PHONE
    base_url = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_BASE_URL

    if not phone.isdigit() or len(phone) != 10:
        print(f"Error: phone must be a 10-digit number, got: {phone!r}")
        print(f"Usage: python {sys.argv[0]} 9999999999 [http://localhost:5000]")
        sys.exit(1)

    send(phone, base_url)
