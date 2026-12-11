# Import pytest for test fixtures.
import pytest

# Import FastAPI and TestCLient to test the registration endpoint.
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Import MagicMock to simulate the database session and user.
from unittest.mock import MagicMock

# Import IntegrityError to simulate database constraint violations.
from sqlalchemy.exc import IntegrityError

# Import the authentication router.
from app.api.auth import router

# Import the database dependency for test overrides.
from app.db.session import get_db

# Import the User ORM model.
from app.models.user import User

from unittest.mock import MagicMock


@pytest.fixture
def mock_db():
    """
    Create a mocked SQLAlchemy database session.

    This prevents registration tests from connecting to POstgreSQL.
    """
    return MagicMock()

@pytest.fixture
def client(mock_db):
    """
    Create a FAstAPI test application with the authentication router.

    Override the database dependency so requests use the mocked session.
    """
    app = FastAPI()

    # Register the authentication routes.
    app.include_router(router)

    # Provide the mocked database session to the registration endpoint.
    def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db

    # Create the HTTP test client.
    with TestClient(app) as test_client:
        yield test_client

    # Remove dependency overrides after the test.
    app.dependency_overrides.clear()

def create_mock_user(user_id: int = 1) -> User:
    """
    Create a mocked User object representing a registered user.
    """
    user = MagicMock(spec=User)

    user.id = user_id
    user.email = "alice@example.com"
    user.full_name = "Alice Smith"
    user.role = "member"
    user.created_at = "2026-12-11T10:00:00"

    return user

def test_register_creates_user_successfully(
        client,
        mock_db,
        monkeypatch,
):
    """
    Verify that valid registration data creates a user successfully.
    """

    # Simulate that the email address is not already registered.
    mock_db.scalar.return_value = None

    # Simulate successful password hashing.
    monkeypatch.setattr(
        "app.api.auth.hash_password",
        lambda password: "hashed-password-value",
    )

    # Simulate database-generated values after insertion.
    def refresh_user(user):
        user.id = 1
        user.role = "member"
        user.created_at = "2026-12-11T10:00:00"

    mock_db.refresh.side_effect = refresh_user

    # Submit valid registration data.
    response = client.post(
        "/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Smith",
            "password": "securepassword123",
        },
    )

    # Verify that registration succeeds.
    assert response.status_code == 201

    response_data = response.json()

    # Verify the public user infornation.
    assert response_data["id"] == 1
    assert response_data["email"] == "alice@example.com"
    assert response_data["full_name"] == "Alice Smith"
    assert response_data["role"] == "member"

    # Verify that password information is not exposed.
    assert "password" not in response_data
    assert "hashed_password" not in response_data

    # Verify that the password hash was stored, not the plaintext password.
    created_user = mock_db.add.call_args.args[0]
    assert created_user.hashed_password == "hashed-password-value"
    assert created_user.hashed_password != "securepassword123"

    # Verify the database operations.
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once_with(created_user)


def test_register_rejects_duplicate_email(client, mock_db):
    """
    Verify that registration rejects an already registered email address.
    """

    # Simulate an existing user with the submitted email address.
    mock_db.scalar.return_value = create_mock_user()

    response = client.post(
        "/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Smith",
            "password": "securepassword123",
        },
    )

    # Verify that the endpoint returns HTTP 409 Conflict.
    assert response.status_code == 409
    assert response.json()["detail"] == "Email address is already registered"

    # Verify that no database insertion was attempted.
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_register_handles_database_integrity_error(
        client,
        mock_db,
        monkeypatch,
):
    """
    Verify that database integrity errors trigger rollback and HTTP 409.
    """

    # Simulate that the initial email lookup finds no existing user.
    mock_db.scalar.return_value = None

    # Simulate successful password hashing.
    monkeypatch.setattr(
        "app.api.auth.hash_password",
        lambda password: "hashed-password-value",
    )

    # Simulate a PostgreSQL unique-constraint violation.
    duplicate_email_error = MagicMock()
    duplicate_email_error.sqlstate = "23505"

    mock_db.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        duplicate_email_error,
    )

    response = client.post(
        "/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Smith",
            "password": "securepassword123",
        },
    )

    # Verify that the endpoint returns HTTP 409 Conflict.
    assert response.status_code == 409
    assert response.json()["detail"] == "Email address is already registered"

    # Verify that the failed transaction was rolled back.
    mock_db.rollback.assert_called_once()

    # Verify that refresh was not attempted after the failed commit.
    mock_db.refresh.assert_not_called()

@pytest.mark.parametrize(
    "registration_data",
    [
        {
            "email": "invalid-email",
            "full_name": "Alice Smith",
            "password": "securepassword123",
        },
        {
            "email": "alice@example.com",
            "full_name": "",
            "password": "securepassword123",
        },
        {
            "email": "alice@example.com",
            "full_name": "Alice Smith",
            "password": "short",
        },
        {
            "email": "alice@example.com",
            "full_name": "Alice Smith",
            "password": "a" * 73,
        },
    ],
)
def test_register_rejects_invalid_input(client, mock_db, registration_data):
    """
    Verify that invalid registration data is rejected with HTTP 422.
    """

    response = client.post(
        "/auth/register",
        json=registration_data,
    )

    assert response.status_code == 422

    # Invalid data must not reach database insertion.
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_register_reraises_unexpected_integrity_error(
    client,
    mock_db,
    monkeypatch,
):
    """
    Verify that unexpected database integrity errors are re-raised.
    """

    mock_db.scalar.return_value = None

    monkeypatch.setattr(
        "app.api.auth.hash_password",
        lambda password: "hashed-password-value",
    )

    unexpected_error = MagicMock()
    unexpected_error.sqlstate = "23503"  # Foreign-key violation.

    mock_db.commit.side_effect = IntegrityError(
        "INSERT",
        {},
        unexpected_error,
    )

    with pytest.raises(IntegrityError):
        client.post(
            "/auth/register",
            json={
                "email": "alice@example.com",
                "full_name": "Alice Smith",
                "password": "securepassword123",
            },
        )

    mock_db.rollback.assert_called_once()
