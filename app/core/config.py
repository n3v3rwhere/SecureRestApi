# Import Literal to restrict configuration values to specific options.
from typing import Literal

# Field provides validation constraints for configuration values.
from pydantic import Field

# BaseSettings loads and validates configuration from environment variables
# and .env files. SettingsConfigDict configures that behavior.
from pydantic_settings import BaseSettings, SettingsConfigDict


# Define the application's configuration settings.
# Pydantic automatically reads environment variables and validates their values.
class Settings(BaseSettings):

    # Application configuration
    APP_NAME: str = "Secure REST API"
    # Enable or disable FastAPI debug mode.
    # Keep this False in production to avoid exposing internal error details.
    DEBUG: bool = False

    # PostgreSQL connection configuration
    DB_HOST: str = "localhost"
    DB_PORT: int = Field(default=5432, ge=1, le=65535)
    DB_NAME: str = "secure_api"
    DB_USER: str = "secure_api_user"


    # Database password must be supplied through an environment variable
    # or .env file. No default password is provided.
    DB_PASSWORD: str

    # JWT (JSON Web Token) signing secret.
    # A minimum of 32 characters is required to reduce the risk of
    # using a weak or accidentally empty signing secret.
    # Keep this value private and never commit it to Git.
    SECRET_KEY: str = Field(min_length=32)

    # JWT signing algorithm.
    # Restricting this to HS256 ensures that the application uses
    # only the explicitly supported signing algorithm.
    ALGORITHM: Literal["HS256"] = "HS256"

    # Access-token lifetime in minutes.
    # The default lifetime is 30 minutes.
    # gt=0 ensures that zero or negative expiration values are rejected.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        gt=0,
    )

    # Configure how Pydantic loads application settings.
    model_config = SettingsConfigDict(
        # Load configuration from .env file in the project root.
        env_file=".env",

        # Read the .env file with UTF-8 encoding.
        env_file_encoding="utf-8",

        # Ignore additional environment variables that are not defined in this Settings class.
        extra="ignore",
    )

# Create one settings instance for the entire application.
# Other modules can import this object instead of loading configuration again.
settings = Settings()
