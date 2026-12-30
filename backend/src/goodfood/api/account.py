"""The account: claiming it on the first visit, signing in and out."""

from typing import Self

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from goodfood import account
from goodfood.api.deps import Now
from goodfood.db.models import Account
from goodfood.db.session import DbSession

router = APIRouter(prefix="/api/v1/account", tags=["account"])


class State(BaseModel):
    """Whether this goodfood has an owner yet, and whether the visitor is signed in as them."""

    claimed: bool
    signed_in: bool
    name: str | None = None

    @classmethod
    def of(cls, owner: Account | None, signed_in: bool) -> Self:
        return cls(claimed=owner is not None, signed_in=signed_in, name=owner.name if owner and signed_in else None)


class Claim(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=account.MIN_PASSWORD, max_length=200)


class SignIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


def _over_https(request: Request) -> bool:
    """Whether the visitor reached us over HTTPS, directly or through the reverse proxy in front."""
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


def _start(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        account.COOKIE,
        token,
        max_age=int(account.SESSION_LIFE.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=_over_https(request),
        path="/",
    )


@router.get("")
def state(request: Request, db: DbSession, now: Now) -> State:
    """What the first screen needs to know: claim, sign in, or carry on."""
    signed_in = account.find_session(db, request.cookies.get(account.COOKIE), now) is not None
    return State.of(account.owner(db), signed_in)


@router.post("/claim")
def claim(said: Claim, request: Request, response: Response, db: DbSession, now: Now) -> State:
    """The first visitor makes this goodfood theirs. After that the door is closed."""
    try:
        owner = account.claim(db, said.name, said.password, now)
    except account.AlreadyClaimed as error:
        raise HTTPException(status_code=409, detail="This goodfood already has an owner.") from error
    _start(request, response, account.open_session(db, owner, now))
    return State.of(owner, signed_in=True)


@router.post("/session")
def sign_in(said: SignIn, request: Request, response: Response, db: DbSession, now: Now) -> State:
    """Sign in with the password. A handful of wrong ones from one address and it has to wait."""
    attempts: account.Attempts = request.app.state.attempts
    who = request.client.host if request.client else "unknown"
    if not attempts.allowed(who, now):
        raise HTTPException(status_code=429, detail="Too many wrong passwords. Wait a few minutes.")
    owner = account.check(db, said.password)
    if owner is None:
        attempts.failed(who, now)
        raise HTTPException(status_code=401, detail="That is not the password.")
    attempts.succeeded(who)
    _start(request, response, account.open_session(db, owner, now))
    return State.of(owner, signed_in=True)


@router.delete("/session", status_code=204)
def sign_out(request: Request, response: Response, db: DbSession) -> None:
    account.close_session(db, request.cookies.get(account.COOKIE))
    response.delete_cookie(account.COOKIE, path="/")
