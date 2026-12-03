# pytest provides the testing framework and exeption assertations.
import pytest

# Decimal represents monetary values without floating-point precision errors.
from decimal import Decimal

# ValidationError is raised when pydantic rejects invalid input.
from pydantic import ValidationError

# Import the product response schema being tested.
from app.schemas.product import ProductResponse

from types import SimpleNamespace


def test_product_response_with_valid_data():
    """
    A product with valid field values should pass validation.
    """

    # Create a product response using valid product information.
    product = ProductResponse(
        id=1,
        name="Wireless Mouse",
        description="A wireless optical mouse",
        price=Decimal("29.99"),
        stock=100,
    )


    # Verify that the schema preserves the supplied values.
    assert product.id == 1
    assert product.name == "Wireless Mouse"
    assert product.price == Decimal("29.99")
    assert product.stock == 100


def test_product_response_with_negative_price():
    """
    A negative product price should fail validation.
    """

    # Pydantic should raise ValidationError because price cannot be negative.
    with pytest.raises(ValidationError):
        ProductResponse(
            id=1,
            name="Wireless Mouse",
            price=Decimal("-10.00"),
            stock=100,
        )


def test_product_response_with_excessive_decimal_places():
    """
    A price with more than two decimal places fail validation.
    """

    # The price field allows a maximum of two decimal places.
    with pytest.raises(ValidationError):
        ProductResponse(
            id=1,
            name="Wireless Mouse",
            price=Decimal("29.999"),
            stock=100,
        )


def test_product_response_with_negative_stock():
    """
    A negative inventory quantity should fail validation.
    """

    # Pydantic should reject negative stock values.
    with pytest.raises(ValidationError):
        ProductResponse(
            id=1,
            name="Wireless Mouse",
            price=Decimal("29.99"),
            stock=-5,
        )


def test_product_response_with_optional_description():
    """
    A product without a description should pass validation.
    """

    # The description field is optional and defaults to None.
    product = ProductResponse(
        id=2,
        name="Keyboard",
        price=Decimal("59.99"),
        stock=50,
    )

    assert product.description is None


def test_product_response_serialization():
    """
    ProductResponse should read values from an ORM-style object.
    """

    # Simulate an object with attributes similar to a SQLAlchemy model.
    product_orm = SimpleNamespace(
        id=3,
        name="USB-C Cable",
        description="One-meter charging cable",
        price=Decimal("12.50"),
        stock=200,
    )

    # Validate the ORM object's attributes against the response schema.
    product = ProductResponse.model_validate(product_orm)

    # Convert the validated schema into a Python dictionary.
    product_data = product.model_dump()

    # Verify that the ORM attributes were correctly read.
    assert product_data["id"] == 3
    assert product_data["name"] == "USB-C Cable"
    assert product_data["price"] == Decimal("12.50")
    assert product_data["stock"] == 200


def test_product_response_with_expensive_price_digits():
    """
    A price exceeding 10 total digits should fail validation.
    """

    with pytest.raises(ValidationError):
        ProductResponse(
            id=1,
            name="Expensive Product",
            price=Decimal("100000000.00"),
            stock=10,
        )