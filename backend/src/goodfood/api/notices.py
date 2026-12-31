"""The notices: whether they are on, the last one, and a way to try one."""

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from goodfood import notices, words
from goodfood.api.deps import AppSettings
from goodfood.db.models import NoticeRow
from goodfood.db.session import DbSession
from goodfood.notices import Notice, NoticeError, Unanswered

router = APIRouter(prefix="/api/v1/notices", tags=["notices"])


class Last(BaseModel):
    """The last notice there was something to say in."""

    day: date
    message: str
    #: Whether it reached the address notices are sent to.
    sent: bool


class Notices(BaseModel):
    #: Whether the operator gave an address to send them to. Without one, goodfood sends none.
    on: bool
    #: The local hour after which goodfood looks, once a day, whether there is something worth saying.
    hour: int
    last: Last | None = None


@router.get("")
def read(db: DbSession, settings: AppSettings) -> Notices:
    """Whether notices are on, and the last one."""
    said = select(NoticeRow).where(NoticeRow.kind != notices.NOTHING).order_by(NoticeRow.day.desc()).limit(1)
    row = db.scalars(said).first()
    last = Last(day=row.day, message=row.message, sent=row.sent_at is not None) if row is not None else None
    return Notices(on=bool(settings.notify_url), hour=settings.notify_hour, last=last)


@router.post("/test")
def try_one(settings: AppSettings) -> dict[str, bool]:
    """Send a notice now, to see it arrive. It is not the day's notice and takes nothing from it.

    When it does not go out, the status says whose silence it was: 504 when nobody answered at the address,
    502 when somebody did and would not take it.
    """
    if not settings.notify_url:
        raise HTTPException(status_code=409, detail="There is no address to send notices to: GOODFOOD_NOTIFY_URL.")
    try:
        notices.send(settings, Notice(kind="test", message=words.NOTICE_TEST, path="/"))
    except Unanswered as error:
        raise HTTPException(status_code=504, detail=f"Nobody answered at the address: {error}.") from error
    except NoticeError as error:
        raise HTTPException(status_code=502, detail=f"The address did not take the notice: {error}.") from error
    return {"sent": True}
