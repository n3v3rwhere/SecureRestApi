# Import datetime utilities for product creation timestamps.
from datetime import datetime, timezone

# Import Decimal for accurate monetary values.
from decimal import Decimal

# Import SimpleNamespace to create lightweight product objects.
from types import SimpleNamespace

# Import MagicMock to simulate database sessions and users.
from unittest.mock import MagicMock

# Import pytest for fixtures and parameterized tests.
import pytest

# Import the Product ORM model.
from app.models.product import Product

# Import FastAPI and TestClient for endpoint testing.
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Import product router.
from app.api.products import router as products_router

# Import authentication and database dependencies.
from app.api.deps import get_current_user
from app.db.session import get_db

# Import the User ORM model for the authenticated user mock.
from app.models.user import User


# Define a fixed timestamp for predictable test data.
PRODUCT_CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def mock_db():
    """
    Create a mocked SQLAlchemy database session.

    This prevents product endpoint tests from connecting
    to the actual PostgreSQL database.
    """
    return MagicMock()


@pytest.fixture
def mock_user():
    """
    Create a mocked authenticated user.

    Product endpoints are accessible to authenticated users.
    """

    user = MagicMock(spec=User)
    user.id = 42
    user.email = "test@example.com"
    user.role = "member"

    return user


@pytest.fixture
def client(mock_db, mock_user):
    """
    Create a test application with the product router.

    Override database and authentication dependencies
    so tests do not require a real database or JWT.
    """
    app = FastAPI()

    # Register the product routes.
    app.include_router(products_router)

    # Override the database dependency.
    def override_get_db():
        yield mock_db

    # Simulate a successfully authenticated user.
    def override_get_current_user():
        return mock_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    # Create the HTTP test client.
    with TestClient(app) as test_client:
        yield test_client

    # Remove dependency overrides after each test.
    app.dependency_overrides.clear()


@pytest.fixture
def sample_product():
    """
    Create a sample product object with all response fields.

    SimpleNamespace provides attributes that Pydantic
    can read using from_attributes=True.
    """
    return SimpleNamespace(
        id=1,
        name="Wireless Mouse",
        category="Electronics",
        description="A wireless computer mouse",
        price=Decimal("29.99"),
        stock=50,
        created_at=PRODUCT_CREATED_AT,
    )


def test_list_products_returns_products(client, mock_db, sample_product):
    """
    Verify that the product listing endpoint returns products.
    """
    # Configure the database query to return one product.
    mock_db.scalars.return_value.all.return_value = [sample_product]

    # Request the product list.
    response = client.get("/products/")

    # Verify successful response.
    assert response.status_code == 200

    # Verify the returned product data.
    products = response.json()

    assert len(products) == 1
    assert products[0]["id"] == 1
    assert products[0]["name"] == "Wireless Mouse"
    assert products[0]["category"] == "Electronics"
    assert products[0]["description"] == "A wireless computer mouse"
    assert products[0]["price"] == "29.99"
    assert products[0]["stock"] == 50

    # Verify that the database query was executed.
    mock_db.scalars.assert_called_once()


def test_list_products_returns_empty_list(client, mock_db):
    """
    Verify that an empty database result produces an empty list.
    """
    # Configure the database query to return no products.
    mock_db.scalars.return_value.all.return_value = []

    # Request the product list.
    response = client.get("/products/")

    # Verify successful response with an empty list.
    assert response.status_code == 200
    assert response.json() == []


def test_list_products_applies_pagination(client, mock_db):
    """
    Verify that limit and offset are applied to the SQL query.
    """
    # Configure the database query to return no products.
    mock_db.scalars.return_value.all.return_value = []

    # Request products with custom pagination values.
    response = client.get("/products/?limit=10&offset=20")

    # Verify successful response.
    assert response.status_code == 200

    # Inspect the SQLAlchemy statement passed to the database.
    statement = mock_db.scalars.call_args.args[0]
    compiled_statement = str(statement).upper()

    # Verify that pagination clauses are present.
    assert "LIMIT" in compiled_statement
    assert "OFFSET" in compiled_statement

    # Verify the pagination parameter values.
    assert 10 in statement.compile().params.values()
    assert 20 in statement.compile().params.values()


def test_list_products_uses_default_pagination(client, mock_db):
    """Verify that default pagination values are applied."""
    mock_db.scalars.return_value.all.return_value = []

    response = client.get("/products/")

    assert response.status_code == 200

    statement = mock_db.scalars.call_args.args[0]
    parameters = statement.compile().params

    assert 20 in parameters.values()
    assert 0 in parameters.values()


def test_list_products_filters_by_category(client, mock_db):
    """
    Verify that the category query parameter filters products.
    """
    # Configure the database query to return no products.
    mock_db.scalars.return_value.all.return_value = []

    # Request products belonging to a specific category.
    response = client.get("/products/?category=Electronics")

    # Verify successful response.
    assert response.status_code == 200

    # Inspect the SQLAlchemy query.
    statement = mock_db.scalars.call_args.args[0]

    # Verify that the category filter is present.
    assert "category" in str(statement)
    assert "Electronics" in statement.compile().params.values()


@pytest.mark.parametrize(
    "query_string",
    [
        "limit=0",
        "limit=101",
        "offset=-1",
        "category=",
        f"category={'a' * 101}",
    ],
)
def test_list_products_rejects_invalid_query_parameters(
    client,
    query_string,
):
    """
    Verify that invalid pagination and category parameters
    produce HTTP 422 validation errors.
    """
    # Submit a request containing invalid query parameters.
    response = client.get(f"/products/?{query_string}")

    # Verify that FastAPI rejects the request.
    assert response.status_code == 422


def test_get_product_returns_product(client, mock_db, sample_product):
    """
    Verify that an existing product can be retrieved by ID.
    """

    # Configure the database lookup to return the product.
    mock_db.get.return_value = sample_product

    # Request the product by its ID.
    response = client.get("/products/1")

    # Verify successful response.
    assert response.status_code == 200

    # Verify the returned product.
    assert response.json()["id"] == 1
    assert response.json()["name"] == "Wireless Mouse"
    assert response.json()["category"] == "Electronics"

    mock_db.get.assert_called_once_with(Product, 1)


def test_product_returns_404_for_unknown_id(client, mock_db):
    """
    Verify that an unknown product ID returns HTTP 404.
    """
    # Configure the database lookup to return no product.
    mock_db.get.return_value = None

    # Request a nonexistent product.
    response = client.get("/products/999999")

    # Verify the non-found response.
    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"


@pytest.mark.parametrize("product_id", ["0", "-1"])
def test_get_product_rejects_non_positive_id(client, product_id):
    """
    Verify that zero and negative product IDs are rejected.
    """

    # Request a product using an invalid ID.
    response = client.get(f"/products/{product_id}")

    # Verify that FastAPI returns a validation error.
    assert response.status_code == 422


def test_list_products_requires_authentication(mock_db):
    """
    Verify that product listing requires a bearer token.
    """

    # Create an application without overriding authentication.
    app = FastAPI()
    app.include_router(products_router)

    # Override only the database dependency.
    def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        response = test_client.get("/products/")

    # Verify that the request is rejected without credentials.
    assert response.status_code == 401


def test_get_product_requires_authentication(mock_db):
    """
    Verify that retrieving a product requires a bearer token.
    """
    # Create an application without overriding authentication.
    app = FastAPI()
    app.include_router(products_router)

    # Override only the database dependency.
    def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        response = test_client.get("/products/1")

    # Verify that the request is rejected without credentials.
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/products/"),
        ("PUT", "/products/1"),
        ("PATCH", "/products/1"),
        ("DELETE", "/products/1"),
    ],
)
def test_products_api_does_not_expose_write_operations(
    client,
    method,
    path,
):
    """Verify that product creation, updates, and deletion are unavailable."""
    response = client.request(method, path)

    assert response.status_code == 405
