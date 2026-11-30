from logging.config import fileConfig

from geoalchemy2 import alembic_helpers
from sqlalchemy import create_engine, pool, text

import app.models  # noqa: F401
from alembic import context
from app.config import settings
from app.database import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

POSTGIS_SYSTEM_TABLES = {
    "spatial_ref_sys",
    "geometry_columns",
    "geography_columns",
    "raster_columns",
    "raster_overviews",
    "topology",
    "layer",
}


def get_database_url() -> str:
    configured_url = config.get_main_option("sqlalchemy.url")
    return configured_url or settings.database_url


def make_include_object(excluded_tables: set[str]):
    def include_object(object_, name, type_, reflected, compare_to):
        if type_ == "table" and name in excluded_tables:
            return False
        if (
            type_ == "index"
            and getattr(object_, "table", None) is not None
            and object_.table.name in excluded_tables
        ):
            return False
        return alembic_helpers.include_object(object_, name, type_, reflected, compare_to)

    return include_object


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=make_include_object(POSTGIS_SYSTEM_TABLES),
        process_revision_directives=alembic_helpers.writer,
        render_item=alembic_helpers.render_item,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(
        get_database_url(),
        poolclass=pool.NullPool,
        connect_args={"prepare_threshold": None},
    )

    with connectable.connect() as connection:
        connection.execute(text("SET search_path TO public"))
        extension_tables = set(
            connection.execute(
                text(
                    "SELECT c.relname FROM pg_class c "
                    "JOIN pg_depend d ON d.objid = c.oid "
                    "WHERE d.deptype = 'e' AND c.relkind IN ('r', 'p', 'v', 'm')"
                )
            ).scalars()
        )
        connection.commit()

        excluded_tables = POSTGIS_SYSTEM_TABLES | extension_tables

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=make_include_object(excluded_tables),
            process_revision_directives=alembic_helpers.writer,
            render_item=alembic_helpers.render_item,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
