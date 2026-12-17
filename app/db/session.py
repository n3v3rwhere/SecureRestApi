# Import Generator to describe a function that yields database sessions.
from collections.abc import Generator

# Import Session, the SQLAlchemy class used to interact with database.
from sqlalchemy.orm import Session

# Import the configured SessionLocal factory.
from app.db.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """
    Provide a database session for a single API request.

    The session is created when the request starts and closed
    automatically after the request has finished.

    Using a generator with yield allows FastAPI to manage
    the dependency lifecycle.
    """

    # Create a new database session.
    db = SessionLocal()
    try:
        # Provide the session to the API endpoint
        yield db
    finally:
        # Always close the session, even if an exception occurs.
        db.close()
