# Import sys to exit with non-zero status code when the connection fails
import sys

# Import text() to explicitly defclare a SQL statement
from sqlalchemy import text

# Import the SqLAlchemy engine configured in database.py
from app.db.database import engine


# Define a function that tests PostgreSQL database connectivity
def check_database_connection():

    # use try/except so sonnection errors are displayed clearly
    try:

        # Open a database connection
        with engine.connect() as connection:

            # Execute a read-only SQL query
            # It returns the authenticated user, current database and PostgreSQL server version
            result = connection.execute(
                text(
                    """
                    SELECT
                        CURRENT_USER,
                        CURRENT_DATABASE(),
                        VERSION()
                    """
                )
            )

            # Fetch the first row of the result
            row = result.fetchone()

            # Display the connection information
            print("Database connection successful!")

            # Column 0  contains the current_user
            print(f"User: {row[0]}")

            # Column 1 contains the current_database()
            print(f"Database: {row[1]}")

            # Column 2 contains the PostgreSQL server version
            print(f"PostgreSQL: {row[2]}")

    # Catch exeptions such as authentification failures,
    # connection refused or database configuration errors
    except Exception as error:

        # Display the error message
        print("Database connection failed!")

        # Display the error details for debugging
        print(f"Error: {error}")

        # Exit with status code 1 to indicate failure
        sys.exit(1)


# This condition ensures that the function runs only when
# this file is executed directly as a Python module
if __name__ == "__main__":

    # Start the database connection test
    check_database_connection()
