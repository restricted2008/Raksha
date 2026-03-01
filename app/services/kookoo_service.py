import logging

logger = logging.getLogger(__name__)


def parse_webhook(data: dict) -> dict | None:
    """
    Parse KooKoo IVR webhook payload.

    KooKoo sends: called, caller, sid, etc.
    Returns: {'phone': str, 'cell_tower_id': str}
    """
    try:
        phone = (
            data.get('caller') or
            data.get('called') or
            data.get('Caller') or
            ''
        ).strip()

        if not phone:
            logger.warning(f"No phone in KooKoo webhook: {data}")
            return None

        if phone.startswith('+91'):
            phone = phone[3:]
        elif phone.startswith('91') and len(phone) == 12:
            phone = phone[2:]

        return {
            'phone': phone,
            'cell_tower_id': data.get('cell_tower_id', ''),
            'session_id': data.get('sid', ''),
        }
    except Exception as e:
        logger.error(f"Error parsing KooKoo webhook: {e}")
        return None
