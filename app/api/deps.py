# Import Annotated to declare reusable FastAPI dependency types.
from typing import Annotated

# Import FastAPI tools for dependency injection and HTTP authentication.
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

# Import SQLAlchemy Session fro database queries.
from sqlalchemy.orm import Session

# Import application database dependency.
from app.db.session import get_db

# Import the User ORM model.
from app.models.user import User

# Import the JWT decoding function.
from app.core.security import decode_access_token


# Define the OAuth2 bearer-token exttraction mechanism.
# Clients must provide an access token in the Authorization header:
# Authorization: Bearer <access_token>
# tokenUrl identifies the future login endpoint in the OpenAPI documentation.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    # Extract the bearer token from the HTTP Authorization header.
    token: Annotated[str, Depends(oauth2_scheme)],

    # Obtain the database session for this request.
    db: Annotated[Session, Depends(get_db)],

) -> User:
    """
    Authenticate the request and return the corresponding database user.

    The function:
    1. Decodes and validates the JWT.
    2. Extracts the user ID from the subject (sub) claim.
    3. Retrieves the user from PostgreSQL.
    4. Rejects invalid tokens and unknown users.

    Returns:
        User: The authenticated SQLAlchemy User instance.

    Raises:
        HTTPException: If the token is invalid or the user doesnt exists.
    """

    # Define a consistent HTTP 401 response for authentication failures.
    # The WWW-Authenticate header indicates that bearer authentication
    # is required.
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # Decode the JWT and verify its signature and expiration.
    payload = decode_access_token(token)

    # Reject tokens that failde validation.
    if payload is None:
        raise credentials_exception

    # Extract the subject claim, which contains the user's database ID.
    subject = payload.get("sub")

    # The subject must be a string containing a positive integer.
    # Reject missing, empty, non-numeric or non-positive identities.
    if not isinstance(subject, str) or not subject.isdecimal():
        raise credentials_exception

    # Convert the subject claim to an integer.
    # Reject excessively large numeric values instead of allowing
    # integer conversion errors to escape as HTTP 500 responses.
    try:
        user_id = int(subject)
    except ValueError:
        raise credentials_exception

    # User IDs must be positive integers.
    if user_id <= 0:
        raise credentials_exception

    # Retrieve the user from the database.
    # A valid JWT alone is insuffiicient: the account must still exisst.
    user = db.get(User, user_id)

    # Reject tokens belonging to user who no longer exist.
    if user is None:
        raise credentials_exception

    # Return the authenticated user to the protected endpoint.
    return user

# Define a reusable dependency type for protected API endpoints.
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*allowed_roles: str):
    """
    Create a dependency that restricts access to specific user roles.

    Args:
        *allowed_roles: Roles permitted to access the endpoint.

    Returns:
        A FastAPI dependency that validates the current uesr's role.

    Raises:
        HTTPException: If the user does not have an allowed role.
    """

    if not allowed_roles:
        raise ValueError("At least one allowed role must be specified")

    def role_checker(current_user: CurrentUser) -> User:
        """
        Verify that the authenticated user has an allowed role.
        """

        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )

        return current_user

    return role_checker
