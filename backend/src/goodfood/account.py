"""The account. There is one, and whoever visits first claims it; nobody can register after that.

A password is kept only as its argon2 hash. A session is a random token that lives in the visitor's cookie; the
database keeps its SHA-256, so reading the database does not give anybody a way in.
"""

import hashlib
import secrets
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from goodfood.db.models import Account, AuthSession

MIN_PASSWORD = 10
#: A phone that opens goodfood now and then stays signed in; one that has not for this long signs in again.
SESSION_IDLE = timedelta(days=90)
#: However much it is used, a session ends after this long.
SESSION_LIFE = timedelta(days=365)
#: The last moment a session was used is written down at most this often.
TOUCH_EVERY = timedelta(minutes=1)
COOKIE = "goodfood_session"
#: Wrong passwords allowed from one address before it has to wait, and for how long they are remembered.
ATTEMPTS = 5
ATTEMPTS_WINDOW = timedelta(minutes=5)

_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=2, hash_len=32, salt_len=16)


class AlreadyClaimed(Exception):
    """Somebody claimed this goodfood before."""


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def owner(db: Session) -> Account | None:
    """The account, if this goodfood has been claimed."""
    return db.scalar(select(Account).limit(1))


def claim(db: Session, name: str, password: str, now: datetime) -> Account:
    """Create the one account. The database itself refuses a second, should two visitors arrive at once."""
    if owner(db) is not None:
        raise AlreadyClaimed
    account = Account(name=name.strip(), password_hash=_hasher.hash(password), created_at=now)
    db.add(account)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise AlreadyClaimed from error
    return account


def check(db: Session, password: str) -> Account | None:
    """The account, if that is its password."""
    account = owner(db)
    if account is None:
        return None
    try:
        _hasher.verify(account.password_hash, password)
    except (VerificationError, InvalidHashError):
        return None
    if _hasher.check_needs_rehash(account.password_hash):
        account.password_hash = _hasher.hash(password)
    return account


def open_session(db: Session, account: Account, now: datetime) -> str:
    """Start a session and return its token, which is not kept anywhere else."""
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            account_id=account.id,
            token_hash=_digest(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + SESSION_LIFE,
        )
    )
    db.flush()
    return token


def find_session(db: Session, token: str | None, now: datetime) -> Account | None:
    """Whose session that token is, if it is still good. Using a session keeps it alive."""
    if not token:
        return None
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _digest(token)))
    if session is None:
        return None
    if now >= session.expires_at or now - session.last_seen_at > SESSION_IDLE:
        db.delete(session)
        return None
    if now - session.last_seen_at > TOUCH_EVERY:
        session.last_seen_at = now
    return db.get(Account, session.account_id)


def close_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == _digest(token)))


class Attempts:
    """Wrong passwords, counted by where they come from. Kept in memory: a restart forgives everybody."""

    def __init__(self, most: int = ATTEMPTS, window: timedelta = ATTEMPTS_WINDOW) -> None:
        self.most = most
        self.window = window
        self._failed: dict[str, list[datetime]] = {}

    def _recent(self, who: str, now: datetime) -> list[datetime]:
        recent = [at for at in self._failed.get(who, []) if now - at < self.window]
        self._failed[who] = recent
        return recent

    def allowed(self, who: str, now: datetime) -> bool:
        return len(self._recent(who, now)) < self.most

    def failed(self, who: str, now: datetime) -> None:
        self._recent(who, now).append(now)

    def succeeded(self, who: str) -> None:
        self._failed.pop(who, None)
