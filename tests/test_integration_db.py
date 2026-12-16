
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


def test_integration_database_has_expected_order_indexes(integration_engine):
    """
    Verify that PostgreSQL created all expected secondary indexes
    on the orders table from the SQLAlchemy ORM metadata.
    """

    inspector = inspect(integration_engine)

    indexes = inspector.get_indexes("orders")

    index_names = {
        index["name"]
        for index in indexes
    }

    assert index_names == {
        "idx_orders_created_id",
        "idx_orders_product_id",
        "idx_orders_status",
        "idx_orders_user_created_id",
    }


def test_integration_database_has_expected_product_indexes(integration_engine):
    """
    Verify that PostgreSQL created all expected secondary indexes
    on the products table from the SQLAlchemy ORM metadata.
    """

    inspector = inspect(integration_engine)

    indexes = inspector.get_indexes("products")

    index_names = {
        index["name"]
        for index in indexes
    }

    assert index_names == {
        "idx_products_category",
    }
