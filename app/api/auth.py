# Import Annotated to declare reusable FastAPI dependency types.
from typing import Annotated

# Import FastAPI tools for routing, dependency injection and HTTP errors.
from fastapi import APIRouter, Depends, HTTPException, status

# Import OAuth2PasswordRequestForm to receive login credentials
# as application/x-www-form-urlencoded form data.
from fastapi.security import OAuth2PasswordRequestForm

# Import SQLAlchemy tools for database queries and sessions.
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Import application dependencies, models, security functions and schemas.
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.api.deps import CurrentUser
from app.db.session import get_db
from app.models.user import User
from app.schemas.token import Token
from app.schemas.user import UserCreate, UserResponse


# Create a router for authentication-related endpoints.
# The prefix means all routers in this router start with /auth.
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    user_data: UserCreate,
    db: Annotated[Session, Depends(get_db)],
) -> UserResponse:
    """
    Register a new user.

    The function:
        1. Checks whether the email address is already registered.
        2. Hashes the submitted password.
        3. Creates and saves the new user.
        4. Handles duplicate-email conflict.
        5. Returns the user information without password data.
    """

    # Check whether the email address is already registered.
    statement = select(User).where(User.email == str(user_data.email))
    existing_user = db.scalar(statement)

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email address is already registered",
        )

    # Create a new user with a securely hashed password.
    new_user = User(
        email=str(user_data.email),
        full_name=user_data.full_name,
        hashed_password=hash_password(user_data.password),
    )

    # Add the user to the current database session.
    db.add(new_user)

    try:
        # Save the new user to the database.
        db.commit()

    except IntegrityError as exc:
        # Rollback the failed transaction.
        db.rollback()

        # Check whether the error was caused by a unique constraint violation.
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email address is already registered",
            ) from exc

        # Re-raise unexpected integrity errors instead of misreporting them.
        raise

    # Retrieve database-generated values such as ID and created_at.
    db.refresh(new_user)

    # Convert the ORM object into public response schema.
    return UserResponse.model_validate(new_user)


@router.post("/login", response_model=Token)
def login(
    # Read the submitted username and password from OAuth2 form data.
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

    # Use the real password hash for existing users.
    # Use a dummy hash for unknown users to reduce timing differences.
    password_hash = (
        user.hashed_password
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    # Always perform password verification, even if the user does not exist.
    password_valid = verify_password(
        form_data.password,
        password_hash,
    )

    if user is None or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Create a JWT containing the authenticated user's database ID.
    # The subject claim is stored as a string, as expected by JWT standards.
    access_token = create_access_token(
        data={"sub": str(user.id)},
    )

    # Return the signed JWT using the standard bearer token response format.
    return Token(
        access_token=access_token,
        token_type="bearer",
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: CurrentUser) -> UserResponse:
    """
    Return the authenticated user's profile.

    The CurrentUser dependency validates the JWT and retrieves
    the corresponding user from the database.
    """
    return UserResponse.model_validate(current_user)
