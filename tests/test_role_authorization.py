import pytest
from fastapi import HTTPException

from app.api.deps import require_role
from app.models.user import User


@pytest.fixture
def admin_user():
    return User(
        id=1,
        email="admin@example.com",
        full_name="Admin User",
        hashed_password="hashed_password",
        role="admin",
    )


@pytest.fixture
def member_user():
    return User(
        id=2,
        email="member@example.com",
        full_name="Member user",
        hashed_password="hashed_password",
        role="member",
    )


def test_require_role_accepts_allowed_role(admin_user):
    role_checker = require_role("admin")

    result = role_checker(admin_user)

    assert result is admin_user


def test_require_role_rejects_disallowed_role(member_user):
    role_checker = require_role("admin")

    with pytest.raises(HTTPException) as exc_info:
        role_checker(member_user)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == (
        "You do not have permission to perform this action"
    )


def test_requires_role_accepts_multiple_roles(member_user):
    role_checker = require_role("admin", "member")

    result = role_checker(member_user)

    assert result is member_user


def test_require_role_rejects_role_not_in_multiple_allowed_roles(member_user):
    role_checker = require_role("admin", "customer")

    with pytest.raises(HTTPException) as exc_info:
        role_checker(member_user)

    assert exc_info.value.status_code == 403


def test_require_role_rejects_empty_allowed_roles():
    with pytest.raises(
        ValueError,
        match="At least one allowed role must be specified",
    ):
        require_role()


def test_require_role_rejects_invalid_allowed_role():
    with pytest.raises(ValueError):
        require_role("superuser")
