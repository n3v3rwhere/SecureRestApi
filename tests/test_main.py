# Import FastAPI's TestClient for testing HTTP endpoints.
from fastapi.testclient import TestClient

# Import the main application instance.
from app.main import app


# Create a test client for the main application.
client = TestClient(app)


def test_health_check_returns_healthy_status():
    """
    Verify that the health endpoint responds successfully.
    """
    # Send a GET request to the health endpoint.
    response = client.get("/health")

    # Verify the HTTP response status.
    assert response.status_code == 200

    # Verify the response body.
    assert response.json() == {"status": "healthy"}


def test_authentication_route_is_registered():
    """
    Verify that the authentication login endpoint is registered.
    """

    # Generate the application's OpenAPI schema.
    schema = app.openapi()

    # Verify that the login endpoint is included.
    assert "/auth/login" in schema["paths"]

    # Verify that the health endpoint is included.
    assert "/health" in schema["paths"]
