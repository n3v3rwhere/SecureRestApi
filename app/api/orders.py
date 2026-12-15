# Import Annotated for reusable dependency and parameter declaration.
from typing import Annotated

# Import FastAPI tools for routing, dependency injection and HTTP responses.
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

# Import SQLAlchemy Session for database operations.
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# Import the authenticated user dependency.
from app.api.deps import CurrentUser, require_role

# Import the database session dependency.
from app.db.session import get_db

# Import the Order and Product ORM models.
from app.models.order import Order
from app.models.product import Product
from app.models.user import User

# Import the order creation and response schemas.
from app.schemas.order import OrderCreate, OrderResponse, OrderStatus, OrderUpdate


ADMIN_ORDER_TRANSITIONS = {
    OrderStatus.PENDING: {
        OrderStatus.PAID,
        OrderStatus.CANCELLED,
    },
    OrderStatus.PAID: {
        OrderStatus.SHIPPED,
        OrderStatus.CANCELLED,
    },
    OrderStatus.SHIPPED: {
        OrderStatus.DELIVERED,
    },
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}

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
    current_user: Annotated[
        User,
        Depends(require_role("customer", "member", "admin")),
    ],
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


@router.get(
    "/",
    response_model=list[OrderResponse],
)
def list_orders(
    current_user: Annotated[
        User,
        Depends(require_role("customer", "member", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[OrderResponse]:
    """
    Retrieve orders with pagination.

    Customers and members can retrieve only their own orders.
    Administrators can retrieve orders belonging to all users.
    """

    # Build the initial query and sort orders from newest to oldest.
    statement = select(Order).order_by(
        Order.created_at.desc(),
        Order.id.desc(),
    )

    # Restrict non-administrator users to their own orders.
    if current_user.role != "admin":
        statement = statement.where(
            Order.user_id == current_user.id
        )

    # Apply pagination to the query.
    statement = statement.limit(limit).offset(offset)

    # Execute the query and retrieve all matching orders.
    orders = db.scalars(statement).all()

    # Convert ORM objects into response schemas.
    return [
        OrderResponse.model_validate(order)
        for order in orders
    ]

@router.patch("/{order_id}", response_model=OrderResponse)
def update_order(
    order_id: Annotated[int, Path(gt=0)],
    order_data: OrderUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    """
    Partially update an existing order.

    Customers and members can update only their own orders.
    Administrators can update orders belonging to any user.
    """

    # Extract only the fields supplied by the client.
    update_data = order_data.model_dump(exclude_unset=True)

    # Reject empty PATCH requests.
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one field must be provided",
        )

    # Retrieve the requested order.
    order = db.get(Order, order_id)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    # Restrict non-administrators to their own orders.
    if current_user.role != "admin" and order.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    # Normalize the current status to an enum.
    current_status = OrderStatus(order.status)

    # Enforce business rules based on the user's role.
    if current_user.role == "admin":

        # Validate administrator status transitions.
        if "status" in update_data:
            allowed_transitions = ADMIN_ORDER_TRANSITIONS[current_status]

            if update_data["status"] not in allowed_transitions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        f"Cannot transition order from "
                        f"{current_status.value} to "
                        f"{update_data['status'].value}"
                    ),
                )

    else:
        # Only pending orders can be modified by customers and members.
        if current_status != OrderStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only pending orders can be modified",
            )

        # Non-administrators can only cancel their own pending orders.
        if (
            "status" in update_data
            and update_data["status"] != OrderStatus.CANCELLED
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can change order status",
            )

    # Apply the permitted updates.
    for field, value in update_data.items():
        setattr(order, field, value)

    # Persist the changes.
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(order)

    return OrderResponse.model_validate(order)



@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(
    order_id: Annotated[int, Path(gt=0)],
    current_user: Annotated[
        User,
        Depends(require_role("customer", "member", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """
    Delete an order owned by the current user.

    Admins can delete orders belonging to any user.
    Only pending and cancelled orders can be deleted.
    """

    # Retrieve the requested order.
    order = db.get(Order, order_id)

    # Return 404 if the order does not exist.
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    # Prevent customers and members from deleting other users' orders.
    if current_user.role != "admin" and order.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    # Normalize the order status to the OrderStatus enum.
    current_status = OrderStatus(order.status)

    # Only pending and cancelled orders can be deleted.
    if current_status not in {
        OrderStatus.PENDING,
        OrderStatus.CANCELLED,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending or cancelled orders can be deleted",
        )

    # Delete the order and persist the transaction.
    try:
        db.delete(order)
        db.commit()
    except SQLAlchemyError:
        # Roll back the transaction if the database operation fails.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete order",
        )

    return None
