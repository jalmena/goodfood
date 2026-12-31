"""Command line: `goodfood serve`, `goodfood openapi`, and the backups by hand."""

import argparse
import getpass
import json
import logging
import os
import tempfile
from pathlib import Path

import uvicorn

from goodfood import backup
from goodfood.app import create_app
from goodfood.backup import BackupError
from goodfood.config import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goodfood", description="A personal food assistant for your own server.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the web server")
    commands.add_parser("openapi", help="print the API schema as JSON")
    commands.add_parser("backup", help="write an encrypted backup now")
    verify = commands.add_parser("verify", help="read a backup back, the newest unless one is named")
    verify.add_argument("file", nargs="?", type=Path)
    restore = commands.add_parser("restore", help="restore a backup into the data directory, with the server stopped")
    restore.add_argument("file", type=Path)
    restore.add_argument("--passphrase-file", type=Path, help="a file holding the key the backup was made with")
    restore.add_argument("--force", action="store_true", help="replace the goodfood that is already there")
    args = parser.parse_args(argv)

    if args.command == "openapi":
        # Building the application creates its database, so the schema is read from a throwaway one.
        with tempfile.TemporaryDirectory() as scratch:
            print(json.dumps(create_app(Settings(data_dir=Path(scratch))).openapi(), indent=2))
        return 0
    settings = Settings()
    if args.command == "backup":
        return _backup(settings)
    if args.command == "verify":
        return _verify(settings, args.file)
    if args.command == "restore":
        return _restore(settings, args.file, args.passphrase_file, args.force)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    # What the server does by itself, such as the night's backup, is said where uvicorn says what it serves.
    said = logging.StreamHandler()
    said.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
    logging.getLogger("goodfood").addHandler(said)
    logging.getLogger("goodfood").setLevel(logging.INFO)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")
    return 0


def _backup(settings: Settings) -> int:
    try:
        made = backup.create(settings, backup.key(settings))
    except BackupError as error:
        print(f"No backup was written: {error}.")
        return 1
    print(f"Backup written and read back: {made}")
    return 0


def _verify(settings: Settings, named: Path | None) -> int:
    archives = sorted(backup.folder(settings).glob("goodfood-backup-*.tar.age"))
    archive = named or (archives[-1] if archives else None)
    if archive is None:
        print("There is no backup to read back.")
        return 1
    found = backup.read_back(archive, backup.key(settings))
    if not found.ok:
        print(f"{archive.name} would not restore: {', '.join(found.problems)}.")
        return 1
    rows = sum(found.rows.values())
    print(f"{archive.name} would restore: written {found.created_at} by goodfood {found.version}, {rows} rows.")
    return 0


def _restore(settings: Settings, archive: Path, passphrase_file: Path | None, force: bool) -> int:
    kept = settings.data_dir / backup.KEY_FILE
    if passphrase_file is not None:
        passphrase = passphrase_file.read_text().strip()
    elif settings.backup_passphrase:
        passphrase = settings.backup_passphrase
    elif kept.is_file():
        passphrase = kept.read_text().strip()
    else:
        passphrase = getpass.getpass("The key the backup was made with: ")
    try:
        manifest = backup.restore(archive, passphrase, settings.data_dir, force=force)
    except BackupError as error:
        print(f"Restore refused: {error}.")
        return 1
    # The key that opened it is the key this home goes on with, so the copy its owner holds opens the next ones.
    if not settings.backup_passphrase and not kept.exists():
        with os.fdopen(os.open(kept, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
            file.write(passphrase + "\n")
    written, version = manifest.get("created_at"), manifest.get("goodfood_version")
    print(f"Restored the backup of {written} (goodfood {version}) into {settings.data_dir}.")
    return 0
