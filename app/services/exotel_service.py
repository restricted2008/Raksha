import logging

logger = logging.getLogger(__name__)


def parse_webhook(data: dict) -> dict | None:
    """
    Parse Exotel missed-call webhook payload.

    Exotel sends: CallFrom, Status, CallSid, Direction, CurrentTime, etc.
    Returns: {'phone': str, 'cell_tower_id': str, 'call_sid': str}
    """
    try:
        phone = (
            data.get('CallFrom') or
            data.get('From') or
            data.get('caller_id') or
            ''
        ).strip()

        if not phone:
            logger.warning(f"No phone in Exotel webhook: {data}")
            return None

        # Normalize: remove +91 prefix for consistency
        if phone.startswith('+91'):
            phone = phone[3:]
        elif phone.startswith('91') and len(phone) == 12:
            phone = phone[2:]

        return {
            'phone': phone,
            'cell_tower_id': data.get('CircleName', '') or data.get('cell_tower_id', ''),
            'call_sid': data.get('CallSid', ''),
            'status': data.get('Status', ''),
            'direction': data.get('Direction', ''),
        }
    except Exception as e:
        logger.error(f"Error parsing Exotel webhook: {e}")
        return None
