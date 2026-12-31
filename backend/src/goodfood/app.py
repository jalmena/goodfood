"""The HTTP application: the API, the health check and the built frontend."""

import asyncio
import contextlib
import ipaddress
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from goodfood import __version__, backup, notices
from goodfood.account import Attempts
from goodfood.api import account, diners, dishes, foods, kitchen, menu, pantry, shopping, verdicts, week
from goodfood.api import backups as backups_api
from goodfood.api import notices as notices_api
from goodfood.api.deps import require_account
from goodfood.catalogue import load_catalogue
from goodfood.config import Settings
from goodfood.db.engine import database_answers, make_engine, make_session_factory
from goodfood.db.migrate import upgrade_to_head
from goodfood.db.types import utcnow
from goodfood.plates import load_plates
from goodfood.recipes import load_library
from goodfood.standins import check_recipes, load_stand_ins

log = logging.getLogger("goodfood")

#: How long after it starts the server first looks whether the night's backup is due, and how often after that.
FIRST_LOOK = 60.0
LOOK_EVERY = 900.0

#: File types the frontend ships that Python's own table does not know. The container has no MIME database
#: to fall back on, so without this a font would be served as an anonymous download.
MEDIA_TYPES = {".woff2": "font/woff2", ".woff": "font/woff"}


def host_is_private(host: str) -> bool:
    """Loopback, private and link-local addresses, localhost and .local names."""
    if host == "localhost" or host.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return address.is_loopback or address.is_private or address.is_link_local


class HostGuard:
    """Refuse requests addressed to a name this server was not told it has.

    A page on the internet can point its own hostname at a private address and reach this server through
    the visitor's browser (DNS rebinding). An address cannot be forged that way; a name can.
    """

    def __init__(self, app: ASGIApp, allowed: frozenset[str]) -> None:
        self.app = app
        self.allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            raw = dict(scope["headers"]).get(b"host", b"").decode("latin-1").lower()
            host = raw.split("]")[0] + "]" if raw.startswith("[") else raw.rsplit(":", 1)[0]
            if not (host_is_private(host) or host in self.allowed):
                refusal = JSONResponse({"detail": "This server does not answer to that name."}, status_code=421)
                await refusal(scope, receive, send)
                return
        await self.app(scope, receive, send)


class SameSite:
    """Refuse a request that changes something when it comes from another site's page.

    A page on the internet can make the visitor's browser send requests here, cookie included. The browser
    says where a request comes from (Sec-Fetch-Site, or Origin in older ones), and only our own pages may
    change anything. A client that is not a browser sends neither header and is let through: it has no cookie
    of ours unless somebody gave it one.
    """

    UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in self.UNSAFE and scope["path"].startswith("/api/"):
            headers = {name: value.decode("latin-1") for name, value in scope["headers"]}
            site = headers.get(b"sec-fetch-site")
            origin = headers.get(b"origin")
            if site is not None:
                ours = site in ("same-origin", "none")
            elif origin is not None:
                ours = origin.split("://", 1)[-1].lower() == headers.get(b"host", "").lower()
            else:
                ours = True
            if not ours:
                refusal = JSONResponse(
                    {"detail": "That request did not come from goodfood's own pages."}, status_code=403
                )
                await refusal(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app(settings: Settings | None = None, clock: Callable[[], datetime] = utcnow) -> FastAPI:
    """Build the application. `clock` says what time it is, so a test can set the date."""
    settings = settings or Settings()
    if settings.auto_migrate:
        upgrade_to_head(settings.database_url)
    engine = make_engine(settings.database_url)
    catalogue = load_catalogue()
    library = load_library(catalogue)
    stand_ins = load_stand_ins(catalogue)
    check_recipes(library, stand_ins)

    async def keep_backups() -> None:
        """Write the night's backup when it is due, and send the day's notice, for as long as the server runs.

        A night that fails is said where it can be seen, in the health check and in the settings, and is
        tried again at the next look: the server goes on serving meanwhile.
        """
        await asyncio.sleep(FIRST_LOOK)
        while True:
            if settings.backups:
                try:
                    made = await asyncio.to_thread(backup.nightly, settings, clock())
                    app.state.backup_failed = False
                    if made is not None:
                        log.info("backup written and read back: %s", made.name)
                except Exception:
                    app.state.backup_failed = True
                    log.exception("the night's backup could not be written")
            # After the backups, so that a night that failed is the first thing the day's notice can say.
            if settings.notify_url:
                try:
                    said = await asyncio.to_thread(notices.look, app.state, clock())
                    if said is not None:
                        log.info("notice sent: %s", said.kind)
                except Exception:
                    log.exception("could not look whether there is a notice to send")
            await asyncio.sleep(LOOK_EVERY)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        keeper = asyncio.create_task(keep_backups()) if settings.backups or settings.notify_url else None
        yield
        if keeper is not None:
            keeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await keeper
        engine.dispose()

    app = FastAPI(
        title="goodfood",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.catalogue = catalogue
    app.state.library = library
    app.state.stand_ins = stand_ins
    app.state.plates = load_plates(catalogue)
    app.state.clock = clock
    app.state.attempts = Attempts()
    #: Whether this server's last attempt to write the night's backup went wrong.
    app.state.backup_failed = False
    app.add_middleware(SameSite)
    app.add_middleware(HostGuard, allowed=settings.hostnames)

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> JSONResponse:
        """Healthy means the server answers and so does its database.

        It also says how the backups are, for whoever watches: a night without one does not make the server
        unwell, but it is not left unsaid either.
        """
        database = database_answers(engine)
        kept = backup.status(settings, clock(), failed=app.state.backup_failed)
        backups = "off" if not kept.on else "late" if kept.late else "ok" if kept.latest else "none"
        body = {
            "status": "ok" if database else "degraded",
            "version": __version__,
            "database": database,
            "backup": backups,
        }
        return JSONResponse(body, status_code=200 if database else 503)

    app.include_router(account.router)
    for module in (backups_api, menu, diners, dishes, foods, kitchen, notices_api, pantry, shopping, verdicts, week):
        app.include_router(module.router, dependencies=[Depends(require_account)])

    if settings.static_dir and (settings.static_dir / "index.html").is_file():
        _serve_frontend(app, settings.static_dir.resolve())
    return app


def _serve_frontend(app: FastAPI, root: Path) -> None:
    """Serve the built frontend: its files by path, and its entry page for every route it handles itself."""

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        wanted = (root / path).resolve()
        if path and wanted.is_file() and wanted.is_relative_to(root):
            return FileResponse(wanted, media_type=MEDIA_TYPES.get(wanted.suffix))
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})
