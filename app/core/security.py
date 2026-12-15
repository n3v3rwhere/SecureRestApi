# Import datetime and timedelta to calculate token expiration times.
from datetime import datetime, timedelta, timezone

# Import jwt from python-jose to encode and decode JSON Web Tokens.
from jose import JWTError, jwt

# Import application settings containing the JWT secret key,
# signing algorythm and access-token expiration configuration.
from app.core.config import settings

# Import CryptContext from Passlib.
# CryptContext provides a unified interface for password hashing
# and verification. It also manages password-hashing algorythms
# and their configuration.
from passlib.context import CryptContext


# Configure the password-hashing context.
# schemes=["bcrypt"] spicifies bcrypt as the hashing algorythm.
# deprecated="auto" allows Passlib to identify outdated hashing
# algorythms if additional schemes are introduced in the future.
# This context is created once and reused by the application.
# It should not be recrreated every time a password is processed.
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


def hash_password(password: str) -> str:
    """
    Hash a plainn-text password using bcrypt.

    Password hashing is one-way operation. The original password
    cannot be recovered from the resulting hash.

    The generated hash includes the salt and algorythm information
    needed for later password verification.

    Args:
        password: The plain-text password supplied by the user.

    Returns:
        str: The bcrypt password hash.

    Note:
        Bcrypt has a maximum input length of 72 bytes.
        The UserCreate schema alredy validates this limit,
        but this function also checks it to proteect ither callers.
    """

    # Convert the password to UTF-8 bytes and check its byte length.
    # A character may occup more than one byte, especially when
    # the password contains non-ASCII Unicode characters.
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes")

    # Generate and return the bcrypt password hash.
    # Passlib automatically generates a random salt.
    # The salt is stored as part of the resulting hash.
    return pwd_context.hash(password)


def verify_password(
        plain_password: str,
        hashed_password: str,
) -> bool:
    """
    Verify a plain-text password against a stored password hash.

    This function doesnt decrypt or recover the oroginal password.
    Instead, Passlib uses the stored hash information to check
    whether the submitted password matches.

    Args:
        plain_password: The password submitted during authentication.
        hashed_password: The password hash retrieved from the database.

    Returns:
        bool: True if the password matches; otherwise, False.

    Security:
        - Rejects passwords exceeding bcrypt's 72-byte limit.
        - Returns False for unrecognized password hash formats.
        - Does not expose internal hashing errors to API clients.
    """

    # Reject passwords exceeding bcrypt's 72-byte input limit.
    # UTF-8 characters can occupy more than one byte.
    if len(plain_password.encode("utf-8")) > 72:
        return False

    try:
        # Compare the submitted password with the stored hash.
        # Passlib handles the salt and bcrypt verification internally.
        return pwd_context.verify(plain_password, hashed_password)

    except ValueError:
        # Reject unknown or malformed password hash formats.
        # These errors indicate that the stored hash cannot be verified.
        return False



def create_access_token(
    data: dict,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Create a signed JWT access token.

    The token contains the provided claims aand an expiiration timestamp.
    Its signed using the application's configured secret key
    and signing algorythm.

    Args:
        data: Dictionary containing the claims to include in the token.
              For authentication, this should include the user's identity.
        expires_delta: Optional custom token lifetime.
                       If omitted, the configured default expiration time is used.

    Returns:
        str:  A signed JWT access token.
    """

    # Create a cope of the input dictionary.
    # This prevents modifications to the caller's oroginal dictionary.
    to_encode = data.copy()

    # Calculate the expiration timestamp.
    # Use the custom expiration duration when provided.
    # Otherwise, use the application's configured default.
    if expires_delta is not None:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    # Add the expiration claim to the token payload.
    # JWT uses the "exp" claim to datetime when a token expires.
    to_encode.update({"exp": expire})

    # Encode and sign the token usiing the configured secret key
    # and signing algorythm.
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    return encoded_jwt


def decode_access_token(token: str) -> dict | None:
    """
    Decode and validate a JWT access token.

    The function verifies:
    1. The token signature.
    2. The configured signing algorithm.
    3. The expiration claim.
    4. The presence of the expiration claim itself.

    Args:
        token: JWT access token supplied by the client.

    Returns:
        dict | None:
            Decoded token payload when validation succeeds.
            None when the token is invalid or expired.

    """

    try:
        # Decode the JWT and validate its signature and expiration.
        # require_exp=True ensures that tokens without an expiration
        # claim are rejected instead of being accepted indefinitely.
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"require_exp": True},
        )

        return payload

    except JWTError:
        # Reject invalid signature, expired tokens, missing expiration
        # claims, malformed tokens, and other JWT validation failures.
        return None
