import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy.orm import Session

from conftest import MakeClient
from goodfood.cli import main
from goodfood.config import Settings
from goodfood.db.engine import make_engine
from goodfood.db.migrate import ALEMBIC_DIR, alembic_config, upgrade_to_head
from goodfood.events import record


def test_the_server_creates_its_database_when_it_starts(make_client: MakeClient, tmp_path: Path) -> None:
    health = make_client().get("/healthz")
    assert (tmp_path / "data" / "goodfood.sqlite3").is_file()
    assert health.status_code == 200
    assert health.json()["database"] is True


def test_the_migrations_are_where_the_server_looks_for_them() -> None:
    assert (ALEMBIC_DIR / "env.py").is_file()


def test_the_tables_in_the_code_are_the_tables_the_migrations_build(settings: Settings) -> None:
    upgrade_to_head(settings.database_url)
    command.check(alembic_config(settings.database_url))  # raises when a migration is missing


def test_the_migrations_can_be_walked_back(settings: Settings) -> None:
    upgrade_to_head(settings.database_url)
    command.downgrade(alembic_config(settings.database_url), "base")
    upgrade_to_head(settings.database_url)


def test_sqlite_is_set_up_for_one_writer_and_many_readers(settings: Settings) -> None:
    engine = make_engine(settings.database_url)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == 5000
    engine.dispose()


def test_a_moment_is_stored_in_utc_and_comes_back_in_utc(db: Session) -> None:
    madrid = timezone(timedelta(hours=1))
    event = record(db, "acquired", "hand", food_id="egg", at=datetime(2026, 12, 29, 15, 0, tzinfo=madrid))
    db.commit()
    db.expire_all()
    assert db.get(type(event), event.id).at == datetime(2026, 12, 29, 14, 0, tzinfo=UTC)  # type: ignore[union-attr]


def test_printing_the_schema_leaves_the_data_directory_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GOODFOOD_DATA_DIR", str(tmp_path / "data"))
    assert main(["openapi"]) == 0
    assert "/api/v1/carta" in json.loads(capsys.readouterr().out)["paths"]
    assert not (tmp_path / "data").exists()
