import re
import uuid


def validate_phone(phone: str) -> bool:
    """
    Validate Indian mobile phone number.
    Accepts: +91XXXXXXXXXX, 91XXXXXXXXXX, or 10-digit starting with 6-9.
    """
    phone = phone.strip()
    # Strip country code
    if phone.startswith('+91'):
        phone = phone[3:]
    elif phone.startswith('91') and len(phone) == 12:
        phone = phone[2:]

    # Must be 10 digits starting with 6, 7, 8, or 9
    return bool(re.match(r'^[6-9]\d{9}$', phone))


def validate_aadhaar_format(aadhaar: str) -> bool:
    """
    Validate Aadhaar format: exactly 12 digits.
    Does NOT validate the actual Aadhaar number (Verhoeff check).
    """
    cleaned = aadhaar.replace(' ', '').replace('-', '').strip()
    return bool(re.match(r'^\d{12}$', cleaned))


def validate_uuid(value: str) -> bool:
    """Validate UUID v4 format."""
    try:
        uuid.UUID(str(value), version=4)
        return True
    except ValueError:
        return False


def sanitize_input(value: str, max_length: int = 255) -> str:
    """
    Sanitize string input: strip whitespace, remove control characters,
    and truncate to max_length.
    """
    if not isinstance(value, str):
        return ''
    # Remove control characters (but keep printable Unicode)
    cleaned = re.sub(r'[\x00-\x1f\x7f]', '', value)
    return cleaned.strip()[:max_length]


def validate_email(email: str) -> bool:
    """Basic email format validation."""
    return bool(re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', email))
