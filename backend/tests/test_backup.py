"""Backups: written once a night, read back before they are kept, and good to restore from."""

import io
import json
import os
import sqlite3
import tarfile
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pyrage
import pytest
from fastapi.testclient import TestClient

from conftest import OWNER, Clock, MakeClient
from goodfood import app as app_module
from goodfood import backup, cli
from goodfood.app import create_app
from goodfood.backup import BackupError
from goodfood.config import Settings

MADRID = ZoneInfo("Europe/Madrid")
KEY = "una frase de paso larga"
#: The lightest scrypt the settings allow: a real one costs a second and 256 MiB each time.
FAST = 10
#: Five past three in the morning in Madrid, in winter.
NIGHT = datetime(2026, 12, 1, 2, 5, tzinfo=UTC)


@pytest.fixture
def clock() -> Clock:
    return Clock(datetime(2026, 12, 1, 13, 0, tzinfo=MADRID))


@pytest.fixture
def home(make_client: MakeClient, clock: Clock) -> TestClient:
    """A home that has something to lose: a pantry, and a dish cooked from it."""
    home = make_client(clock=clock, timezone="Europe/Madrid", backup_work_factor=FAST)
    seen = [{"food_id": food, "level": "plenty"} for food in ("macaroni", "canned-tuna", "fried-tomato", "onion")]
    assert home.post("/api/v1/pantry/review", json={"seen": seen}).status_code == 200
    assert home.post("/api/v1/dishes/macaroni-with-tuna-and-tomato/cooked", json={}).status_code == 200
    return home


def settings_of(home: TestClient) -> Settings:
    settings: Settings = home.app.state.settings  # type: ignore[attr-defined]
    return settings


def rows(database: Path, table: str = "events") -> int:
    connection = sqlite3.connect(database)
    try:
        return int(connection.execute(f"select count(*) from {table}").fetchone()[0])  # noqa: S608
    finally:
        connection.close()


def inside(archive: Path, key: str = KEY) -> dict[str, bytes]:
    """What an archive holds, opened with the reference implementation and not with ours."""
    with tarfile.open(fileobj=io.BytesIO(pyrage.passphrase.decrypt(archive.read_bytes(), key))) as tar:
        return {member.name: tar.extractfile(member).read() for member in tar if member.isfile()}  # type: ignore[union-attr]


# Writing one.


def test_a_backup_is_an_age_file_with_the_database_and_a_manifest(home: TestClient, tmp_path: Path) -> None:
    settings = settings_of(home)
    archive = backup.create(settings, KEY, now=NIGHT, work_factor=FAST)

    assert archive == settings.data_dir / "backups" / "goodfood-backup-20261201T020500Z.tar.age"
    assert archive.stat().st_mode & 0o777 == 0o640
    assert [path.name for path in archive.parent.iterdir()] == [archive.name]  # nothing half-written is left
    assert not list(settings.data_dir.glob(".backup-*"))

    held = inside(archive)
    assert list(held) == ["manifest.json", "goodfood.sqlite3"]
    manifest = json.loads(held["manifest.json"])
    assert manifest["format"] == "goodfood-backup/1" and manifest["created_at"] == "2026-12-01T02:05:00+00:00"
    copy = tmp_path / "copy.sqlite3"
    copy.write_bytes(held["goodfood.sqlite3"])
    live = rows(settings.data_dir / "goodfood.sqlite3")
    assert rows(copy) == live == manifest["rows"]["events"] and live > 4


def test_a_backup_is_read_back_before_it_is_given_its_name(home: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = settings_of(home)
    damaged = backup.Report(ok=False, problems=["database_integrity"])
    monkeypatch.setattr(backup, "read_back", lambda *args, **more: damaged)

    with pytest.raises(BackupError, match="database_integrity"):
        backup.create(settings, KEY, now=NIGHT, work_factor=FAST)
    assert not list((settings.data_dir / "backups").iterdir())  # no file anybody could take for a backup


def test_reading_back_says_what_is_wrong_with_an_archive(home: TestClient, tmp_path: Path) -> None:
    settings = settings_of(home)
    archive = backup.create(settings, KEY, now=NIGHT, work_factor=FAST)
    good = backup.read_back(archive, KEY)
    assert good.ok and good.problems == [] and good.rows["events"] == rows(settings.data_dir / "goodfood.sqlite3")

    assert backup.read_back(archive, "another key").problems == ["unreadable"]
    torn = tmp_path / archive.name
    torn.write_bytes(archive.read_bytes()[:-200])
    assert backup.read_back(torn, KEY).problems == ["unreadable"]
    assert backup.read_back(tmp_path / "nothing.tar.age", KEY).problems == ["unreadable"]


# Restoring one.


def test_a_backup_restores_into_an_empty_home_and_its_owner_signs_in(home: TestClient, tmp_path: Path) -> None:
    settings = settings_of(home)
    archive = backup.create(settings, KEY, now=NIGHT, work_factor=FAST)
    pantry = home.get("/api/v1/pantry").json()

    elsewhere = tmp_path / "another machine"
    manifest = backup.restore(archive, KEY, elsewhere)
    assert manifest["created_at"] == "2026-12-01T02:05:00+00:00"

    restored = Settings(data_dir=elsewhere, timezone="Europe/Madrid")
    with TestClient(create_app(restored, home.app.state.clock), base_url="http://127.0.0.1:8080") as again:  # type: ignore[attr-defined]
        assert again.post("/api/v1/account/session", json=OWNER).status_code == 200
        assert again.get("/api/v1/pantry").json() == pantry
        assert len(again.get("/api/v1/week").json()["meals"]) == 1


def test_restoring_refuses_a_home_that_is_lived_in_and_a_key_that_is_not_the_one(
    home: TestClient, tmp_path: Path
) -> None:
    settings = settings_of(home)
    archive = backup.create(settings, KEY, now=NIGHT, work_factor=FAST)
    before = rows(settings.data_dir / "goodfood.sqlite3")
    home.post("/api/v1/dishes/macaroni-with-tuna-and-tomato/cooked", json={})  # something happened since

    with pytest.raises(BackupError, match="already"):
        backup.restore(archive, KEY, settings.data_dir)
    with pytest.raises(BackupError, match="read"):
        backup.restore(archive, "another key", tmp_path / "empty")
    assert not (tmp_path / "empty" / "goodfood.sqlite3").exists()

    home.app.state.engine.dispose()  # type: ignore[attr-defined]
    backup.restore(archive, KEY, settings.data_dir, force=True)
    assert rows(settings.data_dir / "goodfood.sqlite3") == before  # as it was that night, with nothing of later
    assert not (settings.data_dir / "goodfood.sqlite3-wal").exists()


# Every night, and not twice.


def test_the_night_s_backup_is_due_after_the_hour_and_once_a_day(home: TestClient) -> None:
    settings = settings_of(home)
    assert not backup.due(settings, datetime(2026, 12, 1, 2, 59, tzinfo=MADRID))
    assert backup.due(settings, datetime(2026, 12, 1, 3, 0, tzinfo=MADRID))
    assert backup.due(settings, datetime(2026, 12, 1, 10, 0, tzinfo=MADRID))  # the server was off at three

    made = backup.nightly(settings, datetime(2026, 12, 1, 3, 5, tzinfo=MADRID))
    assert made is not None and made.name == "goodfood-backup-20261201T020500Z.tar.age"
    assert backup.nightly(settings, datetime(2026, 12, 1, 3, 20, tzinfo=MADRID)) is None
    assert not backup.due(settings, datetime(2026, 12, 1, 23, 59, tzinfo=MADRID))
    assert not backup.due(settings, datetime(2026, 12, 2, 1, 0, tzinfo=MADRID))
    assert backup.due(settings, datetime(2026, 12, 2, 3, 0, tzinfo=MADRID))


def test_a_month_of_days_and_a_year_of_months_are_kept(tmp_path: Path) -> None:
    now = datetime(2026, 12, 1, 4, 0, tzinfo=UTC)
    for days_ago in range(400):
        when = now - timedelta(days=days_ago, hours=1)
        (tmp_path / when.strftime(backup.NAME_FORMAT)).touch()
    twice_today = tmp_path / (now - timedelta(hours=3)).strftime(backup.NAME_FORMAT)
    twice_today.touch()
    (tmp_path / "before-0.10.1").mkdir()  # what somebody else keeps in the folder is left alone
    (tmp_path / "notes.txt").touch()

    removed = backup.prune(tmp_path, now=now)
    kept = sorted(path.name for path in tmp_path.glob("goodfood-backup-*.tar.age"))
    assert twice_today in removed and len(kept) + len(removed) == 401
    assert kept[-1] == "goodfood-backup-20261201T030000Z.tar.age"  # the newest of today
    assert "goodfood-backup-20261102T030000Z.tar.age" in kept  # thirty days, today among them
    assert "goodfood-backup-20261101T030000Z.tar.age" not in kept
    assert "goodfood-backup-20261031T030000Z.tar.age" in kept  # the last of October, for its month
    assert "goodfood-backup-20261030T030000Z.tar.age" not in kept
    assert "goodfood-backup-20260131T030000Z.tar.age" in kept  # twelve months, this one among them
    assert "goodfood-backup-20251231T030000Z.tar.age" not in kept
    assert len(kept) == 30 + 10  # thirty days, and the last one of each of the ten months before them
    assert (tmp_path / "before-0.10.1").is_dir() and (tmp_path / "notes.txt").exists()


def test_what_a_backup_that_died_left_behind_is_cleared(home: TestClient) -> None:
    settings = settings_of(home)
    folder = settings.data_dir / "backups"
    folder.mkdir()
    now = datetime(2026, 12, 3, 4, 0, tzinfo=UTC)
    old, fresh = now - timedelta(days=2), now - timedelta(minutes=5)
    leftovers = {
        folder / "goodfood-backup-20261201T020500Z.tar.age.partial": old,
        folder / "goodfood-backup-20261203T035500Z.tar.age.partial": fresh,
        settings.data_dir / ".backup-died": old,
        settings.data_dir / ".backup-running": fresh,
    }
    for path, when in leftovers.items():
        if path.suffix == ".partial":
            path.touch()
        else:
            path.mkdir()
            (path / "goodfood.sqlite3").touch()
        os.utime(path, (when.timestamp(), when.timestamp()))

    backup.tidy(settings, now)
    assert [path.name for path in leftovers if path.exists()] == [
        "goodfood-backup-20261203T035500Z.tar.age.partial",
        ".backup-running",
    ]


# The key.


def test_goodfood_makes_a_key_of_its_own_once_and_keeps_it_to_itself(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True)
    key = backup.key(settings)
    kept = settings.data_dir / "backup.key"
    assert len(key) >= 40 and kept.read_text().strip() == key
    assert kept.stat().st_mode & 0o777 == 0o600
    assert backup.key(settings) == key  # the same one every night
    assert backup.whose_key(settings) == "own"


def test_the_operator_s_passphrase_comes_first(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", backup_passphrase=KEY)
    assert backup.key(settings) == KEY and backup.whose_key(settings) == "passphrase"
    assert not (tmp_path / "data" / "backup.key").exists()


# By itself.


def wait_for(happened: Callable[[], bool], seconds: float = 10) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if happened():
            return True
        time.sleep(0.02)
    return False


def test_the_server_writes_the_night_s_backup_by_itself(
    make_client: MakeClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(app_module, "FIRST_LOOK", 0.02)
    half_past_three = Clock(datetime(2026, 12, 1, 3, 30, tzinfo=MADRID))
    home = make_client(clock=half_past_three, timezone="Europe/Madrid", backup_work_factor=FAST)
    kept = settings_of(home).data_dir / "backups"

    assert wait_for(lambda: bool(list(kept.glob("goodfood-backup-*.tar.age"))))
    assert [path.name for path in kept.iterdir()] == ["goodfood-backup-20261201T023000Z.tar.age"]
    assert home.get("/healthz").json()["backup"] == "ok"


def test_a_night_that_fails_is_said_and_tried_again(make_client: MakeClient, monkeypatch: pytest.MonkeyPatch) -> None:
    tries: list[datetime] = []

    def no_room(settings: Settings, now: datetime) -> None:
        tries.append(now)
        raise OSError("no space left on device")

    monkeypatch.setattr(app_module, "FIRST_LOOK", 0.02)
    monkeypatch.setattr(app_module, "LOOK_EVERY", 0.02)
    monkeypatch.setattr(backup, "nightly", no_room)
    home = make_client(timezone="Europe/Madrid")

    assert wait_for(lambda: len(tries) >= 2)
    health = home.get("/healthz")
    assert (health.status_code, health.json()["backup"]) == (200, "late")  # the server is well, and says what is not
    assert home.get("/api/v1/backups").json()["late"] is True


# Saying how they are.


def test_the_server_says_how_its_backups_are(home: TestClient, clock: Clock) -> None:
    settings = settings_of(home)
    assert home.get("/healthz").json()["backup"] == "none"
    told = home.get("/api/v1/backups").json()
    assert told == {"on": True, "latest": None, "count": 0, "late": False, "key": "own", "hour": 3}

    clock.now = datetime(2026, 12, 2, 9, 0, tzinfo=MADRID)
    backup.nightly(settings, datetime(2026, 12, 2, 3, 5, tzinfo=MADRID))
    assert home.get("/healthz").json()["backup"] == "ok"
    told = home.get("/api/v1/backups").json()
    assert (told["count"], told["late"]) == (1, False)
    assert told["latest"]["at"] == "2026-12-02T02:05:00Z" and told["latest"]["bytes"] > 1000

    clock.now = datetime(2026, 12, 4, 9, 0, tzinfo=MADRID)  # two nights went by with nothing written
    assert home.get("/healthz").json()["backup"] == "late"
    assert home.get("/healthz").status_code == 200  # the server itself is well: it answers, and says so
    assert home.get("/api/v1/backups").json()["late"] is True


def test_how_the_backups_are_is_the_owner_s_alone_and_a_server_may_turn_them_off(make_client: MakeClient) -> None:
    off = make_client(backups=False)
    assert off.get("/healthz").json()["backup"] == "off"
    assert off.get("/api/v1/backups").json()["on"] is False

    stranger = make_client(signed_in=False)
    assert stranger.get("/api/v1/backups").status_code == 401


# By hand.


def test_the_command_line_backs_up_reads_back_and_restores(
    home: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = settings_of(home)
    monkeypatch.setenv("GOODFOOD_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("GOODFOOD_BACKUP_WORK_FACTOR", str(FAST))

    assert cli.main(["backup"]) == 0
    archive = next((settings.data_dir / "backups").glob("goodfood-backup-*.tar.age"))
    assert archive.name in capsys.readouterr().out

    assert cli.main(["verify"]) == 0
    assert "would restore" in capsys.readouterr().out
    archive.write_bytes(archive.read_bytes()[:-50])
    assert cli.main(["verify"]) == 1
    assert "would not restore" in capsys.readouterr().out

    assert cli.main(["backup"]) == 0  # a good one again, to restore somewhere else with the key it was made with
    newest = max((settings.data_dir / "backups").glob("goodfood-backup-*.tar.age"))
    elsewhere = tmp_path / "another machine"
    monkeypatch.setenv("GOODFOOD_DATA_DIR", str(elsewhere))
    capsys.readouterr()
    key_file = settings.data_dir / "backup.key"
    assert cli.main(["restore", str(newest), "--passphrase-file", str(key_file)]) == 0
    assert "Restored" in capsys.readouterr().out
    assert rows(elsewhere / "goodfood.sqlite3") == rows(settings.data_dir / "goodfood.sqlite3")
    # The key that opened it is the key this home goes on with, so the copy its owner holds still opens tomorrow's.
    assert (elsewhere / "backup.key").read_text() == key_file.read_text()
    assert cli.main(["restore", str(newest), "--passphrase-file", str(key_file)]) == 1  # it is lived in now
