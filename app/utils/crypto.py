import hashlib
import os
import base64
import logging
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

logger = logging.getLogger(__name__)


def hash_aadhaar(aadhaar: str) -> str:
    """
    Compute SHA-256 hash of Aadhaar number.
    NEVER store the plaintext Aadhaar; only the hash.
    """
    cleaned = aadhaar.replace(' ', '').replace('-', '').strip()
    return hashlib.sha256(cleaned.encode('utf-8')).hexdigest()


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hash of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def generate_encryption_key() -> bytes:
    """Generate a random 32-byte AES-256 key."""
    return os.urandom(32)


def encrypt_aes256(plaintext: bytes, key: bytes) -> tuple[bytes, bytes]:
    """
    Encrypt data with AES-256-CBC.
    Returns (ciphertext, iv).
    """
    iv = os.urandom(16)
    # Pad to 16-byte boundary (PKCS7)
    pad_len = 16 - (len(plaintext) % 16)
    padded = plaintext + bytes([pad_len] * pad_len)

    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()
    return ciphertext, iv


def decrypt_aes256(ciphertext: bytes, key: bytes, iv: bytes) -> bytes:
    """Decrypt AES-256-CBC ciphertext."""
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    pad_len = padded[-1]
    return padded[:-pad_len]


def get_encryption_key_from_config(app) -> bytes:
    """Load encryption key from app config (base64-encoded)."""
    key_b64 = app.config.get('ENCRYPTION_KEY', '')
    if key_b64:
        try:
            return base64.b64decode(key_b64)
        except Exception:
            pass
    logger.warning("ENCRYPTION_KEY not set or invalid; generating ephemeral key")
    return generate_encryption_key()
