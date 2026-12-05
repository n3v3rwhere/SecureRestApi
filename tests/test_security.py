# Import pytest to test expected errors and parameterized test cases.
import pytest

# Import the password hashing and verification functions.
from app.core.security import hash_password, verify_password


def test_hash_password_returns_hash():
    """
    Verify that hash_password returns a hash instead of the original password.
    """

    # Define a sample plai-text password.
    password = "SecurePassword123!"

    # Generate a bcrypt hash from the password.
    hashed_password = hash_password(password)

    # Verify that the result is a sttring.
    assert isinstance(hashed_password, str)

    # Verify that the resulting hash is not the original password.
    assert hashed_password != password

    # Verify that the returned value has the expected bcrypt prefix.
    assert hashed_password.startswith("$2")


def test_hash_password_generates_unique_salts():
    """
    Verify that hashing the same password twice produces different hashes.
    Bcrypt generates a random salt for each hashing operation.
    """

    password = "SecurePassword123!"

    first_hash = hash_password(password)
    second_hash = hash_password(password)

    # The hashes should differ because each uses a different salt.
    assert first_hash != second_hash


def test_verify_password_with_correct_password():
    """
    Verify that the correct password matches its stored hash.
    """

    password = "SecurePassword123!"
    hashed_password = hash_password(password)

    # Verification should succeed for the oiginal password.
    assert verify_password(password, hashed_password) is True


def test_verify_password_with_incorrect_password():
    """
    Verify that an incorrect password doesnt match the stored hash.
    """

    hashed_password = hash_password("SecurePassword123!")

    # Verification should fail for a different password.
    assert verify_password("WrongPassword123!", hashed_password) is False


def test_hash_password_rejects_password_over_72_bytes():
    """
    Verify that passwords exceeding bcrypt's 72-byte limit are rejected.
    """

    # This password contains 73 ASCII characters, each occupying one byte.
    password = "a" * 73

    # The hashing function should raise ValueError.
    with pytest.raises(ValueError, match="72 bytes"):
        hash_password(password)


def test_verify_password_rejects_password_over_72_bytes():
    """
    Verify that oversized passwords cannot pass password verification.
    """

    hashed_password = hash_password("SecurePassword123!")

    # Verification should retur False instead of raiseng an exception.
    assert verify_password("a" * 73, hashed_password) is False


def test_hash_password_rejects_unicode_password_over_72_bytes():
    """
    Verify that the ahshing function checks UTF-8 byte length,
    not just the number of characters.
    """

    # Each "é" character occupies two bytes in UTF-8.
    # 37 characters therefore occupy 74 bytes.
    password = "é" * 37

    with pytest.raises(ValueError, match="72 bytes"):
        hash_password(password)
