"""What the routes are handed: the catalogue, the settings, the present moment and the household's time zone."""

from datetime import datetime, tzinfo
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from goodfood import account, kitchen
from goodfood.catalogue import Catalogue
from goodfood.config import Settings
from goodfood.db.session import DbSession
from goodfood.recipes import Library
from goodfood.standins import StandIns


def get_catalogue(request: Request, db: DbSession) -> Catalogue:
    """The catalogue as this household keeps it: each food in the place it says it keeps it."""
    catalogue: Catalogue = request.app.state.catalogue
    return kitchen.its_catalogue(db, catalogue)


def get_library(request: Request) -> Library:
    library: Library = request.app.state.library
    return library


def get_stand_ins(request: Request) -> StandIns:
    stand_ins: StandIns = request.app.state.stand_ins
    return stand_ins


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_now(request: Request) -> datetime:
    """The present moment. It comes from the application so a test can set the date."""
    now: datetime = request.app.state.clock()
    return now


def get_zone(request: Request) -> tzinfo:
    zone: tzinfo = request.app.state.settings.zone
    return zone


Foods = Annotated[Catalogue, Depends(get_catalogue)]
Recipes = Annotated[Library, Depends(get_library)]
Swaps = Annotated[StandIns, Depends(get_stand_ins)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Now = Annotated[datetime, Depends(get_now)]
Zone = Annotated[tzinfo, Depends(get_zone)]


def require_account(request: Request, db: DbSession, now: Now) -> None:
    """Let the request through only with a good session. Everything but the account's own routes asks for it."""
    if account.find_session(db, request.cookies.get(account.COOKIE), now) is None:
        raise HTTPException(status_code=401, detail="Sign in first.")
