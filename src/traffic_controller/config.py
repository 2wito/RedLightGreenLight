"""Application settings, checked before anything starts."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from traffic_controller.domains.alerts.models import StallSettings
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.sensing.models import SensorSettings


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    database_path: Path = Path("traffic.db")
    tick_seconds: float = Field(default=1, gt=0, allow_inf_nan=False)
    port: int = Field(default=8000, ge=1, le=65535)
    demo: bool = False
    control: ControlSettings = ControlSettings()
    sensors: SensorSettings = SensorSettings()
    alerts: StallSettings = StallSettings()


def load_config(path: Path | None) -> AppConfig:
    """Read a JSON file. Anything it does not name keeps its default."""
    if path is None:
        return AppConfig()
    return AppConfig.model_validate_json(path.read_text("utf-8"))
