"""Backups: an encrypted copy of everything goodfood owns, written every night inside the data directory.

A backup is a tar archive inside an age file (age-encryption.org/v1, with a passphrase), so it opens without
goodfood: `age -d goodfood-backup-….tar.age | tar -t`. It holds a manifest, a consistent copy of the database
taken with SQLite's online backup, and the receipt images when there are any.

A backup that was never read back is a hope, not a backup. Every one is read back before it is given its
name: decrypted, its database opened and checked, its tables counted against the copy it was made from. A
file with the name of a backup has therefore been restored once already.

The key is the operator's passphrase when one is set, and otherwise a key goodfood makes the first time it
needs one and keeps in the data directory. Either way backups are never silently off. A copy of the backups
folder that leaves the machine cannot be read without the key, so the key has to be kept somewhere else too.
"""

import io
import json
import os
import secrets
import shutil
import sqlite3
import tarfile
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel

from goodfood import __version__
from goodfood.agecrypt import AgeError, AgeReader, AgeWriter
from goodfood.config import Settings

FORMAT = "goodfood-backup/1"
#: The name says when it was made, in UTC, so the names sort as the backups do.
NAME_FORMAT = "goodfood-backup-%Y%m%dT%H%M%SZ.tar.age"
DATABASE = "goodfood.sqlite3"
KEY_FILE = "backup.key"
#: The newest backup of each of this many days, and of each of this many months, is kept.
KEEP_DAILY = 30
KEEP_MONTHLY = 12
#: A backup older than this means a night went by without one.
LATE_AFTER = timedelta(hours=36)
#: What a backup that died left behind is cleared once it is this old.
STALE_AFTER = timedelta(days=1)


class BackupError(RuntimeError):
    """A backup could not be made, was not good when read back, or could not be restored."""


class Report(BaseModel):
    """What reading a backup back found."""

    ok: bool
    #: unreadable, no_manifest, no_database, database_integrity or rows_differ.
    problems: list[str] = []
    created_at: str | None = None
    version: str | None = None
    #: The rows of each table of the copy.
    rows: dict[str, int] = {}


class Latest(BaseModel):
    file: str
    at: datetime
    bytes: int


class Status(BaseModel):
    """How the backups are, for whoever looks."""

    on: bool
    latest: Latest | None = None
    count: int = 0
    #: A night went by without a backup, or the last attempt failed.
    late: bool = False
    #: Whose key they are sealed with: goodfood's own, kept in the data directory, or the operator's passphrase.
    key: Literal["own", "passphrase"] = "own"
    #: The local hour after which the night's backup is written.
    hour: int = 3


def folder(settings: Settings) -> Path:
    return settings.data_dir / "backups"


def whose_key(settings: Settings) -> Literal["own", "passphrase"]:
    return "passphrase" if settings.backup_passphrase else "own"


def key(settings: Settings) -> str:
    """The key backups are sealed with: the operator's passphrase, or one goodfood makes once and keeps."""
    if settings.backup_passphrase:
        return settings.backup_passphrase
    kept = settings.data_dir / KEY_FILE
    if kept.is_file() and (known := kept.read_text().strip()):
        return known
    made = secrets.token_urlsafe(32)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    # Nobody else on the machine reads it, from the first byte.
    with os.fdopen(os.open(kept, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
        file.write(made + "\n")
    kept.chmod(0o600)
    return made


def _count(database: Path) -> tuple[str, dict[str, int]]:
    """What SQLite says of the health of a database file, and the rows of each of its tables."""
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        names = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        counted = {name: int(connection.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]) for name in names}  # noqa: S608
    finally:
        connection.close()
    return integrity, counted


def create(
    settings: Settings,
    passphrase: str,
    *,
    now: datetime | None = None,
    work_factor: int | None = None,
) -> Path:
    """Write a backup and read it back. It is given its name only if it would restore."""
    live = settings.data_dir / DATABASE
    if not live.is_file():
        raise BackupError("there is no database to back up yet")
    moment = (now or datetime.now(tz=UTC)).astimezone(UTC)
    out = folder(settings)
    out.mkdir(parents=True, exist_ok=True)
    target = out / moment.strftime(NAME_FORMAT)
    partial = target.with_name(target.name + ".partial")
    try:
        with tempfile.TemporaryDirectory(dir=settings.data_dir, prefix=".backup-") as scratch:
            snapshot = Path(scratch) / DATABASE
            # SQLite's own online backup: a consistent copy, with the server running and writing.
            source = sqlite3.connect(f"file:{live}?mode=ro", uri=True)
            copy = sqlite3.connect(snapshot)
            try:
                with copy:
                    source.backup(copy)
            finally:
                source.close()
                copy.close()
            _, counted = _count(snapshot)
            manifest = {
                "format": FORMAT,
                "created_at": moment.isoformat(),
                "goodfood_version": __version__,
                "database": DATABASE,
                "rows": counted,
            }
            with (
                partial.open("wb") as raw,
                AgeWriter(raw, passphrase, work_factor or settings.backup_work_factor) as sealed,
                tarfile.open(fileobj=sealed, mode="w|") as tar,
            ):
                told = json.dumps(manifest, indent=2).encode()
                about = tarfile.TarInfo("manifest.json")
                about.size, about.mtime = len(told), int(moment.timestamp())
                tar.addfile(about, io.BytesIO(told))
                tar.add(snapshot, DATABASE)
                blobs = settings.data_dir / "blobs"
                if blobs.is_dir():
                    tar.add(blobs, "blobs")
            with partial.open("rb") as written:
                os.fsync(written.fileno())
        found = read_back(partial, passphrase)
        if not found.ok or found.rows != counted:
            problems = found.problems or ["rows_differ"]
            raise BackupError(f"the backup did not read back: {', '.join(problems)}")
        partial.replace(target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    target.chmod(0o640)
    return target


def _safe(name: str) -> bool:
    """Whether an entry of the archive is one a backup holds, and stays inside the data directory."""
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        return False
    return name in ("manifest.json", DATABASE) or path.parts[0] == "blobs"


def _entries(archive: Path, passphrase: str) -> Iterator[tuple[tarfile.TarFile, tarfile.TarInfo]]:
    with (
        archive.open("rb") as raw,
        AgeReader(raw, passphrase) as sealed,
        tarfile.open(fileobj=sealed, mode="r|") as tar,
    ):
        for member in tar:
            if not _safe(member.name) or not (member.isfile() or member.isdir()):
                raise BackupError(f"unexpected entry in the backup: {member.name}")
            yield tar, member


def read_back(archive: Path, passphrase: str) -> Report:
    """Open a backup as a restore would, without restoring it, and say what it found."""
    manifest: dict[str, Any] | None = None
    integrity: str | None = None
    counted: dict[str, int] = {}
    try:
        with tempfile.TemporaryDirectory(dir=archive.parent, prefix=".read-back-") as scratch:
            for tar, member in _entries(archive, passphrase):
                held = tar.extractfile(member) if member.isfile() else None
                if member.name == "manifest.json" and held is not None:
                    manifest = json.loads(held.read())
                elif member.name == DATABASE and held is not None:
                    copy = Path(scratch) / DATABASE
                    with copy.open("wb") as out:
                        shutil.copyfileobj(held, out)
                    integrity, counted = _count(copy)
    except (OSError, AgeError, tarfile.TarError, BackupError, sqlite3.DatabaseError, ValueError):
        return Report(ok=False, problems=["unreadable"])
    problems = []
    if manifest is None or manifest.get("format") != FORMAT:
        problems.append("no_manifest")
    if integrity is None:
        problems.append("no_database")
    elif integrity != "ok":
        problems.append("database_integrity")
    elif manifest is not None and manifest.get("rows") != counted:
        problems.append("rows_differ")
    return Report(
        ok=not problems,
        problems=problems,
        created_at=(manifest or {}).get("created_at"),
        version=(manifest or {}).get("goodfood_version"),
        rows=counted,
    )


def restore(archive: Path, passphrase: str, data_dir: Path, *, force: bool = False) -> dict[str, Any]:
    """Unpack a backup into a data directory that holds no goodfood, or over one that does, with `force`.

    The server must not be running on that directory. What is there is only replaced once the backup has
    been read whole, so a wrong key or a damaged file changes nothing.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    if (data_dir / DATABASE).exists() and not force:
        raise BackupError(f"{data_dir} already holds a goodfood; restore into an empty directory or pass --force")
    manifest: dict[str, Any] | None = None
    try:
        with tempfile.TemporaryDirectory(dir=data_dir, prefix=".restore-") as scratch:
            for tar, member in _entries(archive, passphrase):
                if member.name == "manifest.json":
                    held = tar.extractfile(member)
                    manifest = json.loads(held.read()) if held is not None else None
                else:
                    tar.extract(member, scratch, filter="data")
            if manifest is None or manifest.get("format") != FORMAT:
                raise BackupError("this is not a goodfood backup")
            if not (Path(scratch) / DATABASE).is_file():
                raise BackupError("the backup holds no database")
            # What the database on disk had not yet folded in belongs to the one being replaced.
            for leftover in (DATABASE + "-wal", DATABASE + "-shm"):
                (data_dir / leftover).unlink(missing_ok=True)
            (Path(scratch) / DATABASE).replace(data_dir / DATABASE)
            if (Path(scratch) / "blobs").is_dir():
                shutil.rmtree(data_dir / "blobs", ignore_errors=True)
                (Path(scratch) / "blobs").replace(data_dir / "blobs")
    except (OSError, AgeError, tarfile.TarError, ValueError) as error:
        raise BackupError(f"the backup could not be read: {error}") from error
    return manifest


def _archives(directory: Path) -> list[tuple[datetime, Path]]:
    """The backups in a folder, the newest first. A file whose name is not a backup's is not one."""
    found = []
    for path in directory.glob("goodfood-backup-*.tar.age"):
        try:
            found.append((datetime.strptime(path.name, NAME_FORMAT).replace(tzinfo=UTC), path))
        except ValueError:
            continue
    return sorted(found, reverse=True)


def prune(
    directory: Path, keep_daily: int = KEEP_DAILY, keep_monthly: int = KEEP_MONTHLY, now: datetime | None = None
) -> list[Path]:
    """Keep the newest backup of each of the last thirty days and of each of the last twelve months.

    Days and months are the calendar's, in UTC, the current one among them. Anything else in the folder is
    left alone.
    """
    today = (now or datetime.now(tz=UTC)).astimezone(UTC).date()
    keep: set[Path] = set()
    days: set[str] = set()
    months: set[str] = set()
    backups = _archives(directory)
    for when, path in backups:
        day, month = when.strftime("%Y-%m-%d"), when.strftime("%Y-%m")
        if day not in days and (today - when.date()).days < keep_daily:
            days.add(day)
            keep.add(path)
        if month not in months and len(months) < keep_monthly:
            months.add(month)
            keep.add(path)
    removed = [path for _, path in backups if path not in keep]
    for path in removed:
        path.unlink(missing_ok=True)
    return removed


def tidy(settings: Settings, now: datetime | None = None) -> None:
    """Clear what a backup that died left behind: a file half-written, a folder with a copy of the database."""
    before = ((now or datetime.now(tz=UTC)) - STALE_AFTER).timestamp()
    out = folder(settings)
    leftovers = [*out.glob("*.partial"), *out.glob(".read-back-*"), *settings.data_dir.glob(".backup-*")]
    for path in leftovers:
        if path.stat().st_mtime >= before:
            continue
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)


def due(settings: Settings, now: datetime) -> bool:
    """Whether the night's backup is still to be written: it is past the hour, and today has none.

    The day is the household's. A server that was off at the hour writes it when it comes back.
    """
    local = now.astimezone(settings.zone)
    if local.hour < settings.backup_hour:
        return False
    return not any(when.astimezone(settings.zone).date() == local.date() for when, _ in _archives(folder(settings)))


def nightly(settings: Settings, now: datetime | None = None) -> Path | None:
    """Write the night's backup if it is due, and clear what is no longer kept. Nothing, when it is not due."""
    moment = now or datetime.now(tz=UTC)
    if not settings.backups or not due(settings, moment):
        return None
    made = create(settings, key(settings), now=moment)
    prune(folder(settings), now=moment)
    tidy(settings, moment)
    return made


def status(settings: Settings, now: datetime, *, failed: bool = False) -> Status:
    """How the backups are. `failed` is whether the last attempt of this server to write one went wrong."""
    if not settings.backups:
        return Status(on=False, key=whose_key(settings), hour=settings.backup_hour)
    backups = _archives(folder(settings))
    latest = None
    if backups:
        when, path = backups[0]
        latest = Latest(file=path.name, at=when, bytes=path.stat().st_size)
    late = failed or (latest is not None and now - latest.at > LATE_AFTER)
    return Status(
        on=True, latest=latest, count=len(backups), late=late, key=whose_key(settings), hour=settings.backup_hour
    )
