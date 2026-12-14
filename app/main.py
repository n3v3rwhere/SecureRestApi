# Import FastAPI to create the application instance.
from fastapi import FastAPI

# Import application settings.
from app.core.config import settings

# Import the authentication router.
from app.api.auth import router as auth_router

# Import the product router.
from app.api.products import router as products_router

# Import the order router.
from app.api.orders import router as orders_router

# Create the FastAPI application instance.
app = FastAPI(
    title=settings.APP_NAME,
    description="A secure REST API with JWT authentication and role-based access control.",
    version="1.0.0",
    debug=settings.DEBUG,
)


# Register the authentication router.
app.include_router(auth_router)

# Register the product router.
app.include_router(products_router)

# Register the order router.
app.include_router(orders_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """
    Check whether the API application is running.

    Returns:
        A dictionary indicating the application's health status.
    """
    return {"status": "healthy"}
