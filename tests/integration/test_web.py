import pytest
from fastapi.testclient import TestClient

from traffic_controller.config import AppConfig
from traffic_controller.main import create_app, parse_config
from traffic_controller.shared.clock import SystemClock


def make_client(tmp_path, demo):
    config = AppConfig(
        database_path=tmp_path / "h.db", tick_seconds=3600, demo=demo
    )
    return TestClient(create_app(config, SystemClock()))


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/", "text/html"),
        ("/style.css", "text/css"),
        ("/app.js", "text/javascript"),
        ("/intersection.js", "text/javascript"),
        ("/labels.js", "text/javascript"),
    ],
)
def test_page_files_are_served(tmp_path, path, content_type):
    with make_client(tmp_path, demo=False) as client:
        response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)


def test_demo_is_off_by_default(tmp_path):
    assert not AppConfig().demo
    with make_client(tmp_path, demo=False) as client:
        assert client.get("/demo").status_code == 404


def test_demo_can_be_controlled(tmp_path):
    change = {"profile": "overload", "sensors_connected": False}
    with make_client(tmp_path, demo=True) as client:
        assert client.get("/demo").json() == {
            "profile": "balanced",
            "sensors_connected": True,
        }
        assert client.put("/demo", json=change).json() == change
        assert client.get("/demo").json() == change

        wrong = change | {"profile": "flying cars"}
        assert client.put("/demo", json=wrong).status_code == 422
        assert client.get("/demo").json() == change


def test_demo_flag_turns_the_demo_on(monkeypatch):
    monkeypatch.delenv("TRAFFIC_CONFIG", raising=False)

    assert parse_config(["--demo"]).demo
    assert not parse_config([]).demo


def test_port_can_be_chosen(monkeypatch):
    monkeypatch.delenv("TRAFFIC_CONFIG", raising=False)

    assert parse_config([]).port == 8000
    assert parse_config(["--port", "8010"]).port == 8010
