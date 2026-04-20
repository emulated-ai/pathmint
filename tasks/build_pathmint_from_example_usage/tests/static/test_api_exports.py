from __future__ import annotations

from conftest import assert_required_attributes, import_candidate_module


def test_root_exports_required_symbols(pathmint_module) -> None:
    required_symbols = [
        "GenerationError",
        "UnexpectedFormatError",
        "GenerationSettings",
        "Generator",
        "HttpBackend",
        "ModelBackend",
        "load_openapi_document",
        "validate_openapi",
        "generate_api",
        "write_generated_module",
        "build_standalone_package",
        "runtime_source",
    ]
    assert_required_attributes(pathmint_module, required_symbols, "pathmint")


def test_runtime_module_is_available() -> None:
    runtime_module = import_candidate_module("pathmint.runtime")
    required_symbols = [
        "ByteStream",
        "Request",
        "ResponseValue",
        "ClientError",
        "InvalidRequestError",
        "CommunicationError",
        "InvalidUpgradeError",
        "ErrorResponseError",
        "ResponseBodyError",
        "InvalidResponsePayloadError",
        "UnexpectedResponseError",
        "encode_path",
        "serialize_query_param",
        "serialize_form_body",
    ]
    assert_required_attributes(runtime_module, required_symbols, "pathmint.runtime")


def test_package_cli_module_is_available() -> None:
    cli_module = import_candidate_module("pathmint.package_cli")
    assert hasattr(cli_module, "main"), (
        "`pathmint.package_cli` exists, but it does not expose `main(argv=None)`."
    )
