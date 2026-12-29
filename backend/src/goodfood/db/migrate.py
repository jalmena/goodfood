"""Run the Alembic migrations from code, so the server brings its database up to date when it starts."""

from pathlib import Path

from alembic import command
from alembic.config import Config

# backend/alembic in a checkout, /app/alembic in the image: three levels above src/goodfood/db.
ALEMBIC_DIR = Path(__file__).resolve().parents[3] / "alembic"


def alembic_config(database_url: str) -> Config:
    config = Config()
    config.set_main_option("script_location", str(ALEMBIC_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    config.set_main_option("prepend_sys_path", str(ALEMBIC_DIR.parent / "src"))
    config.set_main_option("path_separator", "os")
    return config


def upgrade_to_head(database_url: str) -> None:
    command.upgrade(alembic_config(database_url), "head")
