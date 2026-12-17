# Import Annotated for reusable dependency and parameter declaration.
from typing import Annotated

# Import FastAPI tools for routing, dependency injection and HTTP responses.
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

# Import SQL query construction and row-level locking support.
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


def get_locked_product(
    db: Session,
    product_id: int,
) -> Product | None:
    """
    Retrieve and lock a product row for inventory updates.

    The row-level lock prevents concurrent transactions from
    modifying the same product inventory simultaneously.
    """

    statement = (
        select(Product)
        .where(Product.id == product_id)
        .with_for_update()
    )

    return db.scalar(statement)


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
    Create an order and reserve the required product inventory.

    The product row is locked during the transaction to prevent
    concurrent requests from overselling available stock.
    """

    try:
        # Retrieve and lock the product row for this transaction.
        product = get_locked_product(db, order_data.product_id)

        # Reject requests for nonexistent products.
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )

        # Ensure sufficient inventory is available.
        if product.stock < order_data.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Insufficient product stock",
            )

        # Reserve the requested inventory.
        product.stock -= order_data.quantity

        # Create the order using the authenticated user's ID.
        new_order = Order(
            user_id=current_user.id,
            product_id=product.id,
            quantity=order_data.quantity,
        )

        # Add the order to the same transaction.
        db.add(new_order)

        # Send pending changes to the database without committing.
        db.flush()

        # Retrieve database-generated values.
        db.refresh(new_order)

        # Build the response before committing the transaction.
        response = OrderResponse.model_validate(new_order)

        # Persist both the inventory change and the new order.
        db.commit()

        return response

    except HTTPException:
        # Roll back any pending transaction changes before propagating
        # an expected HTTP error.
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        # Roll back inventory and order changes on database failure.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create order",
        ) from exc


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


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: Annotated[int, Path(gt=0)],
    current_user: Annotated[
        User,
        Depends(require_role("customer", "member", "admin")),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    """
    Retrieve a specific order.

    Customers and members can retrieve only their own orders.
    Administrators can retrieve orders belonging to any user.
    """

    statement = select(Order).where(Order.id == order_id)
    order = db.scalar(statement)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    # Hide orders belonging to other users.
    if current_user.role != "admin" and order.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    return OrderResponse.model_validate(order)


@router.patch("/{order_id}", response_model=OrderResponse)
def update_order(
    order_id: Annotated[int, Path(gt=0)],
    order_data: OrderUpdate,
    current_user: Annotated[
        User,
        Depends(require_role("customer", "member", "admin")),
    ],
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

    try:
        # Retrieve and lock the order row for this transaction.
        statement = (
            select(Order)
            .where(Order.id == order_id)
            .with_for_update()
        )

        order = db.scalar(statement)

        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )

        # Restrict non-administrators to their own orders.
        if current_user.role != "admin" and order.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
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

    except HTTPException:
        # Release the order lock and clear the failed transaction.
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        # Roll back if the order query fails.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update order",
        ) from exc

    # Track the product row if an inventory adjustment is required.
    product = None

    try:
        # Adjust inventory when the order quantity changes.
        if "quantity" in update_data:
            # Quantity changes are allowed only for pending orders.
            if current_status != OrderStatus.PENDING:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only pending orders can have their quantity changed",
                )

            # Calculate the difference between the new and current quantities.
            quantity_difference = update_data["quantity"] - order.quantity

            # Lock the product row before changing its inventory.
            if quantity_difference != 0:
                product = get_locked_product(db, order.product_id)

                if product is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Product not found",
                    )

                # Reject quantity increases when stock is insufficient.
                if quantity_difference > 0 and product.stock < quantity_difference:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Insufficient product stock",
                    )

                # A positive difference consumes stock.
                # A negative difference restores stock.
                product.stock -= quantity_difference

        # Restore inventory when an order is cancelled.
        if (
            "status" in update_data
            and update_data["status"] == OrderStatus.CANCELLED
            and current_status in {
                OrderStatus.PENDING,
                OrderStatus.PAID,
            }
        ):
            # Reuse the product row if it was already locked above.
            if product is None:
                product = get_locked_product(db, order.product_id)

            if product is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Product not found",
                )

            # Restore the quantity reserved by this order.
            # Use the requested quantity if it is also being updated.
            quantity_to_restore = update_data.get(
                "quantity",
                order.quantity,
            )

            product.stock += quantity_to_restore

        # Apply the permitted order updates.
        for field, value in update_data.items():
            setattr(order, field, value)

        # Flush changes to the database without committing the transaction.
        db.flush()

        # Retrieve database-generated values while the transaction is active.
        db.refresh(order)

        # Validate the response before committing the transaction.
        response = OrderResponse.model_validate(order)

        # Commit inventory and order changes atomically.
        db.commit()

        return response

    except HTTPException:
        # Roll back both inventory and order changes on HTTP errors.
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        # Roll back inventory and order changes on database errors.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update order",
        ) from exc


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

    Deleting a pending order restores its reserved inventory.
    Deleting a cancelled order does not restore inventory again.
    """

    try:
        # Retrieve and lock the order row to prevent concurrent modifications.
        statement = (
            select(Order)
            .where(Order.id == order_id)
            .with_for_update()
        )

        order = db.scalar(statement)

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

        # Restore reserved inventory when deleting a pending order.
        if current_status == OrderStatus.PENDING:
            # Lock the product row before modifying its stock.
            product = get_locked_product(db, order.product_id)

            if product is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Product not found",
                )

            # Return the order's reserved quantity to available stock.
            product.stock += order.quantity

        # Delete the order in the same transaction as the stock update.
        db.delete(order)
        db.commit()

    except HTTPException:
        # Roll back inventory and order changes on expected HTTP errors.
        db.rollback()
        raise

    except SQLAlchemyError as exc:
        # Roll back the transaction if a database operation fails.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete order",
        ) from exc

    return None
