from __future__ import annotations

import filecmp
import inspect
from pathlib import Path
import sys

import pytest

from conftest import assert_error_mentions, enum_or_value, import_generated_module


def test_generation_settings_accept_backend_selection(pathmint_module) -> None:
    settings = pathmint_module.GenerationSettings(
        http_backend="native",
        model_backend="native",
        timeout_seconds=15,
    )

    assert enum_or_value(settings.http_backend) == "native", (
        "GenerationSettings should preserve the selected HTTP backend."
    )
    assert enum_or_value(settings.model_backend) == "native", (
        "GenerationSettings should preserve the selected model backend."
    )
    assert settings.timeout_seconds == 15, (
        "GenerationSettings should expose a readable timeout_seconds value."
    )


def test_generation_settings_reject_unknown_http_backend(pathmint_module) -> None:
    with pytest.raises(pathmint_module.GenerationError) as exc_info:
        pathmint_module.GenerationSettings(http_backend="bogus-http")

    assert_error_mentions(exc_info.value, "http", "backend", "bogus-http")


def test_generation_settings_reject_unknown_model_backend(pathmint_module) -> None:
    with pytest.raises(pathmint_module.GenerationError) as exc_info:
        pathmint_module.GenerationSettings(model_backend="bogus-model")

    assert_error_mentions(exc_info.value, "model", "backend", "bogus-model")


def test_generation_write_generated_module_creates_importable_package(
    pathmint_module,
    valid_json_spec_path,
    tmp_path,
) -> None:
    output_dir = tmp_path / "written"
    output_dir.mkdir()

    result = pathmint_module.write_generated_module(
        str(valid_json_spec_path),
        str(output_dir),
        "demo_client",
    )

    package_root = output_dir / "demo_client"
    assert package_root.is_dir(), (
        "write_generated_module should materialize a package directory named "
        "after the requested package."
    )
    assert (package_root / "__init__.py").exists(), (
        "Generated packages should be importable and therefore require `__init__.py`."
    )
    assert getattr(result, "resolved_spec_path", None), (
        "WorkflowResult should expose the resolved_spec_path."
    )
    assert getattr(result, "watched_files", None), (
        "WorkflowResult should expose watched_files."
    )
    assert getattr(result, "source_text", None) == (package_root / "__init__.py").read_text(
        encoding="utf-8"
    ), "WorkflowResult.source_text should match the generated module written to disk."

    sys.path.insert(0, str(output_dir))
    try:
        __import__("demo_client")
    finally:
        sys.path.remove(str(output_dir))


def test_generation_is_deterministic_for_repeated_writes(
    pathmint_module,
    valid_json_spec_path,
    tmp_path,
) -> None:
    first_output = tmp_path / "first"
    second_output = tmp_path / "second"
    first_output.mkdir()
    second_output.mkdir()

    pathmint_module.write_generated_module(
        str(valid_json_spec_path),
        str(first_output),
        "demo_client",
    )
    pathmint_module.write_generated_module(
        str(valid_json_spec_path),
        str(second_output),
        "demo_client",
    )

    comparison = compare_trees(first_output / "demo_client", second_output / "demo_client")
    assert comparison is None, (
        "Repeated generation with the same input should produce deterministic package output."
    )


def test_generation_normalizes_public_parameter_names(
    pathmint_module,
    normalized_parameter_spec_path,
    tmp_path,
) -> None:
    output_dir = tmp_path / "normalized"
    output_dir.mkdir()

    pathmint_module.write_generated_module(
        str(normalized_parameter_spec_path),
        str(output_dir),
        "normalized_client",
    )

    generated_module = import_generated_module(output_dir, "normalized_client")
    signature = inspect.signature(generated_module.Client.inspect_widget)

    assert "widget_id" in signature.parameters, (
        "Generated client methods should expose normalized Python parameter names for path params."
    )
    assert "include_hidden" in signature.parameters, (
        "Generated client methods should expose normalized Python parameter names for query params."
    )
    assert "api_version" in signature.parameters, (
        "Generated client methods should expose normalized Python parameter names for header params."
    )
    assert "widget-id" not in signature.parameters, (
        "Generated method signatures should not leak non-Python parameter names."
    )
    assert "include-hidden" not in signature.parameters, (
        "Generated method signatures should not leak non-Python query parameter names."
    )
    assert "api-version" not in signature.parameters, (
        "Generated method signatures should not leak non-Python header parameter names."
    )


def test_generation_write_package_leaves_no_partial_files_on_failure(
    pathmint_module,
    valid_json_spec_path,
    tmp_path,
) -> None:
    document = pathmint_module.load_openapi_document(str(valid_json_spec_path))
    pathmint_module.validate_openapi(document)

    output_dir = tmp_path / "collision"
    package_root = output_dir / "demo_client"
    package_root.mkdir(parents=True)
    blocker = package_root / "__init__.py"
    blocker.mkdir()

    before = {child.name for child in package_root.iterdir()}

    generator = pathmint_module.Generator()
    with pytest.raises(Exception):
        generator.write_package(document, str(output_dir), "demo_client")

    after = {child.name for child in package_root.iterdir()}
    assert after == before == {"__init__.py"}, (
        "Generator.write_package should clean up any new partial output when generation fails."
    )


def compare_trees(left_root: Path, right_root: Path):
    comparison = filecmp.dircmp(left_root, right_root)
    if comparison.left_only or comparison.right_only or comparison.diff_files:
        return comparison

    for child_dir in comparison.common_dirs:
        nested = compare_trees(left_root / child_dir, right_root / child_dir)
        if nested is not None:
            return nested

    return None
