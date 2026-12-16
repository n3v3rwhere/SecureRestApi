# Import datetime utilities for predictable order timestamps.
from datetime import datetime, timezone

# Import SimpleNamespace for lightweight product objects.
from types import SimpleNamespace

# Import MagicMock for simulating database sessions and users.
from unittest.mock import MagicMock

# Import pytest for fixtures, parameterization, and exception assertions.
import pytest

# Import FastAPI and TestClient for endpoint testing.
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Import the order router.
from app.api.orders import router as orders_router

# Import authentication and database dependencies.
from app.api.deps import get_current_user
from app.db.session import get_db

# Import the User ORM model.
from app.models.user import User

# Import SQLAlchemy exceptions and the PostgreSQL SQL compilation dialect.
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.dialects import postgresql


# Define a fixed timestamp for predictable test data.
ORDER_CREATED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def assert_uses_for_update(statement):
    """
    Verify that a SQLAlchemy SELECT statement requests
    a PostgreSQL row-level lock.
    """
    compiled_statement = statement.compile(
        dialect=postgresql.dialect()
    )

    assert "FOR UPDATE" in str(compiled_statement).upper()


@pytest.fixture
def mock_db():
    """
    Create a mocked SQLAlchemy database session.

    This prevents order endpoint tests from connecting
    to the actual PostgreSQL database.
    """
    return MagicMock()


@pytest.fixture
def mock_user():
    """
    Create a mocked authenticated user.
    """
    user = MagicMock(spec=User)
    user.id = 42
    user.email = "test@example.com"
    user.role = "member"

    return user


@pytest.fixture
def sample_product():
    """
    Create a sample product for order creation tests.

    The stock value allows order tests to verify
    inventory availability and stock updates.
    """
    return SimpleNamespace(
        id=7,
        name="Wireless Mouse",
        stock=10,
    )


@pytest.fixture
def sample_orders():
    """
    Create sample order objects for order listing tests.
    """
    return [
        SimpleNamespace(
            id=101,
            user_id=42,
            product_id=7,
            quantity=2,
            status="pending",
            created_at=ORDER_CREATED_AT,
        ),
        SimpleNamespace(
            id=102,
            user_id=99,
            product_id=8,
            quantity=1,
            status="paid",
            created_at=ORDER_CREATED_AT,
        ),
    ]


@pytest.fixture
def sample_order():
    """
    Create a sample order for update endpoint tests.
    """
    return SimpleNamespace(
        id=101,
        user_id=42,
        product_id=7,
        quantity=2,
        status="pending",
        created_at=ORDER_CREATED_AT,
    )


@pytest.fixture
def client(mock_db, mock_user):
    """
    Create a test application with overridden dependencies.

    The database and authentication dependencies are mocked
    so tests do not require PostgreSQL or JWT authentication.
    """
    app = FastAPI()

    # Register the order router.
    app.include_router(orders_router)

    # Override the database session dependency.
    def override_get_db():
        yield mock_db

    # Simulate an authenticated user.
    def override_get_current_user():
        return mock_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    # Create the HTTP test client.
    with TestClient(app) as test_client:
        yield test_client

    # Remove dependency overrides after each test.
    app.dependency_overrides.clear()


def test_create_order_returns_created_order(
        client,
        mock_db,
        mock_user,
        sample_product,
):
    """
    Verify that an authenticated user can create an order.
    """
    # Configure the database lookup to return an existing product.
    mock_db.scalar.return_value = sample_product

    # Simulate database-generated values after insertion.
    def set_database_generated_values(order):
        order.id = 101
        order.status = "pending"
        order.created_at = ORDER_CREATED_AT

    mock_db.refresh.side_effect = set_database_generated_values

    # Submit an order creation request.
    response = client.post(
        "/orders/",
        json={
            "product_id": 7,
            "quantity": 2,
        },
    )

    # Verify that the endpoint returns HTTP 201.
    assert response.status_code == 201

    # Verify the response data.
    order_data = response.json()

    assert order_data["id"] == 101
    assert order_data["user_id"] == mock_user.id
    assert order_data["product_id"] == 7
    assert order_data["quantity"] == 2
    assert order_data["status"] == "pending"

    # Verify the creation timestamp.
    assert(
        datetime.fromisoformat(
            order_data["created_at"].replace("Z", "+00:00")
        )
        == ORDER_CREATED_AT
    )

    # Verify that the product was retrieved using the row-locking query.
    mock_db.scalar.assert_called_once()

    # Verify that product retrieval requests a PostgreSQL row-level lock.
    product_statement = mock_db.scalar.call_args.args[0]
    assert_uses_for_update(product_statement)

    # Verify that the product stock was reduced by the ordered quantity.
    assert sample_product.stock == 8

    # Verify that the order was added and committed.
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()


def test_create_order_uses_authenticated_user_id(
        client,
        mock_db,
        mock_user,
        sample_product,
):
    """
    Verify that the order owner comes from the authenticated user.
    """
    mock_db.scalar.return_value = sample_product

    # Configure database-generated response values.
    def set_database_generated_values(order):
        order.id = 102
        order.status = "pending"
        order.created_at = ORDER_CREATED_AT

    mock_db.refresh.side_effect = set_database_generated_values

    response = client.post(
        "/orders/",
        json={
            "product_id": 7,
            "quantity": 1,
        },
    )

    assert response.status_code == 201

    # Inspect the ORM object passed to the database session.
    created_order = mock_db.add.call_args.args[0]

    assert created_order.user_id == mock_user.id
    assert created_order.product_id == 7
    assert created_order.quantity == 1
    assert sample_product.stock == 9


def test_create_order_returns_404_for_unknown_product(
        client,
        mock_db,
):
    """
    Verify that an order cannot reference a nonexistent product.
    """
    # Configure the database lookup to return no product.
    mock_db.scalar.return_value = None

    response = client.post(
        "/orders/",
        json={
            "product_id": 9999,
            "quantity": 1,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"

    # Verify that no order was created or committed.
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "extra_field",
    [
        {"user_id": 999},
        {"status": "paid"},
    ],
)
def test_create_order_rejects_server_controlled_fields(
    client,
    mock_db,
    extra_field,
):
    """
    Verify that clients cannot submit server-controlled fields.
    """
    request_data = {
        "product_id": 7,
        "quantity": 1,
        **extra_field,
    }

    response = client.post(
        "/orders/",
        json=request_data,
    )

    assert response.status_code == 422

    # Verify that validation prevented database operations.
    mock_db.scalar.assert_not_called()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_create_order_rolls_back_after_commit_failure(
        client,
        mock_db,
        sample_product,
):
    """
    Verify that a failed database commit triggers rollback.
    """
    mock_db.scalar.return_value = sample_product

    # Simulate values generated by the database during refresh.
    def set_database_generated_values(order):
        order.id = 101
        order.status = "pending"
        order.created_at = ORDER_CREATED_AT

    mock_db.refresh.side_effect = set_database_generated_values

    # Simulate a database commit failure.
    mock_db.commit.side_effect = SQLAlchemyError("Database failure")

    # Database failures should return a generic HTTP 500 response.
    response = client.post(
        "/orders/",
        json={
            "product_id": 7,
            "quantity": 1,
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to create order"

    # Verify that the transaction was rolled back.
    mock_db.flush.assert_called_once()
    mock_db.refresh.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.rollback.assert_called_once()


def test_create_order_requires_authentication():
    """
    Verify that unauthenticated requests are rejected.
    """
    app = FastAPI()
    app.include_router(orders_router)

    # No authentication dependency override is configured.
    with TestClient(app) as unauthenticated_client:
        response = unauthenticated_client.post(
            "/orders/",
            json={
                "product_id": 7,
                "quantity": 1,
            },
        )

    assert response.status_code == 401


def test_list_orders_returns_orders_for_member(
        client,
        mock_db,
        mock_user,
        sample_orders,
):
    """
    Verify that members can retrieve their own orders.
    """
    mock_user.role = "member"
    mock_db.scalars.return_value.all.return_value = [
        sample_orders[0]
    ]

    response = client.get("/orders/")

    assert response.status_code == 200

    orders = response.json()

    assert len(orders) == 1
    assert orders[0]["user_id"] == mock_user.id

    # Verify that the database query restricts results by user ID.
    statement = mock_db.scalars.call_args.args[0]
    compiled = statement.compile()

    assert "orders.user_id" in str(compiled)
    assert mock_user.id in compiled.params.values()


def test_list_orders_returns_orders_for_customer(
        client,
        mock_db,
        mock_user,
        sample_orders,
):
    """
    Verify that customers can retrieve their own orders.
    """
    mock_user.role = "customer"
    mock_db.scalars.return_value.all.return_value = [
        sample_orders[0]
    ]

    response = client.get("/orders/")

    assert response.status_code == 200

    orders = response.json()

    assert len(orders) == 1
    assert orders[0]["user_id"] == mock_user.id

    # Verify that the database query restricts results by user ID.
    statement = mock_db.scalars.call_args.args[0]
    compiled = statement.compile()

    assert "orders.user_id" in str(compiled)
    assert mock_user.id in compiled.params.values()


def test_list_orders_returns_all_for_admin(
        client,
        mock_db,
        mock_user,
        sample_orders,
):
    """
    Verify that administrators can retrieve orders from all users.
    """
    mock_user.role = "admin"
    mock_db.scalars.return_value.all.return_value = sample_orders

    response = client.get("/orders/")

    assert response.status_code == 200
    orders = response.json()

    assert len(orders) == 2
    assert orders[0]["user_id"] == 42
    assert orders[1]["user_id"] == 99

    # Verify that the database query has no user-specific restriction.
    statement = mock_db.scalars.call_args.args[0]

    compiled_statement = statement.compile()
    sql = str(compiled_statement).upper()

    # Verify that administrators do not have a user-specific filter.
    assert "WHERE" not in sql


def test_list_orders_applies_pagination(
        client,
        mock_db,
        mock_user,
):
    """
    Verify that pagination parameters are applied to the query.
    """
    mock_db.scalars.return_value.all.return_value = []

    response = client.get("/orders/?limit=10&offset=20")

    assert response.status_code == 200
    assert response.json() == []

    statement = mock_db.scalars.call_args.args[0]

    assert statement._limit_clause.value == 10
    assert statement._offset_clause.value == 20


@pytest.mark.parametrize(
    "query_string",
    [
        "limit=0",
        "limit=101",
        "offset=-1",
    ],
)
def test_list_orders_rejects_invalid_pagination(
    client,
    mock_db,
    query_string,
):
    """
    Verify that invalid pagination parameters return HTTP 422.
    """
    response = client.get(f"/orders/?{query_string}")

    assert response.status_code == 422

    # Validation should prevent database queries.
    mock_db.scalars.assert_not_called()


def test_list_orders_requires_authentication():
    """
    Verify that unauthenticated users cannot retrieve orders.
    """
    app = FastAPI()
    app.include_router(orders_router)

    with TestClient(app) as unauthenticated_client:
        response = unauthenticated_client.get("/orders/")

    assert response.status_code == 401


def test_update_order_quantity(
        client,
        mock_db,
        sample_order,
        sample_product,
):
    """
    Verify that a user can update their order quantity.
    """
    # Return the order first, then the product for the inventory lookup.
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 200

    order_data = response.json()

    assert order_data["id"] == 101
    assert order_data["quantity"] == 5
    assert order_data["status"] == "pending"

    # Verify that the order lookup requests a row-level lock.
    order_statement = mock_db.scalar.call_args_list[0].args[0]
    assert_uses_for_update(order_statement)

    # Verify that the product lookup also requests a row-level lock.
    product_statement = mock_db.scalar.call_args_list[1].args[0]
    assert_uses_for_update(product_statement)

    assert mock_db.scalar.call_count == 2
    assert sample_product.stock == 7
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()



def test_update_order_quantity_decrease_restores_stock(
    client,
    mock_db,
    sample_order,
    sample_product,
):
    """
    Verify that decreasing an order quantity restores
    the difference to product inventory.
    """
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"quantity": 1},
    )

    assert response.status_code == 200

    order_data = response.json()

    assert order_data["id"] == 101
    assert order_data["quantity"] == 1
    assert sample_product.stock == 11

    mock_db.scalar.assert_called()
    assert mock_db.scalar.call_count == 2
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()



def test_customer_cannot_mark_order_as_shipped(
        client,
        mock_db,
        mock_user,
        sample_order,
):
    """
    Verify that customers cannot mark their orders as shipped.
    """
    mock_user.id = 42
    mock_user.role = "customer"
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"status": "shipped"},
    )

    assert response.status_code == 403
    mock_db.commit.assert_not_called()


def test_customer_can_cancel_own_pending_order(
        client,
        mock_db,
        mock_user,
        sample_order,
        sample_product,
):
    """
    Verify that customers can cancel their own pending orders
    and that the product inventory is restored.
    """
    mock_user.id = 42
    mock_user.role = "customer"
    sample_order.status = "pending"
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"status": "cancelled"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    # Restore the two units reserved by the order.
    assert sample_product.stock == 12

    assert mock_db.scalar.call_count == 2
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()


def test_member_can_update_quantity_of_own_pending_order(
        client,
        mock_db,
        mock_user,
        sample_order,
        sample_product,
):
    """
    Verify that members can update quantity of their own pending orders.
    """
    mock_user.id = 42
    mock_user.role = "member"
    sample_order.status = "pending"
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 200
    assert response.json()["quantity"] == 5
    mock_db.commit.assert_called_once()


def test_customer_cannot_update_quantity_of_cancelled_order(
        client,
        mock_db,
        mock_user,
        sample_order,
):
    """
    Verify that customers cannot modify cancelled orders.
    """
    mock_user.id = 42
    mock_user.role = "customer"
    sample_order.status = "cancelled"
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 403
    mock_db.commit.assert_not_called()


def test_admin_can_mark_order_as_shipped(
        client,
        mock_db,
        mock_user,
        sample_order,
):
    """
    Verify that admins can change an order status.
    """
    mock_user.id = 42
    mock_user.role = "admin"

    # Start from paid so the transition to shipped is valid.
    sample_order.status = "paid"

    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"status": "shipped"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "shipped"
    mock_db.commit.assert_called_once()


def test_update_order_returns_404_for_unknown_order(
    client,
    mock_db,
):
    """
    Verify that updating a nonexistent order returns HTTP 404.
    """
    mock_db.scalar.return_value = None

    response = client.patch(
        "/orders/999",
        json={"quantity": 3},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"

    mock_db.scalar.assert_called_once()
    mock_db.commit.assert_not_called()


def test_update_order_returns_404_for_another_users_order(
        client,
        mock_db,
        sample_order,
):
    """
    Verify that users cannot update orders belonging to others.
    """
    sample_order.user_id = 99
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 404

    mock_db.commit.assert_not_called()


def test_admin_can_update_another_users_order(
        client,
        mock_db,
        mock_user,
        sample_order,
        sample_product,
):
    """
    Verify that administrators can update any order.
    """
    mock_user.role = "admin"
    sample_order.user_id = 99
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 200
    assert response.json()["quantity"] == 5

    mock_db.commit.assert_called_once()


def test_update_order_rejects_empty_payload(
        client,
        mock_db,
        sample_order,
):
    """
    Verify that an empty PATCH request is rejected.
    """
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={},
    )

    assert response.status_code == 422

    mock_db.commit.assert_not_called()


def test_update_rolls_back_after_commit_failure(
        client,
        mock_db,
        sample_order,
        sample_product,
):
    """
    Verify that failed updates trigger transaction rollback.
    """
    mock_db.scalar.side_effect = [sample_order, sample_product]
    mock_db.commit.side_effect = SQLAlchemyError("Database failure")

    # Database failures should return a generic HTTP 500 response.
    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to update order"

    # Verify that the transaction reached the commit operation.
    mock_db.flush.assert_called_once()
    mock_db.refresh.assert_called_once()
    mock_db.commit.assert_called_once()

    # Verify that the failed commit triggered a rollback.
    mock_db.rollback.assert_called_once()


def test_delete_order_returns_no_content_for_owner(
    client,
    mock_db,
    mock_user,
    sample_order,
    sample_product,
):
    mock_user.role = "customer"
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.delete(
        f"/orders/{sample_order.id}",
        headers={"Authorization": "Bearer test-token"},
    )

    assert response.status_code == 204

    # Verify that the order lookup requests a row-level lock.
    order_statement = mock_db.scalar.call_args_list[0].args[0]
    assert_uses_for_update(order_statement)

    # Verify that the product lookup requests a row-level lock.
    product_statement = mock_db.scalar.call_args_list[1].args[0]
    assert_uses_for_update(product_statement)

    assert sample_product.stock == 12
    mock_db.delete.assert_called_once_with(sample_order)
    mock_db.commit.assert_called_once()


def test_delete_order_returns_not_found_for_another_users_order(
        client,
        mock_db,
        mock_user,
        sample_order,
):
    """
    Verify that a customer cannot delete another user's order.
    """

    mock_user.id = 42
    mock_user.role = "customer"
    sample_order.user_id = 99
    mock_db.scalar.return_value = sample_order

    response = client.delete("/orders/101")

    assert response.status_code == 404
    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()


def test_admin_can_delete_another_users_order(
        client,
        mock_db,
        mock_user,
        sample_order,
        sample_product,
):
    """
    Verify that an admin can delete any order.
    """
    mock_user.id = 42
    mock_user.role = "admin"
    sample_order.user_id = 99
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.delete("/orders/101")

    assert response.status_code == 204
    assert sample_product.stock == 12
    mock_db.delete.assert_called_once_with(sample_order)
    mock_db.commit.assert_called_once()


def test_delete_order_returns_not_found_when_order_does_not_exist(
        client,
        mock_db
):
    """
    Verify that deleting a nonexistent order returns 404.
    """
    mock_db.scalar.return_value = None

    response = client.delete("/orders/999")

    assert response.status_code == 404
    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()


def test_delete_order_rolls_back_on_database_error(
        client,
        mock_db,
        mock_user,
        sample_order,
        sample_product,
):
    """
    Verify that database errors trigger a rollback.
    """
    mock_user.id = 42
    mock_user.role = "customer"
    mock_db.scalar.side_effect = [sample_order, sample_product]
    mock_db.commit.side_effect = SQLAlchemyError("Database error")

    response = client.delete("/orders/101")

    assert response.status_code == 500
    mock_db.delete.assert_called_once_with(sample_order)
    mock_db.rollback.assert_called_once()


def test_customer_cannot_update_delivered_order(
        client,
        mock_db,
        mock_user,
        sample_order,
):
    """
    Verify that customers cannot modify delivered orders.
    """
    mock_user.id = 42
    mock_user.role = "customer"
    sample_order.status = "delivered"
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"quantity": 5},
    )

    assert response.status_code == 403
    mock_db.commit.assert_not_called()


def test_admin_cannot_skip_order_status(
    client,
    mock_db,
    mock_user,
    sample_order,
):
    """Verify that admins cannot skip required order statuses."""
    mock_user.id = 42
    mock_user.role = "admin"
    sample_order.status = "pending"
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"status": "shipped"},
    )

    assert response.status_code == 403
    assert sample_order.status == "pending"


def test_admin_can_cancel_paid_order(
    client,
    mock_db,
    mock_user,
    sample_order,
    sample_product,
):
    """
    Verify that admins can cancel paid orders
    and that the product inventory is restored.
    """
    mock_user.id = 42
    mock_user.role = "admin"
    sample_order.status = "paid"
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"status": "cancelled"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    # Restore the two units reserved by the order.
    assert sample_product.stock == 12

    assert mock_db.scalar.call_count == 2
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()



def test_admin_can_reduce_quantity_and_cancel_order(
    client,
    mock_db,
    mock_user,
    sample_order,
    sample_product,
):
    """
    Verify that reducing the quantity and cancelling an order
    in the same request restores only the new quantity.
    """
    mock_user.id = 42
    mock_user.role = "admin"
    sample_order.status = "pending"
    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={
            "quantity": 1,
            "status": "cancelled",
        },
    )

    assert response.status_code == 200

    order_data = response.json()

    assert order_data["quantity"] == 1
    assert order_data["status"] == "cancelled"

    # Restore both the released quantity and the remaining reservation.
    assert sample_product.stock == 12

    # The order and product are each queried once.
    assert mock_db.scalar.call_count == 2
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()



def test_admin_cannot_cancel_shipped_order(
    client,
    mock_db,
    mock_user,
    sample_order,
):
    """Verify that admins cannot cancel shipped orders."""
    mock_user.id = 42
    mock_user.role = "admin"
    sample_order.status = "shipped"
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"status": "cancelled"},
    )

    assert response.status_code == 403
    assert sample_order.status == "shipped"


def test_admin_cannot_modify_delivered_order_status(
    client,
    mock_db,
    mock_user,
    sample_order,
):
    """Verify that delivered orders are terminal."""
    mock_user.id = 42
    mock_user.role = "admin"
    sample_order.status = "delivered"
    mock_db.scalar.return_value = sample_order

    response = client.patch(
        "/orders/101",
        json={"status": "paid"},
    )

    assert response.status_code == 403
    assert sample_order.status == "delivered"


@pytest.mark.parametrize("order_id", [0, -1])
def test_update_order_rejects_invalid_order_id(
    client,
    mock_db,
    order_id,
):
    """Verify that PATCH rejects non-positive order IDs."""
    response = client.patch(
        f"/orders/{order_id}",
        json={"quantity": 5},
    )

    assert response.status_code == 422
    mock_db.scalar.assert_not_called()
    mock_db.commit.assert_not_called()


@pytest.mark.parametrize("order_id", [0, -1])
def test_delete_order_rejects_invalid_order_id(
    client,
    mock_db,
    order_id,
):
    """Verify that DELETE rejects non-positive order IDs."""
    response = client.delete(f"/orders/{order_id}")

    assert response.status_code == 422
    mock_db.scalar.assert_not_called()
    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {"quantity": None},
        {"status": None},
        {"unexpected_field": "value"},
        {"quantity": 0},
        {"quantity": -1},
    ],
)
def test_update_order_rejects_invalid_payload(
    client,
    mock_db,
    payload,
):
    """Verify that invalid PATCH payloads return HTTP 422."""
    response = client.patch(
        "/orders/101",
        json=payload,
    )

    assert response.status_code == 422

    # Validation must prevent database access.
    mock_db.scalar.assert_not_called()
    mock_db.commit.assert_not_called()



@pytest.mark.parametrize("role", ["customer", "admin"])
def test_delete_cancelled_order(
    client,
    mock_db,
    mock_user,
    sample_order,
    role,
):
    """Verify that owners and admins can delete cancelled orders."""
    mock_user.role = role
    sample_order.status = "cancelled"

    if role == "admin":
        sample_order.user_id = 99

    mock_db.scalar.return_value = sample_order

    response = client.delete("/orders/101")

    assert response.status_code == 204
    mock_db.scalar.assert_called_once()
    mock_db.delete.assert_called_once_with(sample_order)
    mock_db.commit.assert_called_once()



@pytest.mark.parametrize("role", ["customer", "admin"])
@pytest.mark.parametrize(
    "order_status",
    ["paid", "shipped", "delivered"],
)
def test_delete_protected_order_statuses(
    client,
    mock_db,
    mock_user,
    sample_order,
    role,
    order_status,
):
    """Verify that financial and fulfilled orders cannot be deleted."""
    mock_user.role = role
    sample_order.status = order_status

    if role == "admin":
        sample_order.user_id = 99

    mock_db.scalar.return_value = sample_order

    response = client.delete("/orders/101")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Only pending or cancelled orders can be deleted"
    )

    mock_db.scalar.assert_called_once()
    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()


def test_create_order_returns_409_when_stock_is_insufficient(
    client,
    mock_db,
    sample_product,
):
    """
    Verify that an order cannot exceed available product stock.
    """
    # Set the available stock to 1 unit.
    sample_product.stock = 1
    mock_db.scalar.return_value = sample_product

    # Request 2 units when only 1 is available.
    response = client.post(
        "/orders/",
        json={
            "product_id": 7,
            "quantity": 2,
        },
    )

    # Verify that the API rejects the order.
    assert response.status_code == 409
    assert response.json()["detail"] == "Insufficient product stock"

    # Verify that inventory was not modified.
    assert sample_product.stock == 1

    # Verify that no order was created or committed.
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()

    # Verify that the transaction was rolled back.
    mock_db.rollback.assert_called_once()


def test_update_order_returns_409_when_stock_is_insufficient(
    client,
    mock_db,
    sample_order,
    sample_product,
):
    """
    Verify that increasing an order quantity beyond available stock
    returns HTTP 409 and rolls back the transaction.
    """
    # The order already reserves 2 units.
    # Only 1 additional unit is available.
    sample_product.stock = 1

    mock_db.scalar.side_effect = [sample_order, sample_product]

    response = client.patch(
        "/orders/101",
        json={"quantity": 4},
    )

    # Verify that the API rejects the quantity increase.
    assert response.status_code == 409
    assert response.json()["detail"] == "Insufficient product stock"

    # Verify that neither order quantity nor inventory was changed.
    assert sample_order.quantity == 2
    assert sample_product.stock == 1

    # Verify that the transaction was rolled back.
    assert mock_db.scalar.call_count == 2
    mock_db.rollback.assert_called_once()
    mock_db.commit.assert_not_called()
    mock_db.refresh.assert_not_called()
