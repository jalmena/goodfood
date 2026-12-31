"""Fixtures. Every test gets its own data directory, and so its own database."""

import uuid
from collections.abc import Callable, Iterator, Mapping
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from goodfood import account
from goodfood.app import create_app
from goodfood.beliefs import Belief
from goodfood.catalogue import Catalogue
from goodfood.config import Settings
from goodfood.db.engine import make_engine, make_session_factory
from goodfood.db.migrate import upgrade_to_head
from goodfood.db.types import utcnow
from goodfood.diners import Diner

MakeClient = Callable[..., TestClient]

#: The owner every test kitchen has, unless a test asks for one nobody has claimed.
OWNER = {"name": "Ana", "password": "una contraseña larga"}
#: The same home as the menu sees it: an owner who eats everything and a guest who eats no meat or fish.
HOST = Diner(id=uuid.UUID(int=1), kind="owner", name="Luz")
GUEST = Diner(id=uuid.UUID(int=2), kind="guest", name="Ana", diet="vegetarian")


class Clock:
    """A clock a test moves."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def believed(foods: Catalogue, stock: Mapping[str, Any], today: date) -> dict[str, Belief]:
    """Beliefs for food somebody has seen at home.

    A food maps to its amount, or to (amount, days left), or to (amount, days left, days since it came).
    Without days left, a food has its whole shelf life ahead of it.
    """
    beliefs = {}
    for food_id, said in stock.items():
        food = foods[food_id]
        if isinstance(said, tuple):
            amount, left = float(said[0]), said[1]
            since = said[2] if len(said) > 2 else None
        else:
            amount, left, since = float(said), food.keeps, None
        beliefs[food_id] = Belief(
            food_id=food_id,
            amount=amount,
            level="plenty",
            confidence=1.0,
            place=food.place,
            until=today + timedelta(days=left) if left is not None else None,
            days_left=left,
            since=today - timedelta(days=since) if since is not None else None,
            standing="seen",
        )
    return beliefs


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
