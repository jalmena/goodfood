"""Command line: `goodfood serve` and `goodfood openapi`."""

import argparse
import json
import tempfile
from pathlib import Path

import uvicorn

from goodfood.app import create_app
from goodfood.config import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goodfood", description="A personal food assistant for your own server.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the web server")
    commands.add_parser("openapi", help="print the API schema as JSON")
    args = parser.parse_args(argv)

    if args.command == "openapi":
        # Building the application creates its database, so the schema is read from a throwaway one.
        with tempfile.TemporaryDirectory() as scratch:
            print(json.dumps(create_app(Settings(data_dir=Path(scratch))).openapi(), indent=2))
        return 0
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")
    return 0
