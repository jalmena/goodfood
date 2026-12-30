from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from conftest import OWNER, MakeClient
from goodfood import account
from goodfood.db.models import Account, AuthSession

MADRID = ZoneInfo("Europe/Madrid")
PROTECTED = ("/api/v1/carta", "/api/v1/pantry", "/api/v1/foods", "/api/v1/dishes/red-lentil-dal")


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, 12, tzinfo=MADRID)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def unclaimed(make_client: MakeClient, clock: Clock) -> TestClient:
    """A goodfood as it starts: nobody has claimed it."""
    return make_client(clock=clock, signed_in=False)


def test_a_new_goodfood_belongs_to_nobody_and_shows_nothing(unclaimed: TestClient) -> None:
    assert unclaimed.get("/api/v1/account").json() == {"claimed": False, "signed_in": False, "name": None}
    for path in PROTECTED:
        assert unclaimed.get(path).status_code == 401, path
    assert unclaimed.post("/api/v1/pantry/egg/bought", json={}).status_code == 401
    assert unclaimed.get("/healthz").status_code == 200  # whoever watches the server needs no account


def test_the_first_visitor_claims_it_and_is_signed_in(unclaimed: TestClient) -> None:
    claimed = unclaimed.post("/api/v1/account/claim", json=OWNER)
    assert claimed.json() == {"claimed": True, "signed_in": True, "name": "Ana"}
    for path in PROTECTED:
        assert unclaimed.get(path).status_code == 200, path
    assert unclaimed.get("/api/v1/account").json()["name"] == "Ana"


def test_nobody_can_claim_it_a_second_time(unclaimed: TestClient, make_client: MakeClient) -> None:
    unclaimed.post("/api/v1/account/claim", json=OWNER)
    late = make_client(signed_in=False)
    assert late.get("/api/v1/account").json() == {"claimed": True, "signed_in": False, "name": None}
    assert (
        late.post("/api/v1/account/claim", json={"name": "Otro", "password": "otra contraseña larga"}).status_code
        == 409
    )
    assert late.get("/api/v1/carta").status_code == 401


def test_the_database_itself_refuses_a_second_account(db: Session, clock: Clock) -> None:
    account.claim(db, "Ana", "una contraseña larga", clock.now)
    with pytest.raises(account.AlreadyClaimed):
        account.claim(db, "Otro", "otra contraseña larga", clock.now)
    db.add(Account(name="Otro", password_hash="x", created_at=clock.now))
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize(
    "claim", [{"name": "Ana", "password": "corta"}, {"name": "", "password": "una contraseña larga"}]
)
def test_a_claim_needs_a_name_and_a_password_of_some_length(unclaimed: TestClient, claim: dict[str, str]) -> None:
    assert unclaimed.post("/api/v1/account/claim", json=claim).status_code == 422
    assert unclaimed.get("/api/v1/account").json()["claimed"] is False


def test_signing_in_takes_the_password_and_signing_out_ends_it(unclaimed: TestClient, make_client: MakeClient) -> None:
    unclaimed.post("/api/v1/account/claim", json=OWNER)
    phone = make_client(signed_in=False)
    assert phone.post("/api/v1/account/session", json={"password": "no es esta"}).status_code == 401
    assert phone.get("/api/v1/carta").status_code == 401

    assert phone.post("/api/v1/account/session", json={"password": OWNER["password"]}).json()["signed_in"] is True
    assert phone.get("/api/v1/carta").status_code == 200

    assert phone.delete("/api/v1/account/session").status_code == 204
    assert phone.get("/api/v1/carta").status_code == 401
    assert unclaimed.get("/api/v1/carta").status_code == 200  # the other browser is still signed in


def test_neither_the_password_nor_the_session_token_is_stored(unclaimed: TestClient, db: Session) -> None:
    unclaimed.post("/api/v1/account/claim", json=OWNER)
    token = unclaimed.cookies[account.COOKIE]
    owner = db.scalars(select(Account)).one()
    assert owner.password_hash.startswith("$argon2id$") and OWNER["password"] not in owner.password_hash
    stored = db.scalars(select(AuthSession)).one()
    assert stored.token_hash != token and len(stored.token_hash) == 64


def test_the_cookie_is_out_of_reach_of_scripts_and_marked_secure_behind_https(unclaimed: TestClient) -> None:
    plain = unclaimed.post("/api/v1/account/claim", json=OWNER).headers["set-cookie"]
    assert "HttpOnly" in plain and "SameSite=lax" in plain and "Secure" not in plain

    unclaimed.delete("/api/v1/account/session")
    behind_proxy = unclaimed.post(
        "/api/v1/account/session", json={"password": OWNER["password"]}, headers={"X-Forwarded-Proto": "https"}
    ).headers["set-cookie"]
    assert "Secure" in behind_proxy


def test_a_session_left_unused_for_months_ends_and_so_does_any_after_a_year(
    unclaimed: TestClient, clock: Clock
) -> None:
    unclaimed.post("/api/v1/account/claim", json=OWNER)
    clock.now += timedelta(days=80)
    assert unclaimed.get("/api/v1/carta").status_code == 200  # used now and then, it stays alive
    clock.now += timedelta(days=80)
    assert unclaimed.get("/api/v1/carta").status_code == 200
    clock.now += timedelta(days=91)
    assert unclaimed.get("/api/v1/carta").status_code == 401  # three months without a visit

    unclaimed.post("/api/v1/account/session", json={"password": OWNER["password"]})
    for _ in range(5):
        clock.now += timedelta(days=80)
        still = unclaimed.get("/api/v1/carta").status_code
    assert still == 401  # used all along, and a year has gone by


def test_a_handful_of_wrong_passwords_and_the_address_has_to_wait(unclaimed: TestClient, clock: Clock) -> None:
    unclaimed.post("/api/v1/account/claim", json=OWNER)
    unclaimed.delete("/api/v1/account/session")
    for _ in range(account.ATTEMPTS):
        assert unclaimed.post("/api/v1/account/session", json={"password": "no es esta"}).status_code == 401
    assert unclaimed.post("/api/v1/account/session", json={"password": OWNER["password"]}).status_code == 429

    clock.now += account.ATTEMPTS_WINDOW + timedelta(seconds=1)
    assert unclaimed.post("/api/v1/account/session", json={"password": OWNER["password"]}).status_code == 200


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 200),  # not a browser: no cookie of ours unless somebody gave it one
        ({"Sec-Fetch-Site": "same-origin"}, 200),
        ({"Sec-Fetch-Site": "none"}, 200),  # typed into the address bar, or the installed app
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Sec-Fetch-Site": "same-site"}, 403),  # another name under the same home domain is still another site
        ({"Origin": "http://127.0.0.1:8080"}, 200),
        ({"Origin": "https://evil.example.com"}, 403),
    ],
)
def test_only_goodfood_s_own_pages_can_change_anything(
    make_client: MakeClient, headers: dict[str, str], status: int
) -> None:
    kitchen = make_client()
    assert kitchen.post("/api/v1/pantry/egg/bought", json={}, headers=headers).status_code == status
    assert (
        kitchen.get("/api/v1/pantry", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200
    )  # reading is not changing
