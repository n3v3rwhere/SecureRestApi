# Import pytest for test assertions and validation checks.
import pytest

# Import Pydantic's ValidationError to test invalid schema data.
from pydantic import ValidationError

# Import the token response schema.
from app.schemas.token import Token


def test_token_schema_with_valid_data():
    """
    Verify that a token response accepts valid access-token data.
    """


    token = Token(
        access_token="test.jwt.token",
        token_type="bearer",
    )

    assert token.access_token == "test.jwt.token"
    assert token.token_type == "bearer"


def test_token_schema_rejects_missing_access_token():
    """
    Verify that the access_token field is required.
    """

    with pytest.raises(ValidationError):
        Token(token_type="bearer")



def test_token_schema_rejects_missing_token_type():
    """
    Verify that the token_type field is required.
    """

    with pytest.raises(ValidationError):
        Token(access_token="test.jwt.token")
