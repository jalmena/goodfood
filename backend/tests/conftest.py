"""Fixtures. Every test gets its own data directory, and so its own database."""

from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from goodfood import account
from goodfood.app import create_app
from goodfood.config import Settings
from goodfood.db.engine import make_engine, make_session_factory
from goodfood.db.migrate import upgrade_to_head
from goodfood.db.types import utcnow

MakeClient = Callable[..., TestClient]

#: The owner every test kitchen has, unless a test asks for one nobody has claimed.
OWNER = {"name": "Ana", "password": "una contraseña larga"}


@pytest.fixture(autouse=True)
def quick_passwords(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hash passwords with the least work argon2 allows. The real settings cost a quarter of a second each time."""
    monkeypatch.setattr(account, "_hasher", PasswordHasher(time_cost=1, memory_cost=8, parallelism=1))


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def make_client(tmp_path: Path) -> Iterator[MakeClient]:
    """Start a server with the given settings, and the given clock if any, and return a client for it.

    The client is signed in as the owner, as a browser in use would be, unless `signed_in` is false: then the
    server is as it starts, claimed by nobody.
    """
    started: list[TestClient] = []

    def make(clock: Callable[[], datetime] = utcnow, signed_in: bool = True, **overrides: object) -> TestClient:
        settings = Settings(data_dir=tmp_path / "data", **overrides)  # type: ignore[arg-type]
        client = TestClient(create_app(settings, clock), base_url="http://127.0.0.1:8080")
        client.__enter__()
        started.append(client)
        if signed_in:  # the first client of a test claims the kitchen; any later one signs in to it
            claimed = client.get("/api/v1/account").json()["claimed"]
            entered = client.post("/api/v1/account/session" if claimed else "/api/v1/account/claim", json=OWNER)
            assert entered.status_code == 200, entered.text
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
