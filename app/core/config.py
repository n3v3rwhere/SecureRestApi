# BaseSettings is provided by pydantic-settings in Pydantic v2.
# SettingsConfigDict defines how environment configuration is loaded.
from pydantic_settings import BaseSettings, SettingsConfigDict


# Define the application settings
# BaseSettings reads environment variables and validates thier values
class Settings(BaseSettings):

    # Application configuration
    APP_NAME: str = "Secure REST API"
    DEBUG: bool = False

    # PostgreSQL connection configuration
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "secure_api"
    DB_USER: str = "secure_api_user"


    # No default value: the database password must be provided
    DB_PASSWORD: str

    # JWT (JSON Web Token) authentication configuration
    # SECRET_KEY is required because it will sign authentication tokens
    SECRET_KEY: str

    # HS256 is the JWT signing algorithm used to create and verify tokens
    ALGORITHM: str = "HS256"

    # Access tokens will expire after 30 minutes
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Configure how Pydantic loads settings from environment variables and .env files
    model_config = SettingsConfigDict(
        # Read configuration from .env file in the project directory
        env_file=".env",

        # Read the .env file with UTF-8 encoding
        env_file_encoding="utf-8",

        # Ignore additional environment variables that are not defined in this Settings class
        extra="ignore",
    )

# Create one settings object for the entire application
# other modules can import this object instead of loading .env again
settings = Settings()
