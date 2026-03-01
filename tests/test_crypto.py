import hashlib
from app.utils.crypto import hash_aadhaar, compute_sha256, encrypt_aes256, decrypt_aes256


def test_hash_aadhaar_consistent():
    """Same Aadhaar always produces same hash."""
    h1 = hash_aadhaar('123456789012')
    h2 = hash_aadhaar('123456789012')
    assert h1 == h2
    assert len(h1) == 64  # SHA-256 hex


def test_hash_aadhaar_different():
    """Different Aadhaar produces different hash."""
    assert hash_aadhaar('123456789012') != hash_aadhaar('123456789013')


def test_compute_sha256():
    expected = hashlib.sha256(b'hello world').hexdigest()
    assert compute_sha256(b'hello world') == expected
    assert len(compute_sha256(b'test')) == 64


def test_encrypt_decrypt():
    key = bytes(range(32))
    plaintext = b'Secret SOS evidence data'
    ciphertext, iv = encrypt_aes256(plaintext, key)
    assert ciphertext != plaintext
    decrypted = decrypt_aes256(ciphertext, key, iv)
    assert decrypted == plaintext
