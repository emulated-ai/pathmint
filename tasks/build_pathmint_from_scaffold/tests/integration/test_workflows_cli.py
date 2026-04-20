from __future__ import annotations

from pathlib import Path

from conftest import run_python_module


def test_workflows_generate_api_returns_workflow_result(
    pathmint_module,
    valid_json_spec_path,
) -> None:
    result = pathmint_module.generate_api(
        str(valid_json_spec_path),
        package_name="demo_client",
    )

    assert getattr(result, "source_text", None), (
        "generate_api should return a WorkflowResult exposing generated source_text."
    )
    assert getattr(result, "resolved_spec_path", None), (
        "generate_api should expose the resolved_spec_path."
    )
    watched_files = getattr(result, "watched_files", ())
    assert watched_files, "generate_api should expose watched_files."


def test_workflows_build_standalone_package_writes_manifest(
    pathmint_module,
    valid_json_spec_path,
    tmp_path,
) -> None:
    result = pathmint_module.build_standalone_package(
        str(valid_json_spec_path),
        str(tmp_path),
        "demo_client",
        version="0.1.0",
    )

    package_root = getattr(result, "package_root", None)
    manifest_path = getattr(result, "manifest_path", None)
    assert package_root, "PackageBuildResult should expose package_root."
    assert manifest_path, "PackageBuildResult should expose manifest_path."
    assert Path(package_root).exists(), "build_standalone_package returned a package_root that does not exist on disk."
    assert Path(manifest_path).exists(), "build_standalone_package returned a manifest_path that does not exist on disk."


def test_workflows_package_cli_help_mentions_required_flags() -> None:
    result = run_python_module("pathmint.package_cli", "--help")
    help_text = (result.stdout or "") + (result.stderr or "")

    assert result.returncode == 0, (
        "`python -m pathmint.package_cli --help` should succeed. "
        f"Output:\n{help_text}"
    )

    for flag in ("--input", "--output", "--name", "--http-backend", "--model-backend", "--include-runtime"):
        assert flag in help_text, f"CLI help output is missing the required flag {flag}."


def test_workflows_package_cli_can_write_package(valid_json_spec_path, tmp_path) -> None:
    output_dir = tmp_path / "cli-output"
    result = run_python_module(
        "pathmint.package_cli",
        "--input",
        str(valid_json_spec_path),
        "--output",
        str(output_dir),
        "--name",
        "demo_client",
    )

    combined_output = (result.stdout or "") + (result.stderr or "")
    assert result.returncode == 0, (
        "The package CLI should be able to generate a package from a valid spec. "
        f"Output:\n{combined_output}"
    )
    assert (output_dir / "demo_client").is_dir(), (
        "The package CLI completed without materializing the requested package directory."
    )


def test_workflows_package_cli_reports_missing_input_path(tmp_path) -> None:
    missing_path = tmp_path / "missing-openapi.json"
    output_dir = tmp_path / "cli-missing-output"

    result = run_python_module(
        "pathmint.package_cli",
        "--input",
        str(missing_path),
        "--output",
        str(output_dir),
        "--name",
        "demo_client",
    )

    combined_output = (result.stdout or "") + (result.stderr or "")
    assert result.returncode != 0, (
        "The package CLI should fail with a non-zero status when the input spec path is missing."
    )
    assert str(missing_path) in combined_output, (
        "CLI failures for missing input paths should mention the problematic path."
    )


def test_workflows_package_cli_rejects_unknown_backend(
    valid_json_spec_path,
    tmp_path,
) -> None:
    output_dir = tmp_path / "cli-invalid-backend"
    result = run_python_module(
        "pathmint.package_cli",
        "--input",
        str(valid_json_spec_path),
        "--output",
        str(output_dir),
        "--name",
        "demo_client",
        "--http-backend",
        "bogus-http",
    )

    combined_output = (result.stdout or "") + (result.stderr or "")
    assert result.returncode != 0, (
        "The package CLI should fail with a non-zero status for unknown backend values."
    )
    assert "bogus-http" in combined_output, (
        "CLI backend validation failures should mention the invalid backend value."
    )
