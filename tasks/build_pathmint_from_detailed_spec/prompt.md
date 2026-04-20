# Build Pathmint

## Project Description

Build `pathmint`, a from-scratch Python library that reads OpenAPI `3.0.x`
documents and writes typed, importable Python client packages.

Pathmint should feel like a small library another engineer would actually
install and keep using. A normal workflow should look like this:

- load a spec from disk
- validate it up front
- shape it into a stable internal model
- generate deterministic client source
- optionally write either a generated module or a standalone package

Keep the codebase deliberate and maintainable: a handful of clear modules,
conventional names for routine work, descriptive names for domain logic,
and helper code kept close to the module that owns it. Avoid root-level
dumping-ground files such as `helpers.py`, `common.py`, or `utils.py` in
`src/pathmint/`.

## Supports

Build a normal Python repository with:

- `pyproject.toml`
- `README.md`
- production code under `src/pathmint/`

The fixed library import root is `pathmint`.

You may use the standard library plus `libcst` and `PyYAML`. Generated
output may additionally depend on `httpx`, `requests`, `aiohttp`,
`pydantic`, and `msgspec`, but only when the selected backend actually
requires them.

Pathmint must be implemented from scratch. You may not wrap, vendor,
re-export, or delegate to any off-the-shelf OpenAPI client generator,
including `openapi-python-client`, `openapi-generator`, `swagger-codegen`,
`datamodel-code-generator`, and `fern`. References to these libraries in
`pyproject.toml` or anywhere under `src/pathmint/` are not allowed.

A strong implementation will usually separate:

- document loading and validation
- internal schema or operation shaping
- code generation
- runtime support
- file-based workflows
- standalone packaging
- CLI entrypoints

## API Usage Guide

The root package must export:

- `GenerationError`
- `UnexpectedFormatError`
- `GenerationSettings`
- `Generator`
- `HttpBackend`
- `ModelBackend`
- `load_openapi_document`
- `validate_openapi`
- `generate_api`
- `write_generated_module`
- `build_standalone_package`
- `runtime_source`

`pathmint.runtime` must export:

- `ByteStream`
- `Request`
- `ResponseValue`
- `ClientError`
- `InvalidRequestError`
- `CommunicationError`
- `InvalidUpgradeError`
- `ErrorResponseError`
- `ResponseBodyError`
- `InvalidResponsePayloadError`
- `UnexpectedResponseError`
- `encode_path`
- `serialize_query_param`
- `serialize_form_body`

`GenerationSettings` represents backend selection and timeout. It should
expose readable `http_backend`, `model_backend`, and `timeout_seconds`
values, accept the supported backend names below, and reject unknown
backend names with `GenerationError`.

Supported backend values:

- `HttpBackend`: `native`, `httpx_sync`, `httpx_async`, `requests`,
  `aiohttp`
- `ModelBackend`: `native`, `pydantic`, `msgspec`

Required entrypoints:

- `load_openapi_document(path)` loads JSON first and YAML second
- `validate_openapi(document)` validates the loaded document before
  generation begins
- `generate_api(spec_path, *, package_name="generated_client",
  settings=None) -> WorkflowResult`
- `write_generated_module(spec_path, output_dir, package_name, *,
  settings=None) -> WorkflowResult`
- `build_standalone_package(spec_path, output_dir, package_name,
  version="0.1.0", *, settings=None, include_runtime=None)
  -> PackageBuildResult`
- `Generator.write_package(document, output_dir, package_name)` returns the
  created package root
- `pathmint.package_cli.main(argv=None) -> int`

`WorkflowResult` should expose:

- `source_text`
- `resolved_spec_path`
- `watched_files`

`PackageBuildResult` should expose:

- `package_root`
- `manifest_path`
- `used_inline_runtime`
- `resolved_spec_path`
- `watched_files`

Generated package behavior:

- generated packages preserve the caller-provided package name
- generated packages are importable from disk
- generated packages expose `Client` at the package root
- `Client(base_url, *, timeout_seconds=None)` exposes async methods derived
  from `operationId` values
- path, query, and header parameters use normalized Python parameter names
  instead of raw wire names
- header parameters are sent on the wire with their declared header names
- JSON request bodies are passed as `body=...`
- successful JSON responses may decode to mappings or backend-model objects
- the native model backend may stay mapping-based; `pydantic` and `msgspec`
  should decode typed JSON responses into generated model objects when
  configured
- operations marked as cursor-paginated should also expose an async
  `{operationId}_iter(...)` helper that yields flattened items across pages
- follow-up pagination requests should keep pagination controls and drop
  non-pagination filters from later requests
- operations marked for websocket upgrade should expose async methods that
  return a live connection object with `send_json(...)`,
  `receive_json()`, and `close()`
- `204` responses return `None`
- binary responses return raw `bytes`
- typed non-2xx JSON responses raise `ErrorResponseError`
- timeouts and transport failures raise `CommunicationError`
- websocket upgrades are supported only for the `aiohttp` HTTP backend;
  other HTTP backends should fail early with `InvalidUpgradeError`
- generated JSON requests should send `Content-Type: application/json`
- generated JSON responses should request `Accept: application/json`
- generated modules written by `write_generated_module(...)` may rely on
  the installed `pathmint.runtime`; self-contained output belongs to
  `build_standalone_package(..., include_runtime=True)`

Standalone package behavior:

- the emitted `pyproject.toml` preserves the requested package name and
  version
- `include_runtime=True` produces a standalone package that works without a
  runtime dependency on `pathmint`
- `include_runtime=False` keeps the runtime external and depends on
  `pathmint`
- emitted dependencies should stay narrow: only the selected backend
  libraries, plus `pathmint` when external runtime mode is selected
- emitted package metadata should record the selected HTTP backend, model
  backend, and `include_runtime` value under `[tool.pathmint.generated]`

CLI behavior:

- the CLI must support `-i/--input`, `-o/--output`, `-n/--name`, `-h/--help`,
  `--http-backend`, `--model-backend`, and `--include-runtime`
- invalid input paths should fail with a non-zero exit status and an
  actionable message
- invalid backend values should fail with a non-zero exit status and an
  actionable message that includes the invalid value

## Implementation Nodes

Error taxonomy:

- use `UnexpectedFormatError` for parse failures, unsupported document
  shapes, and unsupported OpenAPI format or version problems
- use `GenerationError` for validation failures, unknown backend values,
  generation failures, and package-writing failures

Validation rules:

- only OpenAPI `3.0.x` is supported
- OpenAPI `3.1.0` should raise `UnexpectedFormatError`
- parse failures from `load_openapi_document` must mention the input path
- `validate_openapi(document)` must reject referenced path items before
  generation
- `validate_openapi(document)` must reject operations with missing
  `operationId`
- `validate_openapi(document)` must reject duplicate `operationId` values

Generation and packaging:

- generation should be deterministic across repeated runs with the same
  input and settings
- `Generator.write_package(...)` must clean up partial output on failure
- standalone packages should remain importable in a fresh subprocess

Concrete usage shapes:

- a typed GET endpoint may still decode into a mapping for the native model
  backend, but non-native model backends should return generated model
  objects
- nested objects and arrays in JSON request and response bodies should
  round-trip cleanly through generated clients
- path parameters containing slashes should remain safely encoded on the
  wire
- cursor-paginated list endpoints should expose an async iterator helper
  that follows the next-page cursor and yields flattened items
- follow-up pagination requests should not blindly repeat original
  non-pagination filters after the first page
- websocket upgrade endpoints should work with `aiohttp` and fail early
  with `InvalidUpgradeError` for other HTTP backends
