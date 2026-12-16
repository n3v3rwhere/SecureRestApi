
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from decimal import Decimal

from sqlalchemy import select

from app.models.product import Product


def test_product_row_lock_serializes_concurrent_inventory_updates(
    integration_session_factory,
):
    """
    Verify that PostgreSQL makes a second transaction wait
    until the first transaction releases its product row lock.
    """

    # Create a product with ten units of stock.
    with integration_session_factory() as session:
        product = Product(
            name="Integration Test Product",
            category="Testing",
            price=Decimal("10.00"),
            stock=10,
        )
        session.add(product)
        session.commit()
        product_id = product.id

    second_transaction_started = Event()
    second_transaction_acquired_lock = Event()

    def acquire_product_lock():
        """Acquire the product lock in an independent transaction."""

        with integration_session_factory() as session:
            with session.begin():
                second_transaction_started.set()

                statement = (
                    select(Product)
                    .where(Product.id == product_id)
                    .with_for_update()
                )

                locked_product = session.scalar(statement)

                assert locked_product is not None

                second_transaction_acquired_lock.set()

                return locked_product.stock

    # Keep the executor outside the first transaction.
    # This allows the first transaction to commit while the
    # worker thread is waiting for the PostgreSQL row lock.
    with ThreadPoolExecutor(max_workers=1) as executor:

        with integration_session_factory() as first_session:
            with first_session.begin():
                statement = (
                    select(Product)
                    .where(Product.id == product_id)
                    .with_for_update()
                )

                locked_product = first_session.scalar(statement)

                assert locked_product is not None

                # Reserve three units.
                locked_product.stock -= 3
                first_session.flush()

                # Start the second transaction.
                future = executor.submit(acquire_product_lock)

                assert second_transaction_started.wait(timeout=5)

                # The second transaction must remain blocked.
                assert not second_transaction_acquired_lock.wait(
                    timeout=0.2
                )

            # Transaction A commits here and releases its lock.

        # Transaction B should now acquire the lock.
        observed_stock = future.result(timeout=5)

    assert second_transaction_acquired_lock.is_set()
    assert observed_stock == 7

    # Verify the persisted inventory using a fresh session.
    with integration_session_factory() as session:
        final_product = session.get(Product, product_id)

        assert final_product is not None
        assert final_product.stock == 7
