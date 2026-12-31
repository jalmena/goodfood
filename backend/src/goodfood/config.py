"""Settings, read from GOODFOOD_* environment variables."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: What a kitchen may have (the same words a recipe uses for what it needs).
EQUIPMENT = ("hob", "blender", "microwave", "forced-air", "crisp", "grill", "steamer")


def _names(listed: str) -> set[str]:
    return {name.strip().lower() for name in listed.split(",") if name.strip()}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GOODFOOD_")

    #: Everything goodfood owns lives here.
    data_dir: Path = Path("data")
    host: str = "127.0.0.1"
    port: int = 8080
    #: The built frontend. Without it only the API is served.
    static_dir: Path | None = None
    #: Comma-separated public hostnames the server answers to, besides private addresses and localhost.
    allowed_hosts: str = ""
    #: The name of a guest who comes often and eats vegetarian, to start with one. It is read once, the first
    #: time the diners are asked for; after that, diners are whoever the owner says in the application.
    sample_guest: str | None = None
    #: Bring the database up to date when the server starts.
    auto_migrate: bool = True
    #: The household's time zone, by its name (Europe/Madrid). Empty: the TZ of the system, or UTC.
    timezone: str = ""
    #: What the kitchen has to start with, separated by commas: hob, blender, microwave, forced-air, crisp,
    #: grill, steamer. A dish that needs anything else stays off the menu. Empty: the kitchen has all of it.
    #: It stands until the household says what its kitchen has in the application.
    kitchen: str = ""

    @field_validator("kitchen")
    @classmethod
    def _known_equipment(cls, value: str) -> str:
        unknown = sorted(_names(value) - set(EQUIPMENT))
        if unknown:
            raise ValueError(f"unknown equipment: {', '.join(unknown)}; a kitchen has {', '.join(EQUIPMENT)}")
        return value

    @property
    def hostnames(self) -> frozenset[str]:
        return frozenset(name.strip().lower() for name in self.allowed_hosts.split(",") if name.strip())

    @property
    def database_url(self) -> str:
        """One SQLite file inside the data directory."""
        return f"sqlite:///{(self.data_dir / 'goodfood.sqlite3').as_posix()}"

    @property
    def zone(self) -> ZoneInfo:
        """Where the household's days begin and end."""
        return ZoneInfo(self.timezone or os.environ.get("TZ") or "UTC")

    @property
    def equipment(self) -> frozenset[str] | None:
        """The kitchen's equipment, or nothing when it was not declared and so is taken to have everything."""
        return frozenset(_names(self.kitchen)) or None
