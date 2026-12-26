import time

import pytest
from fastapi.testclient import TestClient

from traffic_controller.config import AppConfig
from traffic_controller.main import create_app, parse_config
from traffic_controller.shared.clock import SystemClock
from traffic_controller.simulation.demo import DemoTraffic


def make_client(tmp_path, demo):
    config = AppConfig(
        database_path=tmp_path / "h.db", tick_seconds=3600, demo=demo
    )
    return TestClient(
        create_app(config, SystemClock()), base_url="http://127.0.0.1"
    )


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/", "text/html"),
        ("/style.css", "text/css"),
        ("/app.js", "text/javascript"),
        ("/intersection.js", "text/javascript"),
        ("/labels.js", "text/javascript"),
        ("/alerts.js", "text/javascript"),
        ("/comparison.js", "text/javascript"),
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
    change = {
        "profile": "overload",
        "sensors_connected": False,
        "blocked_approach": "north",
    }
    with make_client(tmp_path, demo=True) as client:
        assert client.get("/demo").json() == {
            "profile": "balanced",
            "sensors_connected": True,
            "blocked_approach": None,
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


def test_demo_traffic_runs_with_the_app_and_stops_with_it(
    tmp_path, monkeypatch
):
    steps = []
    monkeypatch.setattr("traffic_controller.simulation.demo._STEP_SECONDS", 0)
    monkeypatch.setattr(DemoTraffic, "step", lambda self: steps.append(1))

    with make_client(tmp_path, demo=True) as client:
        deadline = time.monotonic() + 5
        while not steps and time.monotonic() < deadline:
            client.get("/health")

    assert steps


def test_browser_checks_for_a_newer_page_every_time(tmp_path):
    with make_client(tmp_path, demo=False) as client:
        first = client.get("/app.js")
        again = client.get(
            "/app.js", headers={"if-none-match": first.headers["etag"]}
        )

    assert first.headers["cache-control"] == "no-cache"
    assert again.status_code == 304


def test_comparison_shows_both_intersections(tmp_path):
    with make_client(tmp_path, demo=True) as client:
        client.app.state.system.demo.step()
        comparison = client.get("/demo/comparison").json()

    stats = {"waiting", "passed", "average_wait"}
    assert set(comparison["smart_stats"]) == stats
    assert set(comparison["fixed_stats"]) == stats
    assert comparison["fixed"]["stage"] == "all_red"
    assert comparison["fixed"]["lights"]["north"]["left"] == "red"
    assert comparison["fixed"]["vehicles"].keys() == {
        "north",
        "east",
        "south",
        "west",
    }
