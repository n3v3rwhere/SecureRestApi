# Import datetime to create test timestamps.
from datetime import datetime

# SimpleNamespace creates lightweight objects that simulate ORM instances.
from types import SimpleNamespace

# pytest provides the testing framework and exeption assertions.
import pytest

# ValidationError is raised when Pydantic rejects invalid input.
from pydantic import ValidationError

# Import the order schemas being tested.
from app.schemas.order import OrderCreate, OrderResponse, OrderStatus, OrderUpdate



def test_order_create_with_valid_data():
    """
    A valid product ID and quantity should pass validation.
    """

    order = OrderCreate(
        product_id=1,
        quantity=2,
    )

    assert order.product_id == 1
    assert order.quantity == 2


def test_order_create_with_zero_product_id():
    """
    A product ID of zero shpuld fail validation.
    """

    with pytest.raises(ValidationError):
        OrderCreate(
            product_id=0,
            quantity=2,
        )


def test_order_create_with_negative_product_id():
    """
    A negative product ID should fail validation.
    """

    with pytest.raises(ValidationError):
        OrderCreate(
            product_id=-1,
            quantity=2,
        )


def test_create_order_with_zero_quantity():
    """
    A quantity of zero should fail validation.
    """

    with pytest.raises(ValidationError):
        OrderCreate(
            product_id=1,
            quantity=0,
        )


def test_order_create_with_negative_quantity():
    """
    A negative quantity should fail validation.
    """

    with pytest.raises(ValidationError):
        OrderCreate(
            product_id=1,
            quantity=-2,
        )


@pytest.mark.parametrize(
    "extra_field",
    [
        {"user_id": 999},
        {"id": 999},
        {"created_at": "2026-01-01T00:00:00Z"},
    ],
)
def test_order_create_rejects_server_controlled_fields(extra_field):
    """
    Verify that clients cannot update server-controlled fields.
    """

    with pytest.raises(ValidationError):
        OrderCreate(**extra_field)


@pytest.mark.parametrize(
    "status",
    [
        "pending",
        "paid",
        "shipped",
        "delivered",
        "cancelled",
    ],
)

def test_order_response_with_valid_status(status):
    """
    Every supported order status should pass validation.
    """

    order = OrderResponse(
        id=1,
        user_id=10,
        product_id=2,
        quantity=3,
        status=status,
        created_at=datetime(2026, 12, 4, 10, 0, 0),
    )

    assert order.status == status


def test_order_reponse_with_invalid_status():
    """
    An unsupported order status should fail validation.
    """

    with pytest.raises(ValidationError):
        OrderResponse(
            id=1,
            user_id=10,
            product_id=2,
            quantity=3,
            status="processing",
            created_at=datetime(2026, 12, 4, 10, 0, 0),
        )


def test_order_response_serialization_from_orm_object():
    """
    OrderResponse should read attributes from an ORM-style object.
    """

    # Simulate an SQLAlchemy order model instance.
    order_orm = SimpleNamespace(
        id=1,
        user_id=10,
        product_id=2,
        quantity=3,
        status="pending",
        created_at=datetime(2026, 12, 4, 10, 0 ,0),
    )

    # Convert the ORM-style object into Pydantic response schema.
    order = OrderResponse.model_validate(order_orm)

    # Convert tha validated schema into Python dictionary.
    order_data = order.model_dump()

    assert order_data["id"] == 1
    assert order_data["user_id"] ==10


def test_order_update_with_quantity():
    """
    Verify that an order can be updated with quantity.
    """
    update = OrderUpdate(quantity=5)

    assert update.quantity == 5
    assert update.status is None


def test_order_update_with_status():
    """
    Verify that an order can be updated with a status.
    """
    update = OrderUpdate(status=OrderStatus.SHIPPED)

    assert update.status == OrderStatus.SHIPPED
    assert update.quantity is None


def test_order_update_with_multiple_fields():
    """
    Verify that multiple order fields can be updated together.
    """
    update = OrderUpdate(
        quantity=3,
        status=OrderStatus.PAID,
    )

    assert update.quantity == 3
    assert update.status == OrderStatus.PAID


def test_order_update_rejects_zero_quantity():
    """
    Verify that zero quantity is rejected.
    """
    with pytest.raises(ValidationError):
        OrderUpdate(quantity=0)


def test_order_update_rejects_negative_quantity():
    """
    Verify that negative quantity is rejected.
    """
    with pytest.raises(ValidationError):
        OrderUpdate(quantity=-1)


@pytest.mark.parametrize(
    "extra_field",
    [
        {"user_id": 999},
        {"id": 999},
        {"created_at": "2026-01-01T00:00:00Z"},
    ],
)
def test_order_update_rejects_server_controlled_fields(extra_field):
    """
    Verify that clients cannot update server-controlled fields.
    """
    with pytest.raises(ValidationError):
        OrderUpdate(**extra_field)


def test_order_update_rejects_null_quantity():
    """
    Verify that explicitly null quantity is rejected.
    """
    with pytest.raises(ValidationError):
        OrderUpdate(quantity=None)


def test_order_update_rejects_null_status():
    """
    Verify tha explicitly null status is rejected.
    """
    with pytest.raises(ValidationError):
        OrderUpdate(status=None)


def test_order_update_rejects_invalid_status():
    """
    Verify that unsupported order statuses are rejected.
    """
    with pytest.raises(ValidationError):
        OrderUpdate(status="invalid")
