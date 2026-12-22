
from logging.config import fileConfig

from alembic import context

from app.db.session import engine
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _version_table_options() -> dict[str, str]:
    options = {}
    if "version_table" in config.attributes:
        options["version_table"] = config.attributes["version_table"]
    if "version_table_schema" in config.attributes:
        options["version_table_schema"] = config.attributes["version_table_schema"]
    return options


def run_migrations_offline() -> None:
    context.configure(
        url=engine.url.render_as_string(hide_password=True),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        **_version_table_options(),
    )

    with context.begin_transaction():
        context.run_migrations()


def _run_migrations_on_connection(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        **_version_table_options(),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run_migrations_on_connection(connection)
        return

    with engine.connect() as engine_connection:
        _run_migrations_on_connection(engine_connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
