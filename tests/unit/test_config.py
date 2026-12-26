import json

import pytest
from pydantic import ValidationError

from traffic_controller.config import AppConfig, load_config


def write(tmp_path, content):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(content), "utf-8")
    return path


def test_defaults_are_used_without_a_file():
    assert load_config(None) == AppConfig()


def test_file_overrides_only_what_it_names(tmp_path):
    config = load_config(
        write(tmp_path, {"control": {"timings": {"yellow_seconds": 4}}})
    )

    assert config.control.timings.yellow_seconds == 4
    assert config.control.timings.all_red_seconds == 2
    assert config.sensors == AppConfig().sensors


@pytest.mark.parametrize(
    "content",
    [
        {"control": {"timings": {"yellow_seconds": 0}}},
        {"control": {"timings": {"yelow_seconds": 4}}},
        {"unknown": 1},
        {"tick_seconds": 0},
    ],
)
def test_wrong_settings_stop_the_startup(tmp_path, content):
    with pytest.raises(ValidationError):
        load_config(write(tmp_path, content))


def test_defaults_that_users_rely_on():
    config = AppConfig()

    assert (config.tick_seconds, config.port, config.demo) == (1, 8000, False)


@pytest.mark.parametrize("port", [0, 65536])
def test_impossible_port_is_rejected(port):
    with pytest.raises(ValidationError):
        AppConfig(port=port)


def test_port_limits_and_fast_ticks_are_accepted():
    AppConfig(port=1, tick_seconds=0.01)
    AppConfig(port=65535)
