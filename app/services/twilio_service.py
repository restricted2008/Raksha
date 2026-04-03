import logging

logger = logging.getLogger(__name__)


def parse_webhook(data: dict) -> dict | None:
    """
    Parse Twilio voice webhook payload.

    Twilio usually sends: From, CallSid, CallStatus, Direction.
    Returns: {'phone': str, 'cell_tower_id': str, 'call_sid': str, ...}
    """
    try:
        phone = (
            data.get('From')
            or data.get('Caller')
            or data.get('CallFrom')
            or ''
        ).strip()

        if not phone:
            logger.warning(f"No phone in Twilio webhook: {data}")
            return None

        if phone.startswith('+91'):
            phone = phone[3:]
        elif phone.startswith('91') and len(phone) == 12:
            phone = phone[2:]

        return {
            'phone': phone,
            'cell_tower_id': data.get('CallerCellTower', '') or data.get('cell_tower_id', ''),
            'call_sid': data.get('CallSid', ''),
            'status': data.get('CallStatus', ''),
            'direction': data.get('Direction', ''),
        }
    except Exception as e:
        logger.error(f"Error parsing Twilio webhook: {e}")
        return None
