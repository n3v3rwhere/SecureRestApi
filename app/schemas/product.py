# Import Decimal to represent monetary values accuratly.
# Unlike float, Decimal avoids comon floating-point precision errors.
from decimal import Decimal

# BaseModel: Base class for Pydantic schemas.
# ConfigDict: Configures Pydantic model behavior.
# Field: Defines validation rules for individual fields.
from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    """
    Base schema containing the comon fields of a product.

    These fields describe the information that can be returned
    when client requests product details.
    """

    # Product name must contain at least 1 character
    # and cannot exceed 150 characters.
    name: str = Field(min_length=1, max_length=150)

    # Optional product description.
    # None is allowed when no description is available.
    description: str | None = None

    # Product price represented as Decimal for financial accuracy.
    # The value must be greater than or equal to zero.
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

    # Available inventory quantity.
    # Stock cannot be negative.
    stock: int = Field(ge=0)


class ProductResponse(ProductBase):
    """
    Schema used to return product information through the API.
    This schema is read-only from API client's perspective.
    It doesn't provide fields for creating or updating products.
    """

    # Allows Pydantic to read values directly from SQLAlchemy ORM objects.
    model_config = ConfigDict(from_attributes=True)

    # Unique identifier assigned to the product by the database.
    id: int