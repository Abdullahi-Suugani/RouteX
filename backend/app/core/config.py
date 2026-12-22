import ipaddress
import re
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _valid_hostname(hostname: str) -> bool:
    if not hostname or any(character.isspace() for character in hostname):
        return False

    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        pass

    try:
        ascii_hostname = hostname.rstrip(".").encode("idna").decode("ascii")
    except UnicodeError:
        return False

    if not ascii_hostname or len(ascii_hostname) > 253:
        return False

    labels = ascii_hostname.split(".")
    return all(
        1 <= len(label) <= 63
        and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?", label)
        for label in labels
    )


def _valid_redis_url(value: str) -> bool:
    if any(character.isspace() or ord(character) < 0x20 for character in value):
        return False
    if re.search(r"%(?![0-9A-Fa-f]{2})", value):
        return False

    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"redis", "rediss"}:
            return False
        if not parsed.netloc or parsed.fragment:
            return False

        hostname = parsed.hostname
        if hostname is None or not _valid_hostname(hostname):
            return False

        port = parsed.port
        if port == 0:
            return False

        if parsed.path and not re.fullmatch(r"/\d+", parsed.path):
            return False
    except ValueError:
        return False

    return True


class Settings(BaseSettings):
    app_name: str = "RouteX API"

    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "routex_db"
    database_user: str = "routex_user"
    database_password: SecretStr
    database_pool_size: int = Field(default=5, ge=1)
    database_max_overflow: int = Field(default=10, ge=0)
    database_pool_timeout_seconds: int = Field(default=30, ge=1)
    database_pool_recycle_seconds: int = Field(default=1800, ge=-1)

    celery_broker_url: SecretStr | None = None
    celery_result_backend: SecretStr | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("database_host", "database_name", "database_user", mode="before")
    @classmethod
    def validate_non_empty_database_settings(
        cls,
        value: object,
        info: ValidationInfo,
    ) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"{info.field_name.upper()} must not be empty.")
        return value

    @field_validator("database_pool_recycle_seconds")
    @classmethod
    def validate_database_pool_recycle_seconds(cls, value: int) -> int:
        if value == 0:
            raise ValueError(
                "DATABASE_POOL_RECYCLE_SECONDS must be -1 or a positive number."
            )
        return value

    @field_validator("database_password", mode="before")
    @classmethod
    def validate_database_password(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError("DATABASE_PASSWORD must be provided and must not be empty.")
        return value

    @field_validator("celery_broker_url", "celery_result_backend", mode="before")
    @classmethod
    def normalize_optional_secret(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    def require_celery_urls(self) -> tuple[str, str]:
        missing = []
        if self.celery_broker_url is None:
            missing.append("CELERY_BROKER_URL")
        if self.celery_result_backend is None:
            missing.append("CELERY_RESULT_BACKEND")
        if missing:
            raise ValueError(
                f"{', '.join(missing)} must be configured to start Celery."
            )

        broker_url = self.celery_broker_url.get_secret_value()
        result_backend = self.celery_result_backend.get_secret_value()
        if not _valid_redis_url(broker_url):
            raise ValueError(
                "CELERY_BROKER_URL must be a valid redis:// or rediss:// URL "
                "with a valid hostname."
            )
        if not _valid_redis_url(result_backend):
            raise ValueError(
                "CELERY_RESULT_BACKEND must be a valid redis:// or rediss:// URL "
                "with a valid hostname."
            )

        return broker_url, result_backend


settings = Settings()
