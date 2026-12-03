# URL creates a database connection URL safely
# create_engine creates a SQLAlchemy engine that manages connections to the database
from sqlalchemy.engine import URL, create_engine

# Sessionmaker creates a factory for new database sessions
from sqlalchemy.orm import sessionmaker

# Import the application configuration
from app.core.config import settings


# Build the PostgreSQL database connection URL using the settings from the configuration
# URL.create handles special characters in password correctly, ensuring a valid connection string
DATABASE_URL = URL.create(
    # Use the PostgreSQL driver for SQLAlchemy psycopg 3
    drivername="postgresql+psycopg",

    # PostgreSQL username from the settings
    username=settings.DB_USER,

    # PostgreSQL password from the settings
    password=settings.DB_PASSWORD,

    # PostgreSQL server address from the settings
    host=settings.DB_HOST,

    # PostgreSQL server port from the settings
    port=settings.DB_PORT,

    # Name of the database to connect to from the settings
    database=settings.DB_NAME,
)



# Create a SQLAlchemy engine that manages connections to the PostgreSQL database
# The engine manages database connections and connection pooling
engine = create_engine(
    DATABASE_URL,

    # Check whether a pooled connection is still alive
    # before using it, which helps avoid errors with stale connections
    pool_pre_ping=True,
)


# Create a session factory that will generate new database sessions
# Each database operation will obtain its own Session instance
SessionLocal = sessionmaker(
    # Bind session to our PostgreSQL engine
    bind=engine,

    # Do not automatically flush pending changes before every query
    autoflush=False,

    # Keep ORM objects accessible after a transaction is committed
    expire_on_commit=False,
)
