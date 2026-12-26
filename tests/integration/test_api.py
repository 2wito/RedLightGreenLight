import pytest
from fastapi.testclient import TestClient

from traffic_controller.config import AppConfig
from traffic_controller.main import create_app
from traffic_controller.shared.clock import SystemClock

APPROACHES = ("north", "east", "south", "west")
EMPTY = {
    approach: {"through": 0, "left": 0, "right": 0} for approach in APPROACHES
}
EAST_WEST = EMPTY | {
    "east": {"through": 8, "left": 0, "right": 0},
    "west": {"through": 8, "left": 0, "right": 0},
}
LOCAL = "http://127.0.0.1"
AMBULANCE = {"vehicle_id": "a-1", "approach": "north", "turn": "left"}


class FakeClock(SystemClock):
    def __init__(self):
        self.time = -3.0  # the 5s startup clearance ends at t=2

    def now(self):
        return self.time


class Intersection:
    """Drives the app one second at a time. Its own loop stays asleep."""

    def __init__(self, client, clock):
        self.client = client
        self.clock = clock

    def advance(self, seconds, reading=None):
        for _ in range(seconds):
            self.clock.time += 1
            if reading:
                response = self.client.post("/readings", json=reading)
                assert response.status_code == 202
            self.client.app.state.system.loop.step()
        return self.client.get("/state").json()


@pytest.fixture
def config(tmp_path):
    return AppConfig(database_path=tmp_path / "history.db", tick_seconds=3600)


@pytest.fixture
def intersection(config):
    clock = FakeClock()
    with TestClient(create_app(config, clock), base_url=LOCAL) as client:
        yield Intersection(client, clock)


def test_state_is_available_immediately_and_starts_all_red(intersection):
    state = intersection.client.get("/state").json()

    assert state["stage"] == "all_red"
    assert state["mode"] == "fixed"
    assert state["phase"] is None
    assert state["vehicles"] is None
    assert state["loads"] is None
    assert state["lights"]["north"]["through"] == "red"


def test_readings_lead_to_a_smart_decision(intersection):
    state = intersection.advance(40, EAST_WEST)

    assert state["mode"] == "smart"
    assert state["phase"] == "ew_through"
    assert state["lights"]["east"]["through"] == "green"
    assert state["lights"]["north"]["through"] == "red"
    assert state["vehicles"] == EAST_WEST
    assert state["loads"]["north"] == 0
    assert state["loads"]["east"] >= 8


def test_state_reports_missing_sensors(intersection):
    assert intersection.advance(4)["alerts"] == []

    (alert,) = intersection.advance(3)["alerts"]
    assert alert == {
        "kind": "sensors_lost",
        "seconds": 7,
        "approach": None,
        "turn": None,
    }
    assert intersection.advance(5, EMPTY)["alerts"] == []


def test_state_reports_a_lane_that_does_not_move(intersection):
    # The reported queue never gets shorter, although it gets green.
    alerts = intersection.advance(200, EAST_WEST)["alerts"]

    assert {(a["kind"], a["approach"], a["turn"]) for a in alerts} == {
        ("traffic_stalled", "east", "through"),
        ("traffic_stalled", "west", "through"),
    }


def test_state_tells_what_comes_next_and_for_how_long(intersection):
    state = intersection.advance(8)
    assert (state["stage"], state["next_phase"]) == ("green", None)
    assert state["stage_seconds"] == 3  # green started at t=2

    state = intersection.advance(18)
    assert (state["stage"], state["next_phase"]) == ("yellow", "ns_left")


def test_silent_sensors_lead_to_the_fixed_mode(intersection):
    intersection.advance(40, EAST_WEST)
    state = intersection.advance(6)

    assert state["mode"] == "fixed"
    assert state["vehicles"] is None


@pytest.mark.parametrize(
    "reading",
    [
        {},
        {k: v for k, v in EMPTY.items() if k != "west"},
        EMPTY | {"north": {"through": -1, "left": 0, "right": 0}},
        EMPTY | {"north": {"through": 1.5, "left": 0, "right": 0}},
        EMPTY | {"north": {"through": "1", "left": 0, "right": 0}},
        EMPTY | {"north": {"through": 1, "left": 0}},
        EMPTY | {"up": {"through": 1, "left": 0, "right": 0}},
    ],
)
def test_malformed_readings_are_rejected(intersection, reading):
    response = intersection.client.post("/readings", json=reading)

    assert response.status_code == 422


def test_emergency_from_report_to_clearance(intersection):
    client = intersection.client
    intersection.advance(40, EAST_WEST)

    assert client.post("/emergencies", json=AMBULANCE).status_code == 201
    state = intersection.advance(13, EAST_WEST)
    assert state["mode"] == "emergency"
    assert state["emergencies"] == [AMBULANCE]
    assert state["lights"]["north"]["left"] == "green"

    assert client.delete("/emergencies/a-1").status_code == 204
    state = intersection.advance(13, EAST_WEST)
    assert state["phase"] == "ew_through"
    assert state["emergencies"] == []


def test_repeated_emergency_report_is_accepted_without_a_duplicate(
    intersection,
):
    client = intersection.client

    assert client.post("/emergencies", json=AMBULANCE).status_code == 201
    assert client.post("/emergencies", json=AMBULANCE).status_code == 200
    assert client.get("/state").json()["emergencies"] == [AMBULANCE]


def test_clearing_an_unknown_emergency_is_not_found(intersection):
    assert intersection.client.delete("/emergencies/x").status_code == 404


@pytest.mark.parametrize(
    "change", [{"vehicle_id": ""}, {"approach": "up"}, {"turn": "back"}]
)
def test_malformed_emergency_is_rejected(intersection, change):
    response = intersection.client.post("/emergencies", json=AMBULANCE | change)

    assert response.status_code == 422


def test_decisions_are_listed_newest_first(intersection):
    intersection.advance(60)

    decisions = intersection.client.get("/decisions?limit=2").json()

    assert [item["phase"] for item in decisions] == ["ew_through", "ns_left"]
    assert decisions[0]["reason"] == "fixed_cycle"
    assert decisions[0]["decided_at"] > decisions[1]["decided_at"]


@pytest.mark.parametrize("limit", [0, 501, "many"])
def test_decision_limit_is_checked(intersection, limit):
    response = intersection.client.get(f"/decisions?limit={limit}")

    assert response.status_code == 422


def test_broken_database_affects_only_the_history(tmp_path):
    config = AppConfig(
        database_path=tmp_path / "missing" / "history.db", tick_seconds=3600
    )
    clock = FakeClock()
    with TestClient(create_app(config, clock), base_url=LOCAL) as client:
        state = Intersection(client, clock).advance(5)

        assert state["stage"] == "green"
        assert client.get("/decisions").status_code == 503


def test_health_reports_sensors_and_a_stalled_loop(intersection):
    client = intersection.client
    assert client.get("/health").json() == {
        "status": "degraded",
        "loop_alive": True,
        "sensors_healthy": False,
    }

    intersection.advance(5, EMPTY)
    assert client.get("/health").json()["status"] == "ok"

    intersection.clock.time += 100_000
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["status"] == "down"


def test_shutdown_leaves_all_lights_red(config):
    clock = FakeClock()
    with TestClient(create_app(config, clock), base_url=LOCAL) as client:
        assert Intersection(client, clock).advance(5)["stage"] == "green"
        system = client.app.state.system

    assert system.signals.current.stage.value == "all_red"


def test_decision_limits_at_the_edges(intersection):
    client = intersection.client
    intersection.advance(1500)

    assert len(client.get("/decisions").json()) == 50
    assert len(client.get("/decisions?limit=1").json()) == 1
    assert client.get("/decisions?limit=500").status_code == 200
