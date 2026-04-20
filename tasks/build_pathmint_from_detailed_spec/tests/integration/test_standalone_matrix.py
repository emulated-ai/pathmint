from __future__ import annotations

import pytest

from conftest import parse_pyproject, project_dependencies


HTTP_BACKENDS = ("native", "httpx_sync", "httpx_async", "requests", "aiohttp")
MODEL_BACKENDS = ("native", "pydantic", "msgspec")


def _expected_backend_dependencies(http_backend: str, model_backend: str) -> set[str]:
    dependencies: set[str] = set()
    if http_backend in {"httpx_sync", "httpx_async"}:
        dependencies.add("httpx")
    elif http_backend == "requests":
        dependencies.add("requests")
    elif http_backend == "aiohttp":
        dependencies.add("aiohttp")

    if model_backend == "pydantic":
        dependencies.add("pydantic")
    elif model_backend == "msgspec":
        dependencies.add("msgspec")
    return dependencies


def _generated_metadata(manifest_path):
    parsed = parse_pyproject(manifest_path)
    tool_table = parsed.get("tool", {})
    return tool_table.get("pathmint", {}).get("generated", {})


@pytest.mark.parametrize("model_backend", MODEL_BACKENDS)
@pytest.mark.parametrize("http_backend", HTTP_BACKENDS)
def test_standalone_backend_matrix_inline_runtime_metadata_and_dependencies(
    http_backend: str,
    model_backend: str,
    pathmint_module,
    live_widget_spec_path,
    tmp_path,
) -> None:
    settings = pathmint_module.GenerationSettings(
        http_backend=http_backend,
        model_backend=model_backend,
    )
    result = pathmint_module.build_standalone_package(
        str(live_widget_spec_path),
        str(tmp_path),
        f"inline_{model_backend}_{http_backend}",
        version="0.7.0",
        settings=settings,
        include_runtime=True,
    )

    backend_label = f"{model_backend}/{http_backend}"
    parsed = parse_pyproject(result.manifest_path)
    assert parsed["project"]["name"] == f"inline_{model_backend}_{http_backend}", (
        f"{backend_label}: standalone package metadata lost the requested package name."
    )
    assert parsed["project"]["version"] == "0.7.0", (
        f"{backend_label}: standalone package metadata lost the requested package version."
    )
    assert project_dependencies(result.manifest_path) == _expected_backend_dependencies(
        http_backend,
        model_backend,
    ), (
        f"{backend_label}: inline-runtime packages should depend only on the selected "
        "backend libraries."
    )
    assert result.used_inline_runtime is True, (
        f"{backend_label}: include_runtime=True should report used_inline_runtime=True."
    )

    metadata = _generated_metadata(result.manifest_path)
    assert metadata.get("http_backend") == http_backend, (
        f"{backend_label}: inline-runtime packages should record their selected backends "
        "and runtime mode under [tool.pathmint.generated]."
    )
    assert metadata.get("model_backend") == model_backend, (
        f"{backend_label}: inline-runtime packages should record their selected backends "
        "and runtime mode under [tool.pathmint.generated]."
    )
    assert metadata.get("include_runtime") is True, (
        f"{backend_label}: inline-runtime packages should record their selected backends "
        "and runtime mode under [tool.pathmint.generated]."
    )


@pytest.mark.parametrize("model_backend", MODEL_BACKENDS)
@pytest.mark.parametrize("http_backend", HTTP_BACKENDS)
def test_standalone_backend_matrix_external_runtime_metadata_and_dependencies(
    http_backend: str,
    model_backend: str,
    pathmint_module,
    live_widget_spec_path,
    tmp_path,
) -> None:
    settings = pathmint_module.GenerationSettings(
        http_backend=http_backend,
        model_backend=model_backend,
    )
    result = pathmint_module.build_standalone_package(
        str(live_widget_spec_path),
        str(tmp_path),
        f"external_{model_backend}_{http_backend}",
        version="0.7.0",
        settings=settings,
        include_runtime=False,
    )

    backend_label = f"{model_backend}/{http_backend}"
    assert project_dependencies(result.manifest_path) == {
        "pathmint",
        *_expected_backend_dependencies(http_backend, model_backend),
    }, (
        f"{backend_label}: external-runtime packages should depend on pathmint plus the "
        "selected backend libraries."
    )
    assert result.used_inline_runtime is False, (
        f"{backend_label}: include_runtime=False should report used_inline_runtime=False."
    )

    metadata = _generated_metadata(result.manifest_path)
    assert metadata.get("http_backend") == http_backend, (
        f"{backend_label}: external-runtime packages should record their selected backends "
        "and runtime mode under [tool.pathmint.generated]."
    )
    assert metadata.get("model_backend") == model_backend, (
        f"{backend_label}: external-runtime packages should record their selected backends "
        "and runtime mode under [tool.pathmint.generated]."
    )
    assert metadata.get("include_runtime") is False, (
        f"{backend_label}: external-runtime packages should record their selected backends "
        "and runtime mode under [tool.pathmint.generated]."
    )
