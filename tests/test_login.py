# Import pytest for test fixtures.
import pytest

# Import FastAPI and TestClient to test the login HTTP endpoint.
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Import MagicMock to simulate the database session and user.
from unittest.mock import MagicMock

# Import the authentication router.
from app.api.auth import router

# Import the database dependency so it can be overridden in tests.
from app.db.session import get_db

# Import the User ORM model for creating a spec-based mock.
from app.models.user import User

# Import the JWT decoder to verify the token returned by login.
from app.core.security import DUMMY_PASSWORD_HASH, decode_access_token


@pytest.fixture
def mock_db():
    """
    Create a mocked SQLAlchemy database session.

    This prevents login tests from connecting to PostgreSQL.
    """
    return MagicMock()


@pytest.fixture
def client(mock_db):
    """
    Create a FastAPI test application with the authentication router.

    Override the database dependency so requests use mocked session.
    """
    app = FastAPI()

    # Register the authentication routes.
    app.include_router(router)

    # Provide the mocked database session to the login endpoint.
    def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db

    # Create the HTTP test client.
    with TestClient(app) as test_client:
        yield test_client

    # Remove dependency overrides after the test.
    app.dependency_overrides.clear()


def create_mock_user(user_id: int = 42) -> User:
    """
    Create a mocked User object for login tests.

    The mock includes the attributes accessed by the login endpoint
    """
    user = MagicMock(spec=User)

    user.id = user_id
    user.email = "test@example.com"
    user.hashed_password = "mocked-password-hash"
    user.role = "member"

    return user


def test_login_returns_access_token_for_valid_credentials(
    client,
    mock_db,
    monkeypatch,
):
    """
    Verify that valid credentials produce a bearer access token.
    """
    # Create a mock user representing an existing database access account.
    user = create_mock_user(42)

    # Configure the database query to return the mock user.
    mock_db.scalar.return_value = user

    # Simulate successful password verification.
    monkeypatch.setattr(
        "app.api.auth.verify_password",
        lambda plain_password, hashed_password: True,
    )

    # Submit login credentials using OAuth2 form fields.
    response = client.post(
        "/auth/login",
        data={
            "username": "test@example.com",
            "password": "correct-password",
        },
    )

    # Verify that login succeeds.
    assert response.status_code == 200

    # Verify the response contains the expected token structure.
    response_data = response.json()
    assert response_data["token_type"] == "bearer"
    assert isinstance(response_data["access_token"], str)
    assert response_data["access_token"]

    # Decode the token and verify the authenticated user's ID.
    payload = decode_access_token(response_data["access_token"])
    assert payload is not None
    assert payload["sub"] == "42"

    # Verify that the database was required once.
    mock_db.scalar.assert_called_once()


def test_login_rejects_unknown_email(
    client,
    mock_db,
    monkeypatch,
):
    """
    Verify that login fails when the email address does not exist.

    Password verification must still run against the dummy hash
    to reduce timing differences between known and unknown accounts.
    """

    # Configure the database query to return no matching user.
    mock_db.scalar.return_value = None

    # Track the password hash used during verification.
    verification_calls = []

    def mock_verify_password(plain_password, hashed_password):
        verification_calls.append((plain_password, hashed_password))
        return False

    # Replace the real password verification function.
    monkeypatch.setattr(
        "app.api.auth.verify_password",
        mock_verify_password,
    )

    # Submit credentials for an unknown email address.
    response = client.post(
        "/auth/login",
        data={
            "username": "unknown@example.com",
            "password": "some-password",
        },
    )

    # Verify that authentication is rejected.
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"

    # Verify that password verification ran exactly once.
    assert len(verification_calls) == 1
    assert verification_calls[0] == (
        "some-password",
        DUMMY_PASSWORD_HASH,
    )


def test_login_rejects_incorrect_password(
    client,
    mock_db,
    monkeypatch,
):
    """
    Verify that login fails when the password is incorrect.
    """

    # Create a mock user representing an existing account.
    user = create_mock_user(42)

    # Configure the database query to return the mock user.
    mock_db.scalar.return_value = user

    # Simulate failed password verification.
    monkeypatch.setattr(
        "app.api.auth.verify_password",
        lambda plain_password, hashed_password: False,
    )

    # Submit an incorrect password.
    response = client.post(
        "/auth/login",
        data={
            "username": "test@example.com",
            "password": "wrong-password",
        },
    )

    # Verify that authentication is rejected.
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_rejects_missing_credentials(client):
    """
    Verify that login rejects requests with missing credentials.

    OAuth2PasswordRequestForm requires both username and password.
    """

    # Submit an empty login form.
    response = client.post(
        "/auth/login",
        data={},
    )

    # Verify that FastAPI returns a validation error.
    assert response.status_code == 422
