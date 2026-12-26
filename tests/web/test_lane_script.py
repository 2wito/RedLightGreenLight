"""Runs the JavaScript tests, so one pytest command covers everything."""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("lane.test.mjs")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is missing")
def test_moving_cars():
    result = subprocess.run(
        ["node", "--test", str(SCRIPT)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
