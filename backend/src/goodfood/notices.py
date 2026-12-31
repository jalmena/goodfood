"""Notices: at most one a day, and only when it helps.

A notice goes out through a web address the operator gives: one POST with a title, a sentence and where in
goodfood it leads. Home Assistant takes it with a webhook and passes it on to the owner's phone, and so does
anything else that takes a POST. goodfood needs no key to anybody's system for it, and without an address it
sends nothing.

Once a day, past the hour, goodfood looks whether there is something worth saying, in this order: the backups
are not being made; the home is running out of menu and a trip is worth it; something will not keep past
tomorrow and a dish on the menu uses it. The first that holds is said. What was said is not said again for
three days, so that nothing becomes a nag, and a day with nothing to say is a day without a notice.
"""

import json
import logging
import urllib.error
import urllib.request
from collections.abc import Collection
from datetime import date, datetime, timedelta
from typing import Any, Literal, cast

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood import account, backup, diners, events, kitchen, shopping, verdicts, week, words
from goodfood.beliefs import derive
from goodfood.config import Settings
from goodfood.db.models import NoticeRow
from goodfood.menu import Menu, compose
from goodfood.shopping import ShoppingList

log = logging.getLogger("goodfood")

Kind = Literal["backup", "trip", "soon", "test"]
#: What a day's row says when there was nothing worth saying.
NOTHING = "none"
#: What was said is not said again for this many days.
RESTS = 3
#: A dish is worth a notice when what it would use up keeps for this many days or fewer.
PRESSING = 1
#: How long the address is given to answer, in seconds.
PATIENCE = 10


class NoticeError(RuntimeError):
    """A notice could not be delivered."""


class Unanswered(NoticeError):
    """Nobody answered at the address. Any other failure is an answer that was not a yes."""


class Notice(BaseModel):
    kind: Kind
    message: str
    #: Where in goodfood it leads.
    path: str


def post(url: str, payload: dict[str, Any]) -> None:
    """Hand one notice to the address. Anything but an answer that it was taken is a failure."""
    request = urllib.request.Request(  # noqa: S310 (the settings take http and https addresses only)
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=PATIENCE) as answer:  # noqa: S310
            if not 200 <= answer.status < 300:
                raise NoticeError(f"the address answered {answer.status}")
    except urllib.error.HTTPError as error:
        raise NoticeError(f"the address answered {error.code}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise Unanswered(str(error)) from error


def send(settings: Settings, notice: Notice) -> None:
    """Send a notice to where the operator said notices go."""
    if not settings.notify_url:
        raise NoticeError("there is no address to send notices to")
    post(
        settings.notify_url,
        {
            "title": words.NOTICE_TITLE,
            "message": notice.message,
            "kind": notice.kind,
            "path": notice.path,
            # The whole address, when goodfood knows where its owner opens it, so that a tap lands on the screen.
            "url": f"{settings.public_url}{notice.path}" if settings.public_url else None,
        },
    )


def worth_saying(
    backups: backup.Status, listed: ShoppingList, menu: Menu, resting: Collection[str] = ()
) -> Notice | None:
    """What there is to say today, if anything: the first of these that holds and was not said lately."""
    if backups.on and backups.late and "backup" not in resting:
        return Notice(kind="backup", message=words.NOTICE_BACKUPS, path="/settings")
    if listed.worth and listed.lines and "trip" not in resting:
        return Notice(kind="trip", message=words.notice_trip(listed.says), path="/shopping")
    if "soon" not in resting:
        # The menu lists what will not wait first, the soonest at the top: the first that presses is the one.
        for dish in menu.dishes:
            if dish.urgent is not None and dish.urgent.days_left <= PRESSING:
                said = words.notice_soon(dish.urgent.says, dish.name, dish.hands_on_min)
                return Notice(kind="soon", message=said, path=f"/dishes/{dish.id}")
    return None


def _resting(db: Session, today: date) -> set[str]:
    """The kinds of notice that reached the owner in the last few days."""
    since = today - timedelta(days=RESTS)
    rows = db.scalars(select(NoticeRow).where(NoticeRow.day > since, NoticeRow.sent_at.is_not(None))).all()
    return {row.kind for row in rows}


def _today(db: Session, state: Any, now: datetime, resting: Collection[str]) -> Notice | None:
    """Work out the home as its owner would find it on opening goodfood, and what of it is worth a notice."""
    settings: Settings = state.settings
    zone = settings.zone
    owner_of_it = account.owner(db)
    name = owner_of_it.name if owner_of_it is not None else "goodfood"
    foods = kitchen.its_catalogue(db, state.catalogue)
    people = diners.everyone(db, now, zone, owner_name=name, first_guest=settings.sample_guest)
    owner = next(one for one in people if one.kind == "owner")
    leaning = week.leaning(db, foods, state.library, state.plates, now, zone, owner)
    has = kitchen.equipment(db, settings.equipment)
    listed = shopping.look(
        db,
        state.library,
        foods,
        now,
        zone,
        diners=people,
        kitchen=has,
        stand_ins=state.stand_ins,
        horizon=kitchen.horizon(db),
        leaning=leaning,
    )
    happened = events.live(db)
    cooked = {
        event.recipe_id: event.at.astimezone(zone).date()
        for event in happened
        if event.kind == "cooked" and event.recipe_id
    }
    menu = compose(
        library=state.library,
        catalogue=foods,
        beliefs=derive(happened, foods, now, zone),
        today=now.astimezone(zone).date(),
        diners=people,
        meals=kitchen.portions(db),
        kitchen=has,
        cooked=cooked,
        stand_ins=state.stand_ins,
        leaning=leaning,
        liked=verdicts.liked(happened, verdicts.heard(db, happened), zone),
    )
    return worth_saying(backup.status(settings, now, failed=state.backup_failed), listed, menu, resting)


def look(state: Any, now: datetime) -> Notice | None:
    """Once a day, past the hour: decide whether there is something to say, and say it.

    `state` is what the application holds: its settings, its sessions, the catalogue and the library. The
    day's decision is kept, so it is made once; a notice that could not be delivered is tried again at the
    next look of the same day. It answers with the notice it has just delivered, if any.
    """
    settings: Settings = state.settings
    if not settings.notify_url:
        return None
    local = now.astimezone(settings.zone)
    if local.hour < settings.notify_hour:
        return None
    with state.session_factory() as db:
        if account.owner(db) is None:
            return None  # nobody has claimed this goodfood: there is nobody to tell
        row = db.get(NoticeRow, local.date())
        if row is None:
            notice = _today(db, state, now, _resting(db, local.date()))
            row = NoticeRow(
                day=local.date(),
                kind=notice.kind if notice is not None else NOTHING,
                message=notice.message if notice is not None else "",
                path=notice.path if notice is not None else "",
                created_at=now,
            )
            db.add(row)
            db.commit()  # decided, whatever becomes of its delivery
        elif row.kind == NOTHING or row.sent_at is not None:
            return None
        else:
            notice = Notice(kind=cast(Kind, row.kind), message=row.message, path=row.path)
        if notice is None:
            return None
        try:
            send(settings, notice)
        except NoticeError as error:
            log.warning("the day's notice could not be delivered, and will be tried again: %s", error)
            return None
        row.sent_at = now
        db.commit()
        return notice
