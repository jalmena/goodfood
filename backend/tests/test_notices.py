"""Notices: at most one a day, only when it helps, sent to an address the operator gives."""

import json
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from conftest import Clock, MakeClient
from goodfood import app as app_module
from goodfood import backup, notices
from goodfood.config import Settings
from goodfood.menu import Dish, Menu, Urgent
from goodfood.shopping import ShoppingList

MADRID = ZoneInfo("Europe/Madrid")
HOOK = "http://homeassistant.local:8123/api/webhook/goodfood-test"
#: Half past ten in the morning: past the hour at which goodfood looks whether there is something to say.
MORNING = datetime(2026, 12, 1, 10, 30, tzinfo=MADRID)
#: Cupboards that hold many days of menu, so that no trip is worth making.
FULL = (
    "macaroni",
    "canned-tuna",
    "fried-tomato",
    "onion",
    "chickpeas",
    "crushed-tomato",
    "round-rice",
    "egg",
    "garlic",
    "potato",
    "white-beans",
    "lemon",
)
#: Next to nothing: a day of menu at most.
BARE = ("macaroni", "canned-tuna", "fried-tomato", "onion")


@pytest.fixture
def clock() -> Clock:
    return Clock(MORNING)


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """What goodfood posted, in order. Nothing leaves the test."""
    posted: list[dict[str, Any]] = []

    def post(url: str, payload: dict[str, Any]) -> None:
        assert url == HOOK
        posted.append(payload)

    monkeypatch.setattr(notices, "post", post)
    return posted


@pytest.fixture
def home(make_client: MakeClient, clock: Clock) -> TestClient:
    return make_client(clock=clock, timezone="Europe/Madrid", notify_url=HOOK, public_url="https://food.example.home")


def stock(home: TestClient, foods: tuple[str, ...]) -> None:
    seen = [{"food_id": food, "level": "plenty"} for food in foods]
    assert home.post("/api/v1/pantry/review", json={"seen": seen}).status_code == 200


def look(home: TestClient, clock: Clock) -> notices.Notice | None:
    return notices.look(home.app.state, clock.now)  # type: ignore[attr-defined]


def test_there_is_nothing_to_say_to_a_home_that_is_well(home: TestClient, clock: Clock, sent: list[Any]) -> None:
    # Full cupboards and something fresh that still keeps for two days: no trip to make, nothing to hurry for.
    stock(home, (*FULL, "spinach"))
    assert home.get("/api/v1/shopping").json()["worth"] is False  # what the test stands on

    clock.now = MORNING.replace(hour=9, minute=59)
    assert look(home, clock) is None  # and before the hour, nothing is even looked at
    clock.now = MORNING
    assert look(home, clock) is None
    assert sent == []
    assert home.get("/api/v1/notices").json() == {"on": True, "hour": 10, "last": None}


def test_a_home_running_out_of_menu_is_told_once_and_not_again_for_three_days(
    home: TestClient, clock: Clock, sent: list[dict[str, Any]]
) -> None:
    stock(home, BARE)
    listed = home.get("/api/v1/shopping").json()
    assert listed["worth"] is True

    said = look(home, clock)
    assert said is not None and said.kind == "trip"
    assert sent == [
        {
            "title": "goodfood",
            "message": f"{listed['says']} La lista ya está hecha.",
            "kind": "trip",
            "path": "/shopping",
            "url": "https://food.example.home/shopping",
        }
    ]
    assert "Toca compra" in sent[0]["message"]

    clock.now = MORNING + timedelta(hours=5)
    assert look(home, clock) is None  # one a day
    for days in (1, 2):
        clock.now = MORNING + timedelta(days=days)
        assert look(home, clock) is None  # said the day before yesterday: it would be a nag
    clock.now = MORNING + timedelta(days=3)
    assert look(home, clock) is not None and len(sent) == 2

    last = home.get("/api/v1/notices").json()["last"]
    assert (last["day"], last["sent"]) == ("2026-12-04", True) and "Toca compra" in last["message"]


def test_food_that_will_not_keep_past_tomorrow_is_named_with_a_dish_for_it(
    home: TestClient, clock: Clock, sent: list[dict[str, Any]]
) -> None:
    stock(home, (*FULL, "spinach"))
    spinach = next(item for item in home.get("/api/v1/pantry").json() if item["food"]["id"] == "spinach")
    clock.now = MORNING + timedelta(days=spinach["belief"]["days_left"] - 1)
    assert home.get("/api/v1/shopping").json()["worth"] is False

    said = look(home, clock)
    assert said is not None and said.kind == "soon"
    assert sent[0]["message"].startswith("Las espinacas aguantan hasta mañana. En la carta: ")
    assert sent[0]["message"].endswith(" min.") and sent[0]["path"].startswith("/dishes/")


def test_what_will_not_keep_is_said_plainly_whatever_else_the_dish_has_to_say() -> None:
    day = MORNING.date()
    no_backups = backup.Status(on=False)
    no_trip = ShoppingList(
        day=day, days=6, fresh_days=2, days_after=6, worth=False, says="", dishes=[], lines=[], pantry_known=True
    )

    def menu_with(days_left: int, keeps: str) -> Menu:
        # On the menu the dish leads with the better news, that the food came today, and with what it changes.
        dish = Dish(
            id="chickpeas-with-spinach",
            name="Garbanzos con espinacas",
            hands_on_min=15,
            reason="Las espinacas son de hoy. Con 1 cambio",
            soon=True,
            urgent=Urgent(days_left=days_left, says=keeps),
        )
        return Menu(day=day, days=6, fresh_days=2, pantry_days=4, season=[], dishes=[dish])

    tomorrow = menu_with(1, "Las espinacas aguantan hasta mañana")
    said = notices.worth_saying(no_backups, no_trip, tomorrow)
    assert said is not None and (said.kind, said.path) == ("soon", "/dishes/chickpeas-with-spinach")
    assert said.message == "Las espinacas aguantan hasta mañana. En la carta: Garbanzos con espinacas, 15 min."

    assert notices.worth_saying(no_backups, no_trip, tomorrow, resting={"soon"}) is None  # said lately
    thursday = menu_with(2, "Las espinacas aguantan hasta el jueves")
    assert notices.worth_saying(no_backups, no_trip, thursday) is None  # two days is time enough


def test_backups_that_are_not_being_made_come_before_anything_else(
    home: TestClient, clock: Clock, sent: list[dict[str, Any]]
) -> None:
    stock(home, BARE)
    home.app.state.backup_failed = True  # type: ignore[attr-defined]

    said = look(home, clock)
    assert said is not None and (said.kind, said.path) == ("backup", "/settings")
    assert sent[0]["message"] == "No consigo hacer la copia de seguridad. Mira el registro del servidor."

    clock.now = MORNING + timedelta(days=1)
    said = look(home, clock)
    assert said is not None and said.kind == "trip"  # the backups were said yesterday; today it is the turn of the trip


def test_a_notice_that_could_not_be_delivered_is_tried_again_the_same_day(
    home: TestClient, clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    stock(home, BARE)
    tries: list[str] = []

    def down(url: str, payload: dict[str, Any]) -> None:
        tries.append(payload["kind"])
        if len(tries) == 1:
            raise notices.NoticeError("connection refused")

    monkeypatch.setattr(notices, "post", down)
    assert look(home, clock) is None
    assert home.get("/api/v1/notices").json()["last"]["sent"] is False

    clock.now = MORNING + timedelta(minutes=15)
    assert look(home, clock) is not None
    assert tries == ["trip", "trip"] and home.get("/api/v1/notices").json()["last"]["sent"] is True
    clock.now = MORNING + timedelta(minutes=30)
    assert look(home, clock) is None and len(tries) == 2


def test_a_notice_can_be_tried_out_at_any_hour_and_does_not_count_as_the_day_s(
    home: TestClient, clock: Clock, sent: list[dict[str, Any]]
) -> None:
    stock(home, BARE)
    clock.now = MORNING.replace(hour=8)
    tried = home.post("/api/v1/notices/test", json={})
    assert tried.status_code == 200 and tried.json() == {"sent": True}
    assert (sent[0]["kind"], sent[0]["path"]) == ("test", "/")
    assert sent[0]["message"] == "Así te llegarán mis avisos. Como mucho, uno al día."

    clock.now = MORNING
    said = look(home, clock)
    assert said is not None and said.kind == "trip"


def test_a_notice_tried_that_does_not_go_out_says_whose_silence_it_was(
    home: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def nobody(url: str, payload: dict[str, Any]) -> None:
        raise notices.Unanswered("connection refused")

    monkeypatch.setattr(notices, "post", nobody)
    assert home.post("/api/v1/notices/test", json={}).status_code == 504  # nobody at the address

    def turned_away(url: str, payload: dict[str, Any]) -> None:
        raise notices.NoticeError("the address answered 405")

    monkeypatch.setattr(notices, "post", turned_away)
    assert home.post("/api/v1/notices/test", json={}).status_code == 502  # somebody, who would not take it


def test_without_an_address_there_are_no_notices(make_client: MakeClient, clock: Clock, sent: list[Any]) -> None:
    quiet = make_client(clock=clock, timezone="Europe/Madrid")
    stock(quiet, BARE)
    assert notices.look(quiet.app.state, clock.now) is None and sent == []  # type: ignore[attr-defined]
    assert quiet.get("/api/v1/notices").json() == {"on": False, "hour": 10, "last": None}
    assert quiet.post("/api/v1/notices/test", json={}).status_code == 409


def test_a_goodfood_nobody_owns_has_nobody_to_tell(make_client: MakeClient, clock: Clock, sent: list[Any]) -> None:
    unclaimed = make_client(clock=clock, signed_in=False, timezone="Europe/Madrid", notify_url=HOOK)
    assert notices.look(unclaimed.app.state, clock.now) is None and sent == []  # type: ignore[attr-defined]
    assert unclaimed.get("/api/v1/notices").status_code == 401


@pytest.mark.parametrize("wrong", ["ftp://example.home/notices", "homeassistant.local/api/webhook/x", " "])
def test_the_address_for_notices_is_a_web_address(wrong: str) -> None:
    with pytest.raises(ValidationError):
        Settings(notify_url=wrong)


@pytest.fixture
def listening() -> Iterator[tuple[str, list[dict[str, Any]]]]:
    """Something that takes a POST, as Home Assistant would, on this machine and for this test alone."""
    taken: list[dict[str, Any]] = []

    class Taker(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            taken.append({"path": self.path, "type": self.headers["Content-Type"], "json": json.loads(body)})
            self.send_response(500 if self.path == "/broken" else 200)
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Taker)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", taken
    server.shutdown()
    server.server_close()


def test_a_notice_is_one_post_with_its_words_in_it(listening: tuple[str, list[dict[str, Any]]]) -> None:
    address, taken = listening
    notices.post(f"{address}/api/webhook/goodfood", {"title": "goodfood", "message": "Toca compra."})
    said = {"title": "goodfood", "message": "Toca compra."}
    assert taken == [{"path": "/api/webhook/goodfood", "type": "application/json", "json": said}]

    with pytest.raises(notices.NoticeError) as turned_away:
        notices.post(f"{address}/broken", said)  # it answered, and not that it took it
    assert not isinstance(turned_away.value, notices.Unanswered)
    nobody = address.rsplit(":", 1)[0] + ":9"
    with pytest.raises(notices.Unanswered):
        notices.post(f"{nobody}/api/webhook/goodfood", said)  # nobody there at all


def wait_for(happened: Callable[[], bool], seconds: float = 10) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if happened():
            return True
        time.sleep(0.02)
    return False


def test_the_server_looks_by_itself(
    make_client: MakeClient, clock: Clock, sent: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(app_module, "FIRST_LOOK", 0.02)
    monkeypatch.setattr(app_module, "LOOK_EVERY", 0.02)
    clock.now = MORNING.replace(hour=9)  # before the hour: the server looks, and has nothing to do yet
    home = make_client(clock=clock, timezone="Europe/Madrid", notify_url=HOOK, backups=False)
    stock(home, BARE)

    clock.now = MORNING
    assert wait_for(lambda: len(sent) == 1)
    time.sleep(0.2)
    assert [one["kind"] for one in sent] == ["trip"]  # and it goes on looking without saying it twice
