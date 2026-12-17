# Import pytest for test assertion and exception handling.
import pytest

from jose import jwt

from datetime import timedelta, timezone, datetime

# Import FastAPI's HTTPException for checking authentication failures.
from fastapi import HTTPException

# Import MagicMock to simulate database sessions.
from unittest.mock import MagicMock

# Import the authentication dependency and JWT decoder.
from app.api.deps import get_current_user
from app.core.security import create_access_token
from app.core.config import settings

# Import the User ORM model.
from app.models.user import User


def create_mock_user(user_id: int = 42) -> User:
    """
    Create a mock User object for authentication tests.

    This avoids requiring a real PostgreSQL database.
    """

    user = MagicMock(spec=User)
    user.id = user_id
    user.email = "test@example.com"
    user.role = "member"

    return user


def test_get_current_user_returns_user_for_valid_token():
    """
    Verify that a valid token belonging to an existing user
    returns the corresponding database user.
    """

    # Create a JWT containing the user's database ID.
    token = create_access_token({"sub": "42"})

    # Create a mock database session and user.
    mock_db = MagicMock()
    expected_user = create_mock_user(42)

    # Configure the database lookup to return the expected user.
    mock_db.get.return_value = expected_user

    # Execute the authentication dependency.
    result = get_current_user(token=token, db=mock_db)

    # Verify that the authenticated user is returned.
    assert result is expected_user

    # Verify that the database was queried using the User model and ID.
    mock_db.get.assert_called_once_with(User, 42)


def test_get_current_user_rejects_invalid_token():
    """
    Verify that an invalid JWT results in HTTP 401.
    """

    mock_db = MagicMock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(
            token="invalid.jwt.token",
            db=mock_db,
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}

    # No database lookup should occur for an invalid token.
    mock_db.get.assert_not_called()


def test_get_current_user_rejects_missing_subject():
    """
    Verify that a token without a subject claim is rejected.
    """

    token = create_access_token({"role": "member"})
    mock_db = MagicMock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=mock_db)

    assert exc_info.value.status_code == 401
    mock_db.get.assert_not_called()


@pytest.mark.parametrize(
    "subject",
    [
        "",
        "abc",
        "-42",
        "0",
        "42.5",
        "１２３",
    ],
)
def test_get_current_user_rejects_invalid_subject(subject: str):
    """
    Verify that invalid user identifiers in the subject claim are rejected.
    """

    token = create_access_token({"sub": subject})
    mock_db = MagicMock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=mock_db)

    assert exc_info.value.status_code == 401
    mock_db.get.assert_not_called()

def test_get_current_user_rejects_non_string_subject():
    """
    Verify that a numeric subject is rejected.

    The authentication dependency expects the JWT subject to be
    a string containing the user's database ID.
    """

    token = create_access_token({"sub": 42})
    mock_db = MagicMock()

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=mock_db)

    assert exc_info.value.status_code == 401
    mock_db.get.assert_not_called()


def test_get_current_user_rejects_nonexistent_user():
    """
    Verify that a valid token is rejected when is user no longer exists.
    """

    token = create_access_token({"sub": "999"})
    mock_db = MagicMock()

    # Simulate a database lookup that finds matching user.
    mock_db.get.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=mock_db)

    assert exc_info.value.status_code == 401
    mock_db.get.assert_called_once_with(User, 999)


def test_current_user_rejects_expired_token():
    """
    Verify that an expired JWT cannot authenticate a user.
    """

    # Create a JWT that expired one minute ago.
    token = jwt.encode(
        {
            "sub": "42",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    # Create a mock database session.
    mock_db = MagicMock()

    # Verify that the expired token is rejected.
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=mock_db)

    assert exc_info.value.status_code == 401

    # An expired token must be rejected before querying the database.
    mock_db.get.assert_not_called()
