from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    UniqueConstraint,
    inspect,
    select,
    text,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.schema import CreateSchema

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db import session as database_session
from tests.postgres_support import (
    DatabaseIdentity,
    TEST_DATABASE_NAME,
    TEST_DATABASE_USER,
    verify_test_database_identity,
)

pytestmark = [pytest.mark.integration, pytest.mark.postgresql]


class IntegrationBase(DeclarativeBase):
    metadata = MetaData(naming_convention=Base.metadata.naming_convention)


class IntegrationParent(UUIDPrimaryKeyMixin, IntegrationBase):
    __tablename__ = "phase_635_test_parents"
    __table_args__ = {"prefixes": ["TEMPORARY"]}


class IntegrationRecord(UUIDPrimaryKeyMixin, TimestampMixin, IntegrationBase):
    __tablename__ = "phase_635_test_records"
    __table_args__ = (
        UniqueConstraint("tracking_code"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index(None, "state"),
        {"prefixes": ["TEMPORARY"]},
    )

    parent_id: Mapped[UUID] = mapped_column(
        ForeignKey("phase_635_test_parents.id"),
        nullable=False,
    )
    tracking_code: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)


@pytest.fixture
def temporary_test_tables(postgres_connection):
    IntegrationBase.metadata.create_all(postgres_connection, checkfirst=False)
    yield IntegrationParent, IntegrationRecord


def test_postgresql_identity_connectivity_and_engine_initialization(
    postgres_engine,
    postgres_connection,
    test_database_url,
) -> None:
    identity = verify_test_database_identity(postgres_connection, test_database_url)

    assert isinstance(identity, DatabaseIdentity)
    assert identity.database == TEST_DATABASE_NAME
    assert identity.username == TEST_DATABASE_USER
    assert identity.server_address is not None
    assert identity.server_port == 5432
    assert identity.server_version // 10000 == 18
    assert postgres_engine.url.drivername == "postgresql+psycopg"
    assert postgres_connection.scalar(text("SELECT 1")) == 1


def test_connection_acquisition_and_release(postgres_engine) -> None:
    with postgres_engine.connect() as connection:
        verify_test_database_identity(connection, postgres_engine.url)
        assert not connection.closed
        assert connection.scalar(text("SELECT 1")) == 1

    assert connection.closed


def test_real_session_is_created_and_closed(
    monkeypatch: pytest.MonkeyPatch,
    postgres_connection,
) -> None:
    created_sessions = []

    def create_test_session():
        from sqlalchemy.orm import Session

        session = Session(
            bind=postgres_connection,
            join_transaction_mode="create_savepoint",
        )
        created_sessions.append(session)
        return session

    monkeypatch.setattr(database_session, "SessionLocal", create_test_session)
    dependency = database_session.get_db()
    session = next(dependency)
    assert session.scalar(text("SELECT 1")) == 1

    with pytest.raises(StopIteration):
        next(dependency)

    assert created_sessions == [session]
    assert not session.in_transaction()


def test_get_db_exception_rolls_back_postgresql_work(
    monkeypatch: pytest.MonkeyPatch,
    postgres_connection,
    temporary_test_tables,
) -> None:
    parent_model, record_model = temporary_test_tables
    parent = parent_model()

    def create_test_session():
        from sqlalchemy.orm import Session

        return Session(
            bind=postgres_connection,
            join_transaction_mode="create_savepoint",
        )

    monkeypatch.setattr(database_session, "SessionLocal", create_test_session)
    dependency = database_session.get_db()
    session = next(dependency)
    session.add(parent)
    session.flush()
    record_id = uuid4()
    session.add(
        record_model(
            id=record_id,
            parent_id=parent.id,
            tracking_code="rollback-check",
            quantity=1,
            state="pending",
        )
    )
    session.flush()

    with pytest.raises(RuntimeError, match="integration rollback probe"):
        dependency.throw(RuntimeError("integration rollback probe"))

    assert postgres_connection.scalar(
        select(record_model.id).where(record_model.id == record_id)
    ) is None
    assert not session.in_transaction()


def test_explicit_session_commit_persists_until_outer_test_rollback(
    postgres_connection,
    postgres_session,
    temporary_test_tables,
) -> None:
    parent_model, record_model = temporary_test_tables
    parent = parent_model()
    postgres_session.add(parent)
    postgres_session.flush()
    record = record_model(
        parent_id=parent.id,
        tracking_code="commit-check",
        quantity=2,
        state="accepted",
    )
    postgres_session.add(record)
    postgres_session.commit()

    assert postgres_connection.scalar(
        select(record_model.tracking_code).where(record_model.id == record.id)
    ) == "commit-check"


def test_explicit_session_rollback_discards_postgresql_work(
    postgres_connection,
    postgres_session,
    temporary_test_tables,
) -> None:
    parent_model, _ = temporary_test_tables
    parent = parent_model()
    postgres_session.add(parent)
    postgres_session.flush()
    parent_id = parent.id
    postgres_session.rollback()

    assert postgres_connection.scalar(
        select(parent_model.id).where(parent_model.id == parent_id)
    ) is None


def test_uuid_and_utc_timestamps_persist_and_update(
    postgres_connection,
    postgres_session,
    temporary_test_tables,
) -> None:
    parent_model, record_model = temporary_test_tables
    parent = parent_model()
    postgres_session.add(parent)
    postgres_session.flush()
    assert isinstance(parent.id, UUID)

    old_timestamp = datetime(2000, 1, 1, tzinfo=UTC)
    record = record_model(
        parent_id=parent.id,
        tracking_code="timestamp-check",
        quantity=1,
        state="created",
        created_at=old_timestamp,
        updated_at=old_timestamp,
    )
    postgres_session.add(record)
    postgres_session.commit()

    persisted = postgres_connection.execute(
        select(record_model.id, record_model.created_at, record_model.updated_at)
        .where(record_model.id == record.id)
    ).one()
    assert persisted.id == record.id
    assert isinstance(persisted.id, UUID)
    assert persisted.created_at.tzinfo is not None
    assert persisted.updated_at.tzinfo is not None
    assert persisted.created_at.astimezone(UTC) == old_timestamp
    assert persisted.updated_at.astimezone(UTC) == old_timestamp

    postgres_session.execute(
        update(record_model)
        .where(record_model.id == record.id)
        .values(state="updated")
    )
    postgres_session.commit()
    updated_timestamp = postgres_connection.scalar(
        select(record_model.updated_at).where(record_model.id == record.id)
    )

    assert updated_timestamp.tzinfo is not None
    assert updated_timestamp.astimezone(UTC) > old_timestamp


def test_primary_key_constraint_is_enforced(
    postgres_session,
    temporary_test_tables,
) -> None:
    parent_model, _ = temporary_test_tables
    identifier = uuid4()
    postgres_session.add(parent_model(id=identifier))
    postgres_session.flush()

    with pytest.raises(IntegrityError):
        postgres_session.add(parent_model(id=identifier))
        postgres_session.flush()

    postgres_session.rollback()


def test_unique_constraint_is_enforced(
    postgres_session,
    temporary_test_tables,
) -> None:
    parent_model, record_model = temporary_test_tables
    parent = parent_model()
    postgres_session.add(parent)
    postgres_session.flush()
    postgres_session.add(
        record_model(
            parent_id=parent.id,
            tracking_code="unique-check",
            quantity=1,
            state="first",
        )
    )
    postgres_session.flush()

    with pytest.raises(IntegrityError):
        postgres_session.add(
            record_model(
                parent_id=parent.id,
                tracking_code="unique-check",
                quantity=1,
                state="duplicate",
            )
        )
        postgres_session.flush()

    postgres_session.rollback()


def test_foreign_key_constraint_is_enforced(
    postgres_session,
    temporary_test_tables,
) -> None:
    _, record_model = temporary_test_tables

    with pytest.raises(IntegrityError):
        postgres_session.add(
            record_model(
                parent_id=uuid4(),
                tracking_code="missing-parent",
                quantity=1,
                state="invalid",
            )
        )
        postgres_session.flush()

    postgres_session.rollback()


def test_check_constraint_is_enforced(
    postgres_session,
    temporary_test_tables,
) -> None:
    parent_model, record_model = temporary_test_tables
    parent = parent_model()
    postgres_session.add(parent)
    postgres_session.flush()

    with pytest.raises(IntegrityError):
        postgres_session.add(
            record_model(
                parent_id=parent.id,
                tracking_code="invalid-quantity",
                quantity=0,
                state="invalid",
            )
        )
        postgres_session.flush()

    postgres_session.rollback()


def test_index_is_created_with_shared_naming_convention(
    postgres_connection,
    temporary_test_tables,
) -> None:
    _, record_model = temporary_test_tables
    temporary_schema = postgres_connection.scalar(
        text(
            "SELECT nspname FROM pg_namespace "
            "WHERE oid = pg_my_temp_schema()"
        )
    )
    indexes = inspect(postgres_connection).get_indexes(
        record_model.__tablename__,
        schema=temporary_schema,
    )

    assert "ix_phase_635_test_records_state" in {
        index["name"] for index in indexes
    }


def test_alembic_upgrade_tracking_and_downgrade_are_transactional(
    postgres_connection,
    test_database_url,
) -> None:
    identity_before = verify_test_database_identity(
        postgres_connection,
        test_database_url,
    )
    assert identity_before.database == TEST_DATABASE_NAME
    assert identity_before.username == TEST_DATABASE_USER

    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    assert Path(config.get_main_option("script_location")).is_dir()

    revision = "route635_temp"
    migration_table = "phase_635_test_migration"
    version_table = "alembic_version_phase635"
    version_schema = f"routex_635_{uuid4().hex[:16]}"
    migration_source = f'''"""Temporary migration used by the Phase 6.3.5 test."""
from alembic import op
import sqlalchemy as sa

revision = "{revision}"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "{migration_table}",
        sa.Column("id", sa.Integer(), primary_key=True),
        prefixes=["TEMPORARY"],
    )

def downgrade():
    op.drop_table("{migration_table}")
'''

    with TemporaryDirectory(prefix="routex-phase-635-migrations-") as temp_dir:
        version_dir = Path(temp_dir) / "versions"
        version_dir.mkdir()
        (version_dir / f"{revision}_temporary_probe.py").write_text(
            migration_source,
            encoding="utf-8",
        )
        assert not inspect(postgres_connection).has_schema(version_schema)
        postgres_connection.execute(CreateSchema(version_schema))
        assert inspect(postgres_connection).has_schema(version_schema)

        config.set_main_option("version_locations", str(version_dir))
        config.attributes["connection"] = postgres_connection
        config.attributes["version_table"] = version_table
        config.attributes["version_table_schema"] = version_schema

        command.upgrade(config, "head")

        assert postgres_connection.scalar(
            text(f'SELECT version_num FROM "{version_schema}".{version_table}')
        ) == revision
        assert postgres_connection.scalar(
            text(f"SELECT to_regclass('pg_temp.{migration_table}')")
        ) is not None
        assert postgres_connection.scalar(
            text(
                "SELECT relpersistence FROM pg_class "
                f"WHERE oid = to_regclass('pg_temp.{migration_table}')"
            )
        ) == "t"

        command.downgrade(config, "base")

        assert postgres_connection.scalar(
            text(f"SELECT to_regclass('pg_temp.{migration_table}')")
        ) is None
        assert postgres_connection.scalar(
            text(f'SELECT count(*) FROM "{version_schema}".{version_table}')
        ) == 0

        # The outer test transaction owns this new schema and its version table.
        # Roll it back instead of issuing DROP against any database object.
        postgres_connection.rollback()
        assert postgres_connection.scalar(
            text("SELECT to_regnamespace(:schema_name)"),
            {"schema_name": version_schema},
        ) is None
        assert postgres_connection.scalar(
            text(f"SELECT to_regclass('pg_temp.{migration_table}')")
        ) is None

        identity_after = verify_test_database_identity(
            postgres_connection,
            test_database_url,
        )
        assert identity_after == identity_before
