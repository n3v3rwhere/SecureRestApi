
# Import pytest to define reusable test fixtures.
import pytest

# Import SQLAlchemy utilities for database connections and SQL execution.
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Import the shared application database URL.
from app.db.database import DATABASE_URL

# Import Base and all ORM models.
# Importing app.models registers every model with Base.metadata.
import app.models
from app.db.base import Base


@pytest.fixture(scope="session")
def integration_engine():
    """
    Create an isolated PostgreSQL engine for integration tests.

    The fixture creates the ORM tables before testing and removes
    them afterward. It must never operate on the application database.
    """

    # Override only the database name, preserving the configured
    # host, port, username, password, and PostgreSQL driver.
    test_database_url = DATABASE_URL.set(
        database="secure_api_test"
    )

    # Refuse to run if the URL does not target the test database.
    if test_database_url.database != "secure_api_test":
        raise RuntimeError(
            "Integration tests must use secure_api_test."
        )

    # Create a dedicated engine for integration tests.
    engine = create_engine(
        test_database_url,
        pool_pre_ping=True,
    )

    # Track whether the actual PostgreSQL database was verified.
    database_verified = False

    try:
        # Verify the actual database selected by PostgreSQL.
        with engine.connect() as connection:
            current_database = connection.scalar(
                text("SELECT current_database()")
            )

        # Refuse schema operations on another database.
        if current_database != "secure_api_test":
            raise RuntimeError(
                f"Unsafe integration database: {current_database}"
            )

        database_verified = True

        # Create the tables defined by the registered ORM models.
        Base.metadata.create_all(bind=engine)

        # Make the engine available to integration tests.
        yield engine

    finally:
        try:
            # Only attempt destructive cleanup after database verification.
            if database_verified:
                with engine.connect() as connection:
                    current_database = connection.scalar(
                        text("SELECT current_database()")
                    )

                if current_database == "secure_api_test":
                    Base.metadata.drop_all(bind=engine)

        finally:
            # Always release database connections, even if cleanup fails.
            engine.dispose()


@pytest.fixture
def integration_session_factory(integration_engine):
    """
    Provide a factory for creating independent PostgreSQL sessions.

    Each session represents a separate database transaction and
    can be used independently by concurrent test workers.
    """

    return sessionmaker(
        bind=integration_engine,
        autoflush=False,
        expire_on_commit=False,
    )
