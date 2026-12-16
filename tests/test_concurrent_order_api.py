
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import get_current_user
from app.api.orders import router as orders_router
from app.db.session import get_db
from app.models.order import Order
from app.models.product import Product
from app.models.user import User


def create_test_app(session_factory, authenticated_user):
    """
    Create an application that uses PostgreSQL test sessions
    and a controlled authenticated user.
    """

    app = FastAPI()
    app.include_router(orders_router)

    def override_get_db():
        with session_factory() as session:
            yield session

    def override_get_current_user():
        return authenticated_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )

    return app


def submit_order(app, product_id):
    """Submit one order through the real FastAPI endpoint."""

    with TestClient(app) as client:
        return client.post(
            "/orders/",
            json={
                "product_id": product_id,
                "quantity": 1,
            },
        )


def test_concurrent_order_requests_cannot_oversell_inventory(
    integration_session_factory,
):
    """
    Verify that concurrent API requests cannot reserve
    more inventory than PostgreSQL has available.
    """

    # Create two real customer records and one product.
    with integration_session_factory() as session:
        customer_one = User(
            email="concurrent-customer-one@example.com",
            full_name="Concurrent Customer One",
            hashed_password="unused-test-hash",
            role="customer",
        )

        customer_two = User(
            email="concurrent-customer-two@example.com",
            full_name="Concurrent Customer Two",
            hashed_password="unused-test-hash",
            role="customer",
        )

        product = Product(
            name="Concurrent Inventory Test Product",
            category="Testing",
            description="Product used for concurrency testing",
            price=Decimal("10.00"),
            stock=1,
        )

        session.add_all([
            customer_one,
            customer_two,
            product,
        ])
        session.commit()

        # Preserve the generated database IDs.
        customer_one_id = customer_one.id
        customer_two_id = customer_two.id
        product_id = product.id

    # These lightweight objects represent authenticated users.
    # Their corresponding user records exist in PostgreSQL.
    user_one = SimpleNamespace(
        id=customer_one_id,
        role="customer",
    )

    user_two = SimpleNamespace(
        id=customer_two_id,
        role="customer",
    )

    # Build separate applications so each request has
    # its own authenticated customer.
    app_one = create_test_app(
        integration_session_factory,
        user_one,
    )

    app_two = create_test_app(
        integration_session_factory,
        user_two,
    )

    # Submit both requests concurrently.
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_one = executor.submit(
            submit_order, app_one, product_id
        )
        future_two = executor.submit(
            submit_order, app_two, product_id
        )

        response_one = future_one.result(timeout=10)
        response_two = future_two.result(timeout=10)

    # Exactly one customer must successfully create an order.
    response_statuses = sorted([
        response_one.status_code,
        response_two.status_code,
    ])

    assert response_statuses == [201, 409]

    # Verify that the unsuccessful request received the expected error.
    conflict_response = (
        response_one
        if response_one.status_code == 409
        else response_two
    )

    assert conflict_response.json()["detail"] == (
        "Insufficient product stock"
    )

    # Verify the final persisted inventory and order count.
    with integration_session_factory() as session:
        final_product = session.get(Product, product_id)

        order_count = session.scalar(
            select(func.count(Order.id)).where(
                Order.product_id == product_id
            )
        )

        assert final_product is not None
        assert final_product.stock == 0
        assert order_count == 1
