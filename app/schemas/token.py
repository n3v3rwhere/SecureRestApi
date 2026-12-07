# Import BaseModel to define a Pydantic response schema.
from pydantic import BaseModel


class Token(BaseModel):
    """
    Define the response structure returned after successful authentication.

    access_token:
        The signed JWT that the client uses to authenticate
        subsequent requests.

    token_type:
        the authentication scheme used by the token.
        OAuth2 bearer authentication uses the value "bearer".
    """

    access_token: str
    token_type: str
