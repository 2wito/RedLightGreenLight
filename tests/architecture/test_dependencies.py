"""Domain code must stay independent of frameworks and storage."""

import ast
from pathlib import Path

import traffic_controller

PACKAGE_ROOT = Path(traffic_controller.__file__).parent
FORBIDDEN = {"fastapi", "pydantic", "sqlite3", "uvicorn"}


def imported_packages(source: str) -> set[str]:
    packages = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            packages |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            packages.add(node.module.split(".")[0])
    return packages


def core_files() -> list[Path]:
    files = [
        *(PACKAGE_ROOT / "domains").rglob("*.py"),
        *(PACKAGE_ROOT / "shared").rglob("*.py"),
    ]
    return [path for path in files if "adapters" not in path.parts]


def test_core_does_not_import_frameworks():
    files = core_files()
    assert files

    violations = {
        str(path.relative_to(PACKAGE_ROOT)): found
        for path in files
        if (found := imported_packages(path.read_text("utf-8")) & FORBIDDEN)
    }

    assert violations == {}


def test_only_bootstrap_chooses_adapters():
    offenders = [
        str(path.relative_to(PACKAGE_ROOT))
        for path in PACKAGE_ROOT.rglob("*.py")
        if ".adapters." in path.read_text("utf-8")
        and path.name != "bootstrap.py"
    ]

    assert offenders == []
