from __future__ import annotations

import asyncio
import importlib
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import pytest

from integration.loopback_helper import LiveLoopbackServer

try:  # pragma: no cover - interpreter compatibility
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - interpreter compatibility
    import tomli as tomllib


WORKSPACE_ROOT = Path(
    os.environ.get(
        "PATHMINT_WORKSPACE_PATH",
        Path(__file__).resolve().parents[2] / "workspace",
    )
).resolve()
FIXTURES_ROOT = Path(
    os.environ.get(
        "PATHMINT_FIXTURES_ROOT",
        Path(__file__).resolve().parents[1] / "fixtures",
    )
).resolve()
SOURCE_ROOT = WORKSPACE_ROOT / "src"
PACKAGE_ROOT = SOURCE_ROOT / "pathmint"

for candidate_path in (SOURCE_ROOT, WORKSPACE_ROOT):
    if candidate_path.exists() and str(candidate_path) not in sys.path:
        sys.path.insert(0, str(candidate_path))


@dataclass(frozen=True)
class CandidateLayout:
    workspace_root: Path
    pyproject_path: Path
    readme_path: Path
    source_root: Path
    package_root: Path


@pytest.fixture(scope="session")
def candidate_layout() -> CandidateLayout:
    return CandidateLayout(
        workspace_root=WORKSPACE_ROOT,
        pyproject_path=WORKSPACE_ROOT / "pyproject.toml",
        readme_path=WORKSPACE_ROOT / "README.md",
        source_root=SOURCE_ROOT,
        package_root=PACKAGE_ROOT,
    )


@pytest.fixture(scope="session")
def fixtures_root() -> Path:
    return FIXTURES_ROOT


@pytest.fixture(scope="session")
def valid_json_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "basic-widget-api.json"


@pytest.fixture(scope="session")
def valid_yaml_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "basic-widget-api.yaml"


@pytest.fixture(scope="session")
def invalid_version_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "invalid-version.json"


@pytest.fixture(scope="session")
def duplicate_operation_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "duplicate-operation-id.json"


@pytest.fixture(scope="session")
def missing_operation_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "missing-operation-id.json"


@pytest.fixture(scope="session")
def referenced_path_item_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "referenced-path-item.json"


@pytest.fixture(scope="session")
def malformed_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "malformed.json"


@pytest.fixture(scope="session")
def live_widget_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "live-widget-api.json"


@pytest.fixture(scope="session")
def normalized_parameter_spec_path(fixtures_root: Path) -> Path:
    return fixtures_root / "openapi" / "normalized-params-api.json"


@pytest.fixture(scope="session")
def live_loopback_server() -> LiveLoopbackServer:
    server = LiveLoopbackServer()
    server.start()
    try:
        yield server
    finally:
        server.stop()


@pytest.fixture
def reset_live_loopback(live_loopback_server: LiveLoopbackServer) -> LiveLoopbackServer:
    live_loopback_server.reset_events()
    return live_loopback_server


@pytest.fixture(scope="module")
def pathmint_module():
    return import_candidate_module("pathmint")


def import_candidate_module(module_name: str):
    invalidate_modules(module_name.split(".")[0])
    try:
        return importlib.import_module(module_name)
    except Exception as exc:  # pragma: no cover - assertion message is the point
        pytest.fail(
            f"Could not import `{module_name}` from the candidate repository. "
            f"Expected import roots under {SOURCE_ROOT}. Original error: {exc}"
        )


def import_generated_module(module_root: Path, module_name: str):
    invalidate_modules(module_name)
    sys.path.insert(0, str(module_root))
    try:
        return importlib.import_module(module_name)
    finally:
        sys.path.remove(str(module_root))


def invalidate_modules(root_name: str) -> None:
    for name in list(sys.modules):
        if name == root_name or name.startswith(f"{root_name}."):
            del sys.modules[name]


def candidate_subprocess_env(
    extra_paths: Iterable[str | Path] = (),
    *,
    include_candidate_paths: bool = True,
) -> dict[str, str]:
    env = os.environ.copy()
    pythonpath_entries: list[str] = []
    if include_candidate_paths:
        pythonpath_entries.extend([str(SOURCE_ROOT), str(WORKSPACE_ROOT)])
    pythonpath_entries.extend(str(path) for path in extra_paths)
    if env.get("PYTHONPATH"):
        pythonpath_entries.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(pythonpath_entries)
    return env


def run_python_module(
    module_name: str,
    *args: str,
    cwd: Path | None = None,
    extra_paths: Iterable[str | Path] = (),
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", module_name, *args],
        cwd=str(cwd or WORKSPACE_ROOT),
        env=candidate_subprocess_env(extra_paths=extra_paths),
        text=True,
        capture_output=True,
        check=False,
    )


def call_async(awaitable):
    return asyncio.run(awaitable)


def write_and_import_generated_client(
    pathmint_module,
    spec_path: Path,
    tmp_path: Path,
    package_name: str,
    *,
    http_backend: str,
    model_backend: str,
):
    settings = pathmint_module.GenerationSettings(
        http_backend=http_backend,
        model_backend=model_backend,
    )
    output_dir = tmp_path / package_name
    output_dir.mkdir()

    pathmint_module.write_generated_module(
        str(spec_path),
        str(output_dir),
        package_name,
        settings=settings,
    )
    return import_generated_module(output_dir, package_name)


def enum_or_value(value):
    return getattr(value, "value", value)


def response_field(value: Any, name: str) -> Any:
    if isinstance(value, dict):
        if name in value:
            return value[name]
        return value[name.replace("_", "-")]
    return getattr(value, name)


def parse_pyproject(pyproject_path: Path) -> dict[str, Any]:
    return tomllib.loads(pyproject_path.read_text(encoding="utf-8"))


def project_dependencies(pyproject_path: Path) -> set[str]:
    parsed = parse_pyproject(pyproject_path)
    project = parsed.get("project", {})
    dependencies = project.get("dependencies", [])
    return {normalize_dependency_name(str(dependency)) for dependency in dependencies}


def assert_required_attributes(target, required_names: Iterable[str], label: str) -> None:
    missing = [name for name in required_names if not hasattr(target, name)]
    assert not missing, f"{label} is missing required attributes: {', '.join(sorted(missing))}"


def normalize_dependency_name(requirement: str) -> str:
    base = requirement.strip()
    base = re.split(r"[<>=!~;\\[]", base, maxsplit=1)[0]
    return base.strip()


def assert_error_mentions(error: Exception | str, *needles: str) -> None:
    message = str(error).lower()
    missing = [needle for needle in needles if needle.lower() not in message]
    assert not missing, (
        "Expected an actionable error message mentioning: "
        + ", ".join(missing)
        + f". Actual message: {error}"
    )
