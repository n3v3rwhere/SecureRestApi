# Import Annotated for reusable dependency and parameter declarations.
from typing import Annotated

# Import FastAPI tools for routing, dependency injection, and HTTP errors.
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

# Import SQLAlchemy select for constructing database queries.
from sqlalchemy import select

# Import SQLAlchemy Session for database operations.
from sqlalchemy.orm import Session

# Import the authenticated user dependency and database session dependency.
from app.api.deps import CurrentUser
from app.db.session import get_db

# Import the Product ORM model.
from app.models.product import Product

# Import the product response schema.
from app.schemas.product import ProductResponse


# Create a router for product-related endpoints.
router = APIRouter(
    prefix="/products",
    tags=["Products"],
)


@router.get(
    "/",
    response_model=list[ProductResponse],
)
def list_products(
    # Require a valid authenticated user.
    current_user: CurrentUser,

    # Obtain a database session for this request.
    db: Annotated[Session, Depends(get_db)],

    # Maximum number of products returned in one request.
    limit: Annotated[int, Query(ge=1, le=100)] = 20,

    # Number of products skipped before returning results.
    offset: Annotated[int, Query(ge=0)] = 0,

    # Optionally filter products by their category.
    category: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
) -> list[ProductResponse]:

    """
    Retrieve a paginated list of products.

    Authentication is required. Clients can optionally filter
    products by category and control pagination using limit
    and offset.
    """

    # Start building a query that selects all products.
    statement = select(Product)

    # Apply the category filter only when a category is provided.
    if category is not None:
        statement = statement.where(Product.category == category)

    # Order by product ID to provide deterministic pagination.
    statement = statement.order_by(Product.id)

    # Apply pagination limits.
    statement = statement.offset(offset).limit(limit)

    # Execute the query and retrieve all matching products.
    products = db.scalars(statement).all()

    # Convert ORM objects into validated response schemas.
    return [
        ProductResponse.model_validate(product)
        for product in products
    ]



@router.get(
    "/{product_id}",
    response_model=ProductResponse,
)
def get_product(
    # Retrieve a valid authenticated user.
    current_user: CurrentUser,

    # Obtain a database session for this request.
    db: Annotated[Session, Depends(get_db)],

    # Product ID must be a positive integer.
    product_id: Annotated[int, Path(gt=0)],
) -> ProductResponse:
    """
    Retrieve a single product by its database ID.

    Returns HTTP 404 when the requested product does not exist.
    """

    # Retrieve the product using its primary key.
    product = db.get(Product, product_id)

    # Return HTTP 404 when no matching product exists.
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    # Convert the ORM object into the public response schema.
    return ProductResponse.model_validate(product)
