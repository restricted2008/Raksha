from app.utils.validators import validate_phone, validate_aadhaar_format, sanitize_input


def test_valid_phones():
    assert validate_phone('9876543210') is True
    assert validate_phone('+919876543210') is True
    assert validate_phone('919876543210') is True
    assert validate_phone('6000000000') is True


def test_invalid_phones():
    assert validate_phone('1234567890') is False
    assert validate_phone('123') is False
    assert validate_phone('') is False
    assert validate_phone('5000000000') is False


def test_valid_aadhaar():
    assert validate_aadhaar_format('123456789012') is True
    assert validate_aadhaar_format('1234 5678 9012') is True


def test_invalid_aadhaar():
    assert validate_aadhaar_format('12345') is False
    assert validate_aadhaar_format('abcdefghijkl') is False


def test_sanitize_input():
    assert sanitize_input('  hello  ') == 'hello'
    # Control character removal
    assert sanitize_input('hello' + chr(0) + 'world') == 'helloworld'
    assert len(sanitize_input('x' * 300)) == 255
