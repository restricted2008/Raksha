import logging
import requests
from flask import current_app

logger = logging.getLogger(__name__)


def initiate_otp(aadhaar_hash: str, phone: str) -> dict:
    """
    Initiate OTP for Aadhaar verification via UIDAI API.
    NEVER sends actual Aadhaar number - uses hash for reference only.
    In production: integrate with UIDAI AUA/KUA API.
    """
    logger.info(f"Aadhaar OTP initiation requested for phone: {phone}")
    # Stub: In production, call UIDAI API with actual (hashed-reference) credentials
    # The real Aadhaar number is NEVER stored or logged
    return {
        'success': True,
        'message': 'OTP sent to registered mobile number',
        'txn_id': 'stub-txn-id',
    }


def verify_otp(aadhaar_hash: str, otp: str, txn_id: str) -> dict:
    """
    Verify OTP with UIDAI API.
    Returns verification result without storing Aadhaar.
    """
    logger.info("Aadhaar OTP verification requested")
    # Stub: In production, call UIDAI eKYC API
    return {
        'success': True,
        'verified': True,
        'message': 'OTP verified successfully',
    }
