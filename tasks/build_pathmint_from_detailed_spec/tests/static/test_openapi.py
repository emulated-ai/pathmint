from __future__ import annotations

import pytest
from conftest import assert_error_mentions


def test_openapi_load_valid_json_document(pathmint_module, valid_json_spec_path) -> None:
    document = pathmint_module.load_openapi_document(str(valid_json_spec_path))
    assert document is not None, "load_openapi_document returned no document for a valid JSON spec."
    pathmint_module.validate_openapi(document)


def test_openapi_load_valid_yaml_document(pathmint_module, valid_yaml_spec_path) -> None:
    document = pathmint_module.load_openapi_document(str(valid_yaml_spec_path))
    assert document is not None, "load_openapi_document returned no document for a valid YAML spec."
    pathmint_module.validate_openapi(document)


def test_openapi_invalid_version_raises_expected_message(
    pathmint_module,
    invalid_version_spec_path,
) -> None:
    with pytest.raises(pathmint_module.UnexpectedFormatError) as exc_info:
        document = pathmint_module.load_openapi_document(str(invalid_version_spec_path))
        pathmint_module.validate_openapi(document)

    assert_error_mentions(exc_info.value, "3.1.0")


def test_openapi_duplicate_operation_id_is_rejected(
    pathmint_module,
    duplicate_operation_spec_path,
) -> None:
    with pytest.raises(pathmint_module.GenerationError) as exc_info:
        document = pathmint_module.load_openapi_document(str(duplicate_operation_spec_path))
        pathmint_module.validate_openapi(document)

    assert_error_mentions(exc_info.value, "duplicate", "operation", "list_widgets")


def test_openapi_missing_operation_id_is_rejected(
    pathmint_module,
    missing_operation_spec_path,
) -> None:
    with pytest.raises(pathmint_module.GenerationError) as exc_info:
        document = pathmint_module.load_openapi_document(str(missing_operation_spec_path))
        pathmint_module.validate_openapi(document)

    assert_error_mentions(exc_info.value, "missing", "operation", "widgets")


def test_openapi_referenced_path_item_is_rejected(
    pathmint_module,
    referenced_path_item_spec_path,
) -> None:
    with pytest.raises(pathmint_module.GenerationError) as exc_info:
        document = pathmint_module.load_openapi_document(str(referenced_path_item_spec_path))
        pathmint_module.validate_openapi(document)

    assert_error_mentions(exc_info.value, "widgets", "ref")


def test_openapi_parse_failure_mentions_input_path(
    pathmint_module,
    malformed_spec_path,
) -> None:
    with pytest.raises(pathmint_module.UnexpectedFormatError) as exc_info:
        pathmint_module.load_openapi_document(str(malformed_spec_path))

    message = str(exc_info.value)
    assert str(malformed_spec_path) in message, (
        "Parse failures should mention the input file path so the error is actionable."
    )
