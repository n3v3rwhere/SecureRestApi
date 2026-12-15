# Import datetime to represent order creation timestamps.
from datetime import datetime

# Import Enum to define a fixed set of allowed order statuses.
from enum import Enum


# BaseModel: Base class for Pydantic schemas.
# ConfigDict: Configures Pydantic model behavior.
# Field: Defines validation rules for individual fields.
from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrderStatus(str, Enum):
    """
    Defines the statuses that an order can have.

    Inheriting from str and Enum makes these values compatible
    with JSON serialization and Pydantic validation.
    """

    # The order has been created but not yet processed.
    PENDING = "pending"

    # The order has been paid.
    PAID = "paid"

    # The order has been shipped.
    SHIPPED = "shipped"

    # The order has been delivered.
    DELIVERED = "delivered"

    # The order has been cancelled.
    CANCELLED = "cancelled"


class OrderBase(BaseModel):
    """
    Base schema containing fields shared by order schemas.
    """

    # Identifier of the product associated with this order.
    # The database uses an integer primary key for products.
    product_id: int = Field(gt=0)

    # Number of product units requested.
    # Quantity must be at least 1.
    quantity: int = Field(gt=0)


class OrderCreate(OrderBase):
    """
    Schema for validating incoming order creation requests.

    The authenticated user's identity must be obtained from
    the JWT authentication dependency, not from request data.
    """

    # Reject fields that are not explicitly declared in this schema.
    # This prevents clients from submitting server-controlled fields
    # such as user_id, status or other unexpected properties.
    model_config = ConfigDict(extra="forbid")


class OrderUpdate(BaseModel):
    """
    Schema for partially updating an existing order.

    Both fields are optional because clients may update
    only the values they need to change.
    """

    model_config = ConfigDict(extra="forbid")

    quantity: int | None = Field(default=None, gt=0)
    status: OrderStatus | None = None

    @field_validator("quantity", "status", mode="before")
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class OrderResponse(OrderBase):
    """
    Schema for returning order information through the API.
    The user ID, order status, and creation timestamp are included
    in the response but are controlled by the server.
    """

    # Allows Pydantic to read values directly from SQLAlchemy ORM objects.
    model_config = ConfigDict(from_attributes=True)

    # Unique identifier assigned to the order by the database.
    id: int

    # Identifier of the user who owns this order.
    user_id: int

    # Current order status, restricted to OrderStatus values.
    status: OrderStatus

    # Date and time when order was created.
    created_at: datetime
