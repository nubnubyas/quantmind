import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def checked_test_url(raw):
    from src.db.base import database_url
    url = database_url(raw)
    if (url.drivername != "postgresql+psycopg2"
            or url.host != "127.0.0.1" or url.query
            or url.database != "quantmind_test" or url.username != "quantmind_test"):
        raise ValueError("Require dedicated loopback quantmind_test database and role")
    return url


@pytest.fixture
def db_session():
    from sqlalchemy import MetaData
    from sqlalchemy.orm import Session
    from src.db.models import Base

    raw = os.environ.get("QUANTMIND_TEST_DATABASE_URL")
    if not raw:
        pytest.skip("No explicit disposable QUANTMIND_TEST_DATABASE_URL")
    url = checked_test_url(raw)
    engine = create_engine(url, connect_args={"connect_timeout": 3})
    try:
        with engine.connect() as conn:
            with conn.begin() as transaction:
                identity = conn.execute(text("SELECT current_database(), current_user")).one()
                if tuple(identity) != (url.database, url.username):
                    pytest.fail("Unexpected test database or role")
                conn.execute(text("SET LOCAL search_path TO pg_temp"))
                tables = MetaData()
                for model in Base.metadata.sorted_tables:
                    table = model.to_metadata(tables)
                    table._prefixes = ["TEMPORARY"]
                tables.create_all(conn, checkfirst=False)
                with Session(conn, join_transaction_mode="create_savepoint") as session:
                    yield session
                transaction.rollback()
    finally:
        engine.dispose()


def _qdrant_reachable() -> bool:
    """Check if Qdrant is reachable."""
    import socket

    host = os.environ.get("QDRANT_HOST", "localhost")
    port = int(os.environ.get("QDRANT_PORT", "6333"))
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


@pytest.fixture(scope="session")
def requires_qdrant():
    """Skip tests that need Qdrant if it's not running."""
    if not _qdrant_reachable():
        pytest.skip(
            "Qdrant not reachable. Start it with: "
            "docker compose -f docker-compose.yml up -d qdrant"
        )


@pytest.fixture(scope="session")
def requires_llm():
    """Skip tests that need a real LLM API key."""
    if not os.environ.get("DEEPSEEK_API_KEY"):
        pytest.skip("DEEPSEEK_API_KEY not set")
