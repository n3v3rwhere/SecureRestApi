# Import Annotated for reusable dependency and parameter declaration.
from typing import Annotated

# Import FastAPI tools for routing, dependency injection and HTTP responses.
from fastapi import APIRouter, Depends, HTTPException, status

# Import SQLAlchemy Session for database operations.
from sqlalchemy.orm import Session

# Import the authenticated user dependency.
from app.api.deps import CurrentUser

# Import the database session dependency.
from app.db.session import get_db

# Import the Order and Product ORM models.
from app.models.order import Order
from app.models.product import Product

# Import the order creation and response schemas.
from app.schemas.order import OrderCreate, OrderResponse

from sqlalchemy.exc import SQLAlchemyError


# Create a router for order-related endpoints.
router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


@router.post(
    "/",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    order_data: OrderCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    """
    Create an order for the authenticated user.

    The user's ID is obtained from the authentication dependency.
    The client cannot specify the order owner or initial status.
    """

    # Check whether the requested product exists.
    product = db.get(Product, order_data.product_id)

    # Return HTTP 404 if the product does not exist.
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    # Create the order using the authenticated user's ID.
    # The database supplies the default status and creation timestamp.
    new_order = Order(
        user_id=current_user.id,
        product_id=order_data.product_id,
        quantity=order_data.quantity,
    )

    # Add the new order to the current database session.
    db.add(new_order)

    # Commit the transaction to persist the order.
    try:
        db.commit()
    except SQLAlchemyError:
        # Roll back the transaction if the database operation fails.
        db.rollback()
        raise

    # Refresh the ORM object to retrieve database-generated values.
    db.refresh(new_order)

    # Validate and return the created order.
    return OrderResponse.model_validate(new_order)