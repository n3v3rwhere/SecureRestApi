# Import DeclarativeBase, the foundation for SQLAlchemy ORM models
from sqlalchemy.orm import DeclarativeBase


# Define the common base class inherited by every SQLAlchemy ORM model in the application
class Base(DeclarativeBase):
    # SQLAlchemy automatically collects model metadata here
    # This metadata describes the tables and their relationships
    pass
