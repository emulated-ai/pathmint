from __future__ import annotations

import subprocess
import sys

from conftest import (
    candidate_subprocess_env,
    import_generated_module,
    parse_pyproject,
    project_dependencies,
)


def test_standalone_inline_runtime_preserves_metadata_and_dependencies(
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    settings = pathmint_module.GenerationSettings(
        http_backend="aiohttp",
        model_backend="msgspec",
    )
    result = pathmint_module.build_standalone_package(
        str(live_widget_spec_path),
        str(tmp_path),
        "inline_client",
        version="0.7.0",
        settings=settings,
        include_runtime=True,
    )

    parsed = parse_pyproject(result.manifest_path)
    assert parsed["project"]["name"] == "inline_client", (
        "build_standalone_package should preserve the requested package name in pyproject.toml."
    )
    assert parsed["project"]["version"] == "0.7.0", (
        "build_standalone_package should preserve the requested package version in pyproject.toml."
    )
    assert project_dependencies(result.manifest_path) == {"aiohttp", "msgspec"}, (
        "Inline-runtime packages should depend only on the selected backend libraries."
    )
    assert result.used_inline_runtime is True, (
        "include_runtime=True should report used_inline_runtime=True."
    )

    generated_module = import_generated_module(
        result.package_root.parent,
        result.package_root.name,
    )
    assert hasattr(generated_module, "Client"), (
        "Standalone packages should expose a generated Client."
    )

    isolated = run_fresh_import_ping(
        result.package_root.parent,
        result.package_root.name,
        reset_live_loopback.base_url,
        include_candidate_paths=False,
    )
    assert isolated.returncode == 0, (
        "Inline-runtime standalone packages should remain importable without the "
        "candidate library on PYTHONPATH.\n"
        f"{isolated.stdout}"
    )


def test_standalone_external_runtime_avoids_vendored_runtime_and_stays_importable(
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    settings = pathmint_module.GenerationSettings(
        http_backend="requests",
        model_backend="native",
    )
    result = pathmint_module.build_standalone_package(
        str(live_widget_spec_path),
        str(tmp_path),
        "external_client",
        version="0.7.0",
        settings=settings,
        include_runtime=False,
    )

    assert project_dependencies(result.manifest_path) == {"pathmint", "requests"}, (
        "External-runtime standalone packages should depend on pathmint plus the selected backend libraries."
    )
    assert result.used_inline_runtime is False, (
        "include_runtime=False should report used_inline_runtime=False."
    )

    completed = run_fresh_import_ping(
        result.package_root.parent,
        result.package_root.name,
        reset_live_loopback.base_url,
    )
    assert completed.returncode == 0, (
        "External-runtime standalone packages should remain importable in a fresh subprocess.\n"
        f"{completed.stdout}"
    )
    assert "fresh-import-ok" in completed.stdout, (
        "Fresh subprocess import smoke did not complete successfully."
    )


def run_fresh_import_ping(
    module_root,
    module_name: str,
    base_url: str,
    *,
    include_candidate_paths: bool = True,
) -> subprocess.CompletedProcess[str]:
    script = """
import asyncio
import importlib
import sys

module = importlib.import_module(sys.argv[1])

async def main() -> None:
    result = await module.Client(sys.argv[2]).ping()
    if result is not None:
        raise SystemExit("expected None from ping")

asyncio.run(main())
print("fresh-import-ok")
"""
    return subprocess.run(
        [sys.executable, "-c", script, module_name, base_url],
        env=candidate_subprocess_env(
            extra_paths=[module_root],
            include_candidate_paths=include_candidate_paths,
        ),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
