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
