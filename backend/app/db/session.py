
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, settings
from app.db.base import Base


def build_database_url(config: Settings) -> URL:
    """Build a PostgreSQL URL without string interpolation of credentials."""

    return URL.create(
        drivername="postgresql+psycopg",
        username=config.database_user,
        password=config.database_password.get_secret_value(),
        host=config.database_host,
        port=config.database_port,
        database=config.database_name,
    )


def create_database_engine(config: Settings) -> Engine:
    """Create an engine from centralized settings and configured pool limits."""

    return create_engine(
        build_database_url(config),
        pool_pre_ping=True,
        pool_size=config.database_pool_size,
        max_overflow=config.database_max_overflow,
        pool_timeout=config.database_pool_timeout_seconds,
        pool_recycle=config.database_pool_recycle_seconds,
    )


database_url = build_database_url(settings)
engine = create_database_engine(settings)


# Database session factory
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


# Database dependency for FastAPI endpoints
def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
