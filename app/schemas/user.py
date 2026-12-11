# Import datetime to define type of the user's creation timestamp
from datetime import datetime

# BaseModel: Base class for all Pydantic schemas
# ConfigDict: Used to configure Pydantic model behavior
# EmailStr: Validates that the input is a correctly formatted email address
# Field: Defines additional validation rules for individual fields
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserBase(BaseModel):
    """
    Base schema containing fields shared by other user schemas.

    Using a shared schema avoids repeating common fields
    in multiple classes.
    """

    # EmailStr validates the email format automatically.
    # For example, "user@example.com" is valid, while "invalid-email" is not
    email: EmailStr

    # The user's full name is required during registration.
    full_name: str = Field(min_length=1, max_length=150)


class UserCreate(UserBase):
    """
    Schema used to validate incoming data when creating a new user.

    This schema is used for API requests, such as POST /users.
    It inherits the email field from UserBase.
    """

    # The password must contain at least 8 characters
    # and cannot exceed 128 characters.
    # This validates the password's length, but does not hash it.
    # Password hashing must be performed separately in the service layer
    # before storing the password in the database
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password_byte_length(cls, value: str) -> str:
        """
        Ensure the password does not exceed bcrypt's 72-byte limit.

        Character count and byte count are not always the same.
        For example, some Unicode characters use multiple bytes
        """

        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes")

        return value



class UserResponse(UserBase):
    """
    Schema used when returning user information to API clients.

    This schema controls which user fields are exposed in API responses.
    Sensitive information, especially passwords and password hashes,
    must never be included.
    """

    # Allows Pydantic to read values directly from object attributes.
    # This is useful when converting SQLAlchemy ORM objects into
    # Pydantic response objects
    model_config = ConfigDict(from_attributes=True)

    # Unique identifier assigned to the user by the database.
    id: int

    # User role, such as "member" or "admin"
    # This field is returned to the client but should be controlled
    # by the server rather than accepted directly during registration.
    role: str

    # Date and time when the user account was created.
    # datetime ensures the value is represented as a date-time object.
    created_at: datetime
