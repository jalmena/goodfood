from pathlib import Path

import pytest

from conftest import MakeClient
from goodfood.app import host_is_private


def test_health(make_client: MakeClient) -> None:
    answer = make_client().get("/healthz")
    assert answer.status_code == 200
    assert answer.json()["status"] == "ok"


def test_the_carta_is_a_sample_with_what_spoils_first_marked(make_client: MakeClient) -> None:
    carta = make_client().get("/api/v1/carta").json()
    assert carta["sample"] is True
    assert carta["guest"] == "Ana"
    assert carta["guest_eats"] is False
    assert carta["days"] == carta["fresh_days"] + carta["pantry_days"]
    assert [dish["soon"] for dish in carta["dishes"]][:2] == [True, True]
    assert all(0 <= dish["have"] <= 1 for dish in carta["dishes"])


def test_when_the_guest_eats_no_dish_has_meat_or_fish(make_client: MakeClient) -> None:
    carta = make_client().get("/api/v1/carta", params={"guest": "true"}).json()
    assert carta["guest_eats"] is True
    names = " ".join(dish["name"].lower() for dish in carta["dishes"])
    assert "pollo" not in names and "merluza" not in names


def test_the_guest_is_named_by_the_operator_not_by_the_code(make_client: MakeClient) -> None:
    carta = make_client(sample_guest="Luz").get("/api/v1/carta").json()
    assert carta["guest"] == "Luz"
    assert any("Luz" in dish["reason"] for dish in carta["dishes"])


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "192.168.0.10", "10.0.0.7", "[::1]", "nas.local"])
def test_private_hosts_are_recognised(host: str) -> None:
    assert host_is_private(host)


@pytest.mark.parametrize("host", ["example.com", "goodfood.example.home", "8.8.8.8", ""])
def test_public_hosts_are_not_private(host: str) -> None:
    assert not host_is_private(host)


def test_a_name_the_server_was_not_given_is_refused(make_client: MakeClient) -> None:
    answer = make_client().get("/healthz", headers={"Host": "rebind.example.com"})
    assert answer.status_code == 421


def test_a_listed_name_is_accepted_with_or_without_a_port(make_client: MakeClient) -> None:
    listed = make_client(allowed_hosts="goodfood.example.home, other.example.home")
    assert listed.get("/healthz", headers={"Host": "goodfood.example.home"}).status_code == 200
    assert listed.get("/healthz", headers={"Host": "GoodFood.example.home:8443"}).status_code == 200


def test_the_frontend_is_served_and_nothing_outside_it(make_client: MakeClient, tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text("<title>goodfood</title>")
    (site / "assets" / "app.js").write_text("console.log('carta')")
    (tmp_path / "secret.txt").write_text("not for the web")
    served = make_client(static_dir=site)

    assert "goodfood" in served.get("/").text
    assert "goodfood" in served.get("/despensa").text  # a route the frontend handles itself
    assert "carta" in served.get("/assets/app.js").text
    assert "not for the web" not in served.get("/%2e%2e/secret.txt").text
    assert "not for the web" not in served.get("/assets/%2e%2e/%2e%2e/secret.txt").text
    assert served.get("/api/v1/nothing").status_code == 404


def test_a_font_is_served_as_a_font_where_the_host_cannot_name_it(
    make_client: MakeClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The container has no MIME database, and Python's own table does not know woff2."""
    monkeypatch.setattr("starlette.responses.guess_type", lambda *_: (None, None))
    site = tmp_path / "site"
    (site / "fonts").mkdir(parents=True)
    (site / "index.html").write_text("<title>goodfood</title>")
    (site / "fonts" / "besley.woff2").write_bytes(b"wOF2")

    answer = make_client(static_dir=site).get("/fonts/besley.woff2")
    assert answer.headers["content-type"] == "font/woff2"
