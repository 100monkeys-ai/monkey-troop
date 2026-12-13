"""The coordinator's PostgreSQL driver is psycopg2, whatever form DATABASE_URL takes.

SQLAlchemy 2.1 resolves a bare ``postgresql://`` to psycopg 3, which is not installed. These
tests use the real SQLAlchemy (test_database.py mocks it), and ``create_engine`` does not connect,
so no database is needed: the driver is read off the engine's dialect.
"""

import pytest
from sqlalchemy import create_engine

from infrastructure.persistence.database import create_db_engine, normalize_database_url


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@localhost:5432/db",
        "postgres://u:p@localhost:5432/db",
        "postgresql+psycopg2://u:p@localhost:5432/db",
        "postgresql://u:p@localhost:5432/db?sslmode=require",
    ],
)
def test_engine_driver_is_psycopg2(url):
    engine = create_db_engine(url)
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg2"
    finally:
        engine.dispose()


def test_bare_url_keeps_everything_after_the_scheme():
    url = "postgresql://troop_admin:s3cr%40t@postgres:5432/troop_ledger?sslmode=require"
    assert normalize_database_url(url) == (
        "postgresql+psycopg2://troop_admin:s3cr%40t@postgres:5432/troop_ledger?sslmode=require"
    )


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://u:p@localhost/db",
        "postgresql+asyncpg://u:p@localhost/db",
        "sqlite:///:memory:",
        "mysql+pymysql://u:p@localhost/db",
    ],
)
def test_explicit_drivers_and_other_databases_are_left_alone(url):
    assert normalize_database_url(url) == url


def test_bare_url_without_normalization_would_not_be_psycopg2():
    """Guards the reason for the helper: on SQLAlchemy 2.1 the bare scheme is not psycopg2."""
    import sqlalchemy

    if sqlalchemy.__version__.startswith("2.0."):
        pytest.skip("SQLAlchemy 2.0 still defaults postgresql:// to psycopg2")
    with pytest.raises(ModuleNotFoundError, match="psycopg"):
        create_engine("postgresql://u:p@localhost/db")
