from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

    app_name: str = "API Contract Mock Server"
    debug: bool = False

    database_url: str = "postgresql+psycopg2://postgres:postgres@db:5432/mock_server"

    secret_key: str = "change-me-in-production-please-change-this-key"
    access_token_expire_minutes: int = 60 * 24 * 7
    algorithm: str = "HS256"

    mock_base_path: str = "/mock"


settings = Settings()
