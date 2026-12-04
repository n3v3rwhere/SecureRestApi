# Import MagickMock to create a si,ulated database session.
# MagickMock bbehaves like normal Python object, but it also records
# how its methods are called. This allows you to test database session
# behavior without connecting to the actual PostgreSQL database.
#
# Import patch to temporarily perlace the real SessionLocal factory
# with a mock during the test.
# This prevents the resst from creating a real database session.
from unittest.mock import MagicMock, patch

# Import the get_db dependency that you want to test.
# This function is responsible for creating a database session,
# yielding it to FastAPI, and closing it after the request finishes.
from app.db.session import get_db


def test_get_db_yields_session_and_closes_it():
    """
    Verify that get_db creates a session, yields it to the caller,
    and closes it after the generator has finished.

    Thes test checks the complete lifecycle of the database session
    without requiring the real PostgreSQL connection.
    """

    # Create a mock database session.
    # This object simulates a SQLAlchemy Session.
    # It also allows you to check whether methods such as close()
    # were called during the test.
    mock_session = MagicMock()


    # Temporarily replace SessionLocal in the app.db.session.module.
    # Whenever det_db() calls SessionLocal(), the mock session
    # will be returned instead of creating the real database session.
    # The patch is automatically removed when the "with" block ends.
    with patch(
        "app.db.session.SessionLocal",
        return_value=mock_session
    ):

        # Call get_db() to obtain its generator object.
        # Because get_db() contains yield, calling it does not
        # immidiatly execute the function body.
        # It returns a generator that can be advanced with next().
        db_generator = get_db()


        # Advance the generator until it reaches the yield statement.
        # The yielded value is the database session that get_db()
        # created. In this test, it should be your mock session.
        db = next(db_generator)


        # verify that the yielded session is exactly the mock object.
        # The "is" operator checks object identity, ensuring that
        # get_db() yielded the session returned by SessionLocal().
        assert db is mock_session

        # Verify that close() has not been called yet.
        # At this point, the generator is paused at yield.
        # The session must remain available while endpoint
        # is using it.
        mock_session.close.assert_not_called()

        # Advance the generator again to finish its execution.
        # this simulates FastAPI completing the dependency lifecycle
        # after the endpoint has finished processing the request.
        # The generator resumes after yield and executes the finally block
        # which calls db_close().
        try:
            next(db_generator)

        # A generator raises StopIteration when it has no more values
        # to yield. This is the expected result after cleanup finishes.
        except StopIteration:
            pass

        # Verify that close() was called exactly once.
        # This confirms that get_db() correctly releases the session
        # after the dependency lifecycle has completed.
        mock_session.close.assert_called_once()
