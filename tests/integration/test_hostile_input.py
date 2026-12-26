"""Bad values, injection attempts and floods sent to the API."""

import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from traffic_controller.config import AppConfig
from traffic_controller.main import create_app
from traffic_controller.shared.clock import SystemClock

JSON = {"content-type": "application/json"}
READING = (
    '{"north": {"through": %s, "left": 0, "right": 0},'
    ' "east": {"through": 0, "left": 0, "right": 0},'
    ' "south": {"through": 0, "left": 0, "right": 0},'
    ' "west": {"through": 0, "left": 0, "right": 0}}'
)
INJECTIONS = [
    "'; DROP TABLE decisions;--",
    '" OR 1=1 --',
    "1; DELETE FROM decisions",
    "<script>alert(1)</script>",
]


@pytest.fixture
def database(tmp_path):
    return tmp_path / "history.db"


@pytest.fixture
def client(database):
    config = AppConfig(database_path=database, tick_seconds=3600)
    app = create_app(config, SystemClock())
    with TestClient(
        app, base_url="http://127.0.0.1", raise_server_exceptions=False
    ) as client:
        yield client


def emergency(vehicle_id):
    return {"vehicle_id": vehicle_id, "approach": "north", "turn": "left"}


@pytest.mark.parametrize(
    "value",
    ["NaN", "Infinity", "-Infinity", "1e400", "-1", "1.5", "true", '"5"', "{}"],
)
def test_impossible_numbers_are_rejected_cleanly(client, value):
    response = client.post("/readings", content=READING % value, headers=JSON)

    assert response.status_code == 422


@pytest.mark.parametrize(
    "body",
    ["", "null", "[]", "{", "[" * 100_000, b"\xff\xfe", READING % ("9" * 5000)],
    ids=["empty", "null", "list", "cut", "deep", "encoding", "huge number"],
)
def test_broken_bodies_are_rejected_cleanly(client, body):
    response = client.post("/readings", content=body, headers=JSON)

    assert response.status_code in {400, 422}


@pytest.mark.parametrize(
    "vehicle_id",
    [*INJECTIONS, "", " ", "a/b", "..", "%2F", "a b", "\x00", "a\n", "x" * 65],
)
def test_unsafe_vehicle_ids_are_rejected(client, vehicle_id):
    response = client.post("/emergencies", json=emergency(vehicle_id))

    assert response.status_code == 422
    assert client.get("/state").json()["emergencies"] == []


def test_broken_unicode_is_rejected_cleanly(client):
    body = r'{"vehicle_id": "\ud800", "approach": "north", "turn": "left"}'

    response = client.post("/emergencies", content=body, headers=JSON)

    assert response.status_code == 422


@pytest.mark.parametrize("vehicle_id", ["a", "AMB-12_b", "x" * 64])
def test_every_accepted_vehicle_can_be_cleared(client, vehicle_id):
    created = client.post("/emergencies", json=emergency(vehicle_id))

    assert created.status_code == 201
    assert client.delete(f"/emergencies/{vehicle_id}").status_code == 204


def test_flood_of_emergencies_is_limited(client):
    codes = [
        client.post("/emergencies", json=emergency(f"v{i}")).status_code
        for i in range(30)
    ]

    assert codes == [201] * 20 + [429] * 10
    assert client.post("/emergencies", json=emergency("v0")).status_code == 200
    client.delete("/emergencies/v0")
    assert client.post("/emergencies", json=emergency("v30")).status_code == 201


@pytest.mark.parametrize("text", INJECTIONS)
def test_injection_through_the_query_changes_nothing(client, database, text):
    before = client.get("/decisions").json()

    assert client.get("/decisions", params={"limit": text}).status_code == 422
    client.delete(f"/emergencies/{text}")

    assert len(before) == 1
    assert client.get("/decisions").json() == before
    with closing(sqlite3.connect(database)) as connection:
        tables = connection.execute("SELECT name FROM sqlite_master").fetchall()
    assert tables == [("decisions",)]


@pytest.mark.parametrize(
    "path", ["/%2e%2e/main.py", "/..%5cmain.py", "/%2e%2e%2fconfig.py"]
)
def test_source_files_cannot_be_downloaded(client, path):
    assert client.get(path).status_code == 404


def test_other_websites_cannot_send_commands(client):
    # Browsers send this content type to other sites without asking first.
    response = client.post(
        "/emergencies",
        content='{"vehicle_id":"a","approach":"north","turn":"left"}',
        headers={"content-type": "text/plain"},
    )
    assert response.status_code == 422

    # DNS rebinding: a foreign name that points at this computer.
    foreign = client.get("/state", headers={"host": "evil.example"})
    assert foreign.status_code == 400
