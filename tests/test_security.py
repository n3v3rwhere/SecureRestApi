# Import pytest to test expected errors and parameterized test cases.
import pytest

# Import timedelta to create tokens with custom expiration durations.
from datetime import timedelta, datetime, timezone

# Import jwt to generate a token with an invalid signature for testinng.
from jose import jwt

# Import application settings to access the configured JWT secret key
# and signing algorithm.
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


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


def test_create_access_token_returns_string():
    """
    Verify that create_access_token returns a JWT string.
    """

    # Define the token payload.
    # The sub claim identifies the user assosiated with the token.
    token_data = {"sub": "123"}

    # Generate an access token .
    token = create_access_token(token_data)

    # A JWT must be represented as a string.
    assert isinstance(token, str)

    # A signed JWT normally contains three Base64URL-encoded sections
    # separated by two periods: header.payloaad.signature.
    assert len(token.split(".")) == 3


def test_decode_access_token_returns_payload():
    """
    Verify that a valid access token can be decoded successfully.
    """

    token_data = {"sub": "123"}

    # Generate a token containing the user identity.
    token = create_access_token(token_data)

    # Decode and validate the generated token.
    payload = decode_access_token(token)

    # The decoded payload should contain the original subject.
    assert payload is not None
    assert payload["sub"] == "123"

    # The token should also contain an expiration claim.
    assert "exp" in payload


def test_create_access_token_does_not_modify_original_data():
    """
    Verify that token creation does not modify the caller's dictionary.
    """

    token_data = {"sub": "123"}

    # Keep a copy of the oroginal payload for comparison.
    original_data = token_data.copy()

    create_access_token(token_data)

    # The oroginal dictionary should remain unchanged.
    assert token_data == original_data



def test_create_access_token_with_custom_expiration():
    """
    Verify that a custom expiration duration is applied to the token.
    """

    token_data = {"sub": "123"}

    # Create a token with a custom lifetime of 15 minutes.
    token = create_access_token(
        token_data,
        expires_delta=timedelta(minutes=15),
    )

    payload = decode_access_token(token)

    assert payload is not None
    assert "exp" in payload

    # Decode the token directly to inspect its expiraation timestamp.
    decoded = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )

    expiration = datetime.fromtimestamp(
        decoded["exp"],
        tz=timezone.utc,
    )

    remaining_time = expiration - datetime.now(timezone.utc)

    assert timedelta(minutes=14) < remaining_time <= timedelta(minutes=15)


def test_create_access_token_rejects_zero_expiration():
    """
    Verify that a zero-duration token expiration is rejected.
    """

    with pytest.raises(
        ValueError,
        match="Token expiration must be positive",
    ):
        create_access_token(
            {"sub": "123"},
            expires_delta=timedelta(0),
        )


def test_create_access_token_rejects_negative_expiration():
    """
    Verify that a negative token expiration duration is rejected.
    """

    with pytest.raises(
        ValueError,
        match="Token expiration must be positive",
    ):
        create_access_token(
            {"sub": "123"},
            expires_delta=timedelta(minutes=-1),
        )


def test_decode_access_token_rejects_expired_token():
    """
    Verify that an expired token is rejected during decoding.
    """

    # Create a JWT that expired one minute ago.
    # Direct encoding is used because create_access_token
    # correctly rejects negative expiration durations.
    expired_token = jwt.encode(
        {
            "sub": "123",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    # An expired token must not return a valid payload.
    assert decode_access_token(expired_token) is None


def test_decode_access_token_rejects_invalid_signature():
    """
    Verify that a token signed with a different secret key is rejected.
    """

    # Create a token using an incorrect secret key.
    invalid_token = jwt.encode(
        {"sub": "123"},
        "incorrect-secret-key",
        algorithm=settings.ALGORITHM,
    )

    # Decoding should fail because the signature is invalid.
    assert decode_access_token(invalid_token) is None


def test_decode_access_token_rejects_malformed_token():
    """
    Verify that malformed JWT strings are rejected.
    """

    malformed_token = "this-is-not-a-valid-jwt"

    assert decode_access_token(malformed_token) is None


def test_verify_password_rejects_unknown_hash():
    """Return False when the stored hash uses an unknown format."""

    result = verify_password(
        "ValidPassword123!",
        "invalid_hash_format",
    )

    assert result is False


def test_decode_access_token_rejects_token_without_expiration():
    """Reject JWTs that do not contain an expiration claim."""

    # Create a signed JWT without an expiration claim.
    token = jwt.encode(
        {"sub": "1"},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    # A token without exp must not be accepted.
    assert decode_access_token(token) is None
