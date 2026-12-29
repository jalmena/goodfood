"""Fixtures. Every test gets its own data directory, and so its own database."""

from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from goodfood.app import create_app
from goodfood.config import Settings
from goodfood.db.engine import make_engine, make_session_factory
from goodfood.db.migrate import upgrade_to_head
from goodfood.db.types import utcnow

MakeClient = Callable[..., TestClient]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def make_client(tmp_path: Path) -> Iterator[MakeClient]:
    """Start a server with the given settings, and the given clock if any, and return a client for it."""
    started: list[TestClient] = []

    def make(clock: Callable[[], datetime] = utcnow, **overrides: object) -> TestClient:
        settings = Settings(data_dir=tmp_path / "data", **overrides)  # type: ignore[arg-type]
        client = TestClient(create_app(settings, clock), base_url="http://127.0.0.1:8080")
        client.__enter__()
        started.append(client)
        return client

    yield make
    for client in started:
        client.__exit__(None, None, None)


@pytest.fixture
def db(settings: Settings) -> Iterator[Session]:
    """A session on a freshly migrated database."""
    upgrade_to_head(settings.database_url)
    engine = make_engine(settings.database_url)
    with make_session_factory(engine)() as session:
        yield session
    engine.dispose()
