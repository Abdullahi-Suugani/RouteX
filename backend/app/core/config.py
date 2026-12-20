from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RouteX API"

    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "routex_db"
    database_user: str = "routex_user"
    database_password: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
