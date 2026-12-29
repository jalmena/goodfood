"""Settings, read from GOODFOOD_* environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    #: The guest shown in the sample carta, until diners are stored in the database.
    sample_guest: str = "Ana"
    #: Bring the database up to date when the server starts.
    auto_migrate: bool = True

    @property
    def hostnames(self) -> frozenset[str]:
        return frozenset(name.strip().lower() for name in self.allowed_hosts.split(",") if name.strip())

    @property
    def database_url(self) -> str:
        """One SQLite file inside the data directory."""
        return f"sqlite:///{(self.data_dir / 'goodfood.sqlite3').as_posix()}"
