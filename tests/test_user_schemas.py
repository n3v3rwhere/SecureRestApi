import pytest
from pydantic import ValidationError

from app.schemas.user import UserCreate, UserResponse


def test_user_create_with_valid_data():
    """A valid email and password should pass validation."""

    user = UserCreate(
        email="alice@example.com",
        full_name="Alice Smith",
        password="securepassword123",
    )

    assert user.email == "alice@example.com"
    assert user.full_name == "Alice Smith"
    assert user.password == "securepassword123"


def test_user_create_with_invalid_email():
    """An incorrectly formatted email should fail validation."""

    with pytest.raises(ValidationError):
        UserCreate(
            email="invalid-email",
            full_name="Alice Smith",
            password="securepassword123",
        )


def test_user_create_with_short_password():
    """A password shorter than 8 characters should fail validation."""

    with pytest.raises(ValidationError):
        UserCreate(
            email="alice@example.com",
            full_name="Alice Smith",
            password="short",
        )


def test_user_create_with_empty_full_name():
    """
    An empty full name shoulld fail validation.
    """
    with pytest.raises(ValidationError):
        UserCreate(
            email="alice@example.com",
            full_name="",
            password="securepassword123",
        )


def test_user_with_excessive_full_name_length():
    """
    A full name exceeding 150 characters should fail validation.
    """
    with pytest.raises(ValidationError):
        UserCreate(
            email="alice@example.com",
            full_name="A" * 151,
            password="securepassword123",
        )



def test_user_response_excludes_password():
    """The response schema must not expose password information."""

    user = UserResponse(
        id=1,
        email="alice@example.com",
        full_name="Alice Smith",
        role="member",
        created_at="2026-12-03T10:00:00",
    )

    response_data = user.model_dump()

    assert "password" not in response_data
    assert "hashed_password" not in response_data
    assert response_data["email"] == "alice@example.com"
    assert response_data["full_name"] == "Alice Smith"


def test_user_create_with_over_bcrypt_limit():
    """A password exceeding 72 utf-8 bytes should fail validation."""

    with pytest.raises(ValidationError):
        UserCreate(
            email="alice@example.com",
            full_name="Alice Smith",
            password="a" * 73,
        )


def test_user_create_with_unicode_password_over_byte_limit():
    """A Unicode password exceeding 72 UTF-8 bytes should fail."""

    with pytest.raises(ValidationError):
        UserCreate(
            email="alice@example.com",
            full_name="Alice Smith",
            password="é" * 37,
        )
