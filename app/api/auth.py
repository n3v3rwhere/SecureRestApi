# Import Annotated to declare reusable FastAPI dependency types.
from typing import Annotated

# Import FastAPI tools for routing, dependency injection and HTTP errors.
from fastapi import APIRouter, Depends, HTTPException, status

# Import OAuth2PasswordRequestForm to recieve login credentials
# as application/x-www-form-urlencoded form data.
from fastapi.security import OAuth2PasswordRequestForm

# Import SQLAlchemy tools for database queries and sessions.
from sqlalchemy import select
from sqlalchemy.orm import Session

# Import the database session dependency.
from app.db.session import get_db

# Import the User ORM model.
from app.models.user import User

# Import password verification and JWT creation functions.
from app.core.security import verify_password, create_access_token

# Import the token response schema.
from app.schemas.token import Token


# Create a router for authentication-related endpoints.
# The prefix means all routers in this router start with /auth.
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post("/login", response_model=Token)
def login(
    # Read the submitted username and password from OAuth2 from data.
    # The client will submit the user's email address in the username field.
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],

    # Obtain a database session for this request.
    db: Annotated[Session, Depends(get_db)],
) -> Token:
    """
    Authenticate a user and issue a JWT access token.

    The function:
        1. Looks up the user by email address.
        2. Verifies the submitted password against the stored password hash.
        3. Rejects invalid credentials with HTTP 401.
        4. Creates a JWT containing the user's ID as its subject.
        5. Returns the access token using the Token response schema.

        Args:
            form_data: OAuth2 form containing username and password.
            db: SQLAlchemy database session.

        Returns:
            Token: The signed JWT and its authentication type.

        Raises:
            HTTPException: If the email or password is invalid.
    """

    # Look up the user by email.
    # OAuth2PasswordRequestForm uses the field name "username",
    # so the client must submit the email address in that field.
    statement = select(User).where(User.email == form_data.username)
    user = db.scalar(statement)

    # Reject unknown users and incorrect passwords with the same response.
    # This returns the same error response for both failure scenarios.
    if user is None or not verify_password(
        form_data.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create a JWT containing the authenticated user's dtabase ID.
    # The subject claim is stored as a string, as expected by JWT standards.
    access_token = create_access_token(
        data={"sub": str(user.id)},
    )

    # Return the signed JWT using the standard bearer token response format.
    return Token(
        access_token=access_token,
        token_type="bearer",
    )
