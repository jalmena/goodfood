"""The tables."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Date, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from goodfood.db.base import Base
from goodfood.db.types import UTCDateTime, utcnow
from goodfood.ids import uuid7


class Event(Base):
    """One thing that happened to the food at home. Rows are added and never changed (see goodfood.events)."""

    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    #: Events written together are taken back together: one cooking, one receipt, one answer.
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    kind: Mapped[str] = mapped_column(String(16))
    #: When it happened in the kitchen, which can be before goodfood heard of it.
    at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    #: How goodfood came to know: by hand, the shopping list, a receipt, dictation, cooking, a review.
    source: Mapped[str] = mapped_column(String(16))
    #: A food of the catalogue, by its id. Foods live in files, so this is not a foreign key.
    food_id: Mapped[str | None] = mapped_column(String(64), index=True)
    #: In the food's own unit (grams, millilitres or pieces). Empty when nobody said how much.
    amount: Mapped[float | None]
    #: What was seen, when it was judged by eye: none, low, some or plenty.
    level: Mapped[str | None] = mapped_column(String(8))
    place: Mapped[str | None] = mapped_column(String(16))
    recipe_id: Mapped[str | None] = mapped_column(String(64))
    portions: Mapped[float | None]
    #: For an undo: the group it takes back.
    undoes: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class Account(Base):
    """The one account of this goodfood (see goodfood.account)."""

    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(40))
    #: The argon2 hash of the password. The password itself is never stored.
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    #: Always true and unique, so the table cannot hold a second account even if two visitors claim at once.
    only: Mapped[bool] = mapped_column(Boolean, default=True, unique=True)


class AuthSession(Base):
    """A signed-in browser. The token is in its cookie; here is only the token's SHA-256."""

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class KeptPlace(Base):
    """Where this household keeps one food, when that is not where the catalogue has it."""

    __tablename__ = "kept_places"

    food_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    place: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ShoppingItem(Base):
    """A line the owner wrote on the shopping list: a food of the catalogue, or anything else, in words.

    What goodfood itself proposes for the list is worked out each time and is not stored (see goodfood.shopping).
    """

    __tablename__ = "shopping_items"

    #: The page that adds a line names it, so adding it again after a lost connection adds nothing.
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    food_id: Mapped[str | None] = mapped_column(String(64), index=True)
    #: What to buy, when it is not a food goodfood knows: "papel de horno".
    text: Mapped[str | None] = mapped_column(String(80))
    #: In the food's own unit. Empty: what usually comes home at once.
    amount: Mapped[float | None]
    added_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    bought_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class ShoppingRefusal(Base):
    """Something goodfood proposed for the list and the owner turned down: a food to restock, or a dish to shop for."""

    __tablename__ = "shopping_refusals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    food_id: Mapped[str | None] = mapped_column(String(64), index=True)
    recipe_id: Mapped[str | None] = mapped_column(String(64), index=True)
    refused_at: Mapped[datetime] = mapped_column(UTCDateTime)
    #: When the owner changed their mind. A refusal is never deleted.
    lifted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Preference(Base):
    """One thing this household has said about how it cooks, by name: how many portions it makes at a time."""

    __tablename__ = "preferences"

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class DinerRow(Base):
    """Somebody who eats at this home: the owner, or a guest who comes often (see goodfood.diners)."""

    __tablename__ = "diners"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(40))
    #: "owner" or "guest". There is one owner.
    kind: Mapped[str] = mapped_column(String(8))
    #: Their way of eating, as the catalogue names them: vegan, vegetarian, pescatarian or omnivore.
    diet: Mapped[str] = mapped_column(String(16))
    #: How much they eat, against the portion a recipe is written for.
    appetite: Mapped[float]
    #: What they want from their food: health, maintain, lose or gain.
    goal: Mapped[str] = mapped_column(String(16))
    allergies: Mapped[list[str]] = mapped_column(JSON)
    dislikes: Mapped[list[str]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    #: A guest who no longer comes. The row stays: dishes cooked with them still name them.
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    #: The one day a guest added on the spot is here for, in the household's calendar. Nothing for the owner
    #: and for a guest who comes often.
    only_on: Mapped[date | None] = mapped_column(Date)


class Eaten(Base):
    """A meal the owner ate that goodfood did not see cooked: eaten out, or cooked by somebody else.

    It counts for the week and for nothing else: the pantry does not hear of it (see goodfood.week).
    """

    __tablename__ = "eaten"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    #: When it was eaten. Only the day matters.
    at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    #: What it was: an everyday plate, one of goodfood's own dishes, or just a name nothing is known about.
    plate: Mapped[str | None] = mapped_column(String(64))
    recipe: Mapped[str | None] = mapped_column(String(64))
    vegetarian: Mapped[bool] = mapped_column(Boolean, default=False)
    text: Mapped[str | None] = mapped_column(String(80))
    #: Standard plates of it. One, unless somebody says otherwise.
    servings: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Verdict(Base):
    """What the owner said of a dish after cooking it, one row for each cooking (see goodfood.verdicts)."""

    __tablename__ = "verdicts"

    #: The cooking it speaks of: the group of its events. Once the cooking is taken back, the row is not read.
    group_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    recipe_id: Mapped[str] = mapped_column(String(64))
    #: again, fine or no; nothing until it is said.
    liking: Mapped[str | None] = mapped_column(String(8))
    #: What to remember for the next time, by name: longer, underdone, little, plenty.
    remarks: Mapped[list[str]] = mapped_column(JSON)
    #: When the owner said they would rather not say how it was. The menu then stops asking.
    passed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    said_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class NoticeRow(Base):
    """What goodfood decided to say on a day, one row for each day it looked (see goodfood.notices)."""

    __tablename__ = "notices"

    #: The day, in the household's calendar.
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    #: backup, trip or soon; none when there was nothing worth saying.
    kind: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(String(400))
    #: Where in goodfood the notice leads.
    path: Mapped[str] = mapped_column(String(160))
    #: When it reached the address notices are sent to. Nothing while it has not.
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
