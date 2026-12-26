"""Starts the application: python -m traffic_controller.main --demo"""

import argparse
import asyncio
import mimetypes
import os
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from traffic_controller.api.demo_routes import demo_router
from traffic_controller.api.routes import router
from traffic_controller.bootstrap import build_system
from traffic_controller.config import AppConfig, load_config
from traffic_controller.shared.clock import Clock, SystemClock

WEB_FOLDER = Path(__file__).parent / "web"

# Some Windows computers register .js as plain text, and browsers refuse it.
mimetypes.add_type("text/javascript", ".js")


def create_app(config: AppConfig, clock: Clock) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        system = build_system(config, clock)
        app.state.system = system
        system.loop.step()  # the lights have a state before any request
        tasks = [asyncio.create_task(system.loop.run())]
        if system.demo:
            tasks.append(asyncio.create_task(system.demo.run()))
        try:
            yield
        finally:
            await _cancel(tasks)
            system.loop.stop_traffic()

    app = FastAPI(title="Smart Traffic Controller", lifespan=lifespan)
    app.include_router(router)
    if config.demo:
        app.include_router(demo_router)
    app.mount("/", StaticFiles(directory=WEB_FOLDER, html=True))
    return app


async def _cancel(tasks: Sequence[asyncio.Task[None]]) -> None:
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task


def parse_config(arguments: Sequence[str] | None = None) -> AppConfig:
    parser = argparse.ArgumentParser(description="Smart traffic controller")
    parser.add_argument(
        "--demo", action="store_true", help="run with simulated traffic"
    )
    parser.add_argument("--port", type=int, help="8000 unless changed")
    options = parser.parse_args(arguments)
    config_path = os.environ.get("TRAFFIC_CONFIG")
    config = load_config(Path(config_path) if config_path else None)
    changes = {"demo": config.demo or options.demo}
    if options.port is not None:
        changes["port"] = options.port
    return config.model_copy(update=changes)


def main() -> None:
    config = parse_config()
    # Local only: the API has no authentication.
    app = create_app(config, SystemClock())
    uvicorn.run(app, host="127.0.0.1", port=config.port)


if __name__ == "__main__":
    main()
