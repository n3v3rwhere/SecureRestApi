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
    whether the sumitted password matches.

    Args:
        plain_password: The password submitted during authentication.
        hashed_password: The password hash retrieved from the database.

    Returns:
        bool: True if the password matches; otherwise, False.
    """

    # Reject passwords exceeding bcrypt's 72-byte input limit.
    # Returning False prevents an oversized login attemt from
    # causing a password verification error.
    if len(plain_password.encode("utf-8")) >72:
        return False

    # Compare the submitted password with the stored hash.
    # Passlib handles the salt and bcrypt verification internally.
    return pwd_context.verify(plain_password, hashed_password)
