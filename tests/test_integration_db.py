
# Import SQLAlchemy inspection utilities.
from sqlalchemy import inspect


def test_integration_database_has_expected_tables(integration_engine):
    """
    Verify that the isolated PostgreSQL database is reachable
    and contains all ORM tables required by the application.
    """

    inspector = inspect(integration_engine)

    table_names = set(inspector.get_table_names())

    assert table_names == {
        "users",
        "products",
        "orders",
    }
