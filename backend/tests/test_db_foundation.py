import ast
from datetime import UTC
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import Settings
from app.db import session as database_session
from app.db.base import (
    NAMING_CONVENTION,
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)
from app.models import Base as ModelsBase

pytestmark = pytest.mark.unit


def test_base_metadata_is_shared_with_models_and_session() -> None:
    assert ModelsBase is Base
    assert database_session.Base is Base
    assert Base.metadata.naming_convention == NAMING_CONVENTION


def test_metadata_naming_convention_covers_all_constraint_types() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "foundation_parents",
        metadata,
        Column("id", Integer, primary_key=True),
    )
    children = Table(
        "foundation_children",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("parent_id", Integer),
        Column("code", String(30)),
        ForeignKeyConstraint(["parent_id"], ["foundation_parents.id"]),
        UniqueConstraint("code"),
        CheckConstraint("length(code) > 0", name="code_nonempty"),
    )
    index = Index(None, children.c.code)

    assert {constraint.name for constraint in metadata.tables["foundation_children"].constraints} == {
        "pk_foundation_children",
        "fk_foundation_children_parent_id_foundation_parents",
        "uq_foundation_children_code",
        "ck_foundation_children_code_nonempty",
    }
    assert index.name == "ix_foundation_children_code"
    assert metadata.tables["foundation_parents"].primary_key.name == "pk_foundation_parents"


class _ProbeBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class _FoundationProbe(UUIDPrimaryKeyMixin, TimestampMixin, _ProbeBase):
    __tablename__ = "foundation_probes"

    label: Mapped[str] = mapped_column(String(50))


def test_uuid_primary_key_uses_application_side_uuid4() -> None:
    primary_key = _FoundationProbe.__table__.c.id

    assert primary_key.primary_key
    assert primary_key.default is not None
    first_id = primary_key.default.arg(None)
    second_id = primary_key.default.arg(None)
    assert isinstance(first_id, UUID)
    assert first_id != second_id


def test_timestamps_are_timezone_aware_and_use_utc_defaults() -> None:
    table = _FoundationProbe.__table__
    now = utc_now()

    assert now.tzinfo is not None
    assert now.utcoffset() == UTC.utcoffset(now)
    for column_name in ("created_at", "updated_at"):
        column = table.c[column_name]
        assert column.type.timezone is True
        assert column.nullable is False
        assert column.default is not None
        generated = column.default.arg(None)
        assert generated.tzinfo is not None
        assert generated.utcoffset() == UTC.utcoffset(generated)

    assert table.c.updated_at.onupdate is not None
    updated = table.c.updated_at.onupdate.arg(None)
    assert updated.tzinfo is not None
    assert updated.utcoffset() == UTC.utcoffset(updated)


def test_database_settings_drive_url_and_pool_configuration() -> None:
    config = Settings(
        _env_file=None,
        database_host="db-test.internal",
        database_port=55432,
        database_name="routex_foundation_test",
        database_user="foundation_test_user",
        database_password="foundation-test-password",
        database_pool_size=3,
        database_max_overflow=2,
        database_pool_timeout_seconds=17,
        database_pool_recycle_seconds=900,
    )

    url = database_session.build_database_url(config)
    test_engine = database_session.create_database_engine(config)
    try:
        assert url.drivername == "postgresql+psycopg"
        assert url.host == config.database_host
        assert url.port == config.database_port
        assert url.database == config.database_name
        assert url.username == config.database_user
        assert "foundation-test-password" not in url.render_as_string(hide_password=True)

        pool = test_engine.pool
        assert pool.size() == config.database_pool_size
        assert pool._max_overflow == config.database_max_overflow
        assert pool._timeout == config.database_pool_timeout_seconds
        assert pool._recycle == config.database_pool_recycle_seconds
        assert pool._pre_ping is True
    finally:
        test_engine.dispose()


def test_database_pool_defaults_are_preserved() -> None:
    config = Settings(_env_file=None, database_password="isolated-test-password")

    assert config.database_pool_size == 5
    assert config.database_max_overflow == 10
    assert config.database_pool_timeout_seconds == 30
    assert config.database_pool_recycle_seconds == 1800


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        ("database_pool_size", 0),
        ("database_max_overflow", -1),
        ("database_pool_timeout_seconds", 0),
        ("database_pool_recycle_seconds", 0),
        ("database_pool_recycle_seconds", -2),
    ],
)
def test_invalid_database_pool_settings_are_rejected(
    field: str,
    invalid_value: int,
) -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_password="isolated-test-password",
            **{field: invalid_value},
        )


def test_get_db_creates_and_closes_session_without_committing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = MagicMock()
    session_factory = MagicMock(return_value=fake_session)
    monkeypatch.setattr(database_session, "SessionLocal", session_factory)

    dependency = database_session.get_db()
    assert next(dependency) is fake_session
    with pytest.raises(StopIteration):
        next(dependency)

    session_factory.assert_called_once_with()
    fake_session.close.assert_called_once_with()
    fake_session.commit.assert_not_called()
    fake_session.rollback.assert_not_called()


def test_get_db_rolls_back_exceptions_and_always_closes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = MagicMock()
    monkeypatch.setattr(database_session, "SessionLocal", lambda: fake_session)
    dependency = database_session.get_db()
    next(dependency)

    with pytest.raises(RuntimeError, match="request failed"):
        dependency.throw(RuntimeError("request failed"))

    fake_session.rollback.assert_called_once_with()
    fake_session.close.assert_called_once_with()
    fake_session.commit.assert_not_called()


def test_alembic_imports_the_shared_model_metadata() -> None:
    migration_env = Path(__file__).resolve().parents[1] / "migrations" / "env.py"
    tree = ast.parse(migration_env.read_text(encoding="utf-8"))

    imports_shared_base = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "app.models"
        and any(alias.name == "Base" for alias in node.names)
        for node in tree.body
    )
    assigns_shared_metadata = any(
        isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "target_metadata"
            for target in node.targets
        )
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "metadata"
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "Base"
        for node in tree.body
    )

    assert imports_shared_base
    assert assigns_shared_metadata
    assert ModelsBase.metadata is Base.metadata
