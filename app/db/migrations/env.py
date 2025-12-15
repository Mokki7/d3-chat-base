from __future__ import annotations

import sys
import asyncio
from pathlib import Path
from logging.config import fileConfig
from typing import Optional

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url, URL

import psycopg

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings
from app.db.base import Base
from app.models import user, chat

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

x_args = context.get_x_argument(as_dictionary=True)
if "db_url" in x_args and x_args["db_url"]:
    DATABASE_URL_STR = x_args["db_url"]
else:
    DATABASE_URL_STR = settings.DATABASE_URL or ""

if DATABASE_URL_STR:
    config.set_main_option("sqlalchemy.url", DATABASE_URL_STR)


def _ensure_pg_url(url_str: str) -> URL:
    u = make_url(url_str)
    if u.get_backend_name() == "postgresql" and u.drivername != "postgresql+psycopg":
        u = URL.create(
            drivername="postgresql+psycopg",
            username=u.username,
            password=u.password,
            host=u.host,
            port=u.port,
            database=u.database,
            query=u.query,
        )
    return u


def _sync_url_for_offline(url_str: str) -> str:
    return (
        url_str.replace("+asyncpg", "")
               .replace("+aiosqlite", "")
               .replace("+psycopg", "")
    )


def _build_psycopg_creator(u: URL):
    if u.get_backend_name() != "postgresql":
        raise RuntimeError("Only PostgreSQL is supported in this migrations setup.")

    host = u.host or "127.0.0.1"
    port = int(u.port or 5432)
    dbname = u.database
    user = u.username
    password: Optional[str] = u.password

    def _creator():
        return psycopg.connect(
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
        )

    return _creator



def run_migrations_offline() -> None:
    url_str = _sync_url_for_offline(DATABASE_URL_STR)

    context.configure(
        url=url_str,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    url_str = DATABASE_URL_STR or ""
    if not url_str:
        raise RuntimeError("DATABASE_URL is empty. Provide it via settings or -x db_url=...")

    if url_str.startswith("postgresql"):
        u = _ensure_pg_url(url_str)
        creator = _build_psycopg_creator(u)
        engine = create_engine(
            "postgresql+psycopg://",
            future=True,
            creator=creator,
            pool_pre_ping=True,
        )

        try:
            with engine.connect() as connection:
                context.configure(
                    connection=connection,
                    target_metadata=target_metadata,
                    compare_type=True,
                    compare_server_default=True,
                )
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            engine.dispose()
        return

    sync_url = _sync_url_for_offline(url_str)
    engine = create_engine(sync_url, future=True)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


def run() -> None:
    if context.is_offline_mode():
        run_migrations_offline()
    else:
        asyncio.run(run_migrations_online())


run()
