# Pathmint Notes

- The example usage files and OpenAPI documents are representative, not
  exhaustive.
- The root package should export `GenerationError`, `UnexpectedFormatError`,
  `GenerationSettings`, `Generator`, `HttpBackend`, `ModelBackend`,
  `load_openapi_document`, `validate_openapi`, `generate_api`,
  `write_generated_module`, `build_standalone_package`, and `runtime_source`.
- `pathmint.runtime` hosts the generated-client runtime helpers and client
  error types.
- `load_openapi_document(...)` should raise `UnexpectedFormatError` for parse
  failures, unsupported document shapes, and unsupported OpenAPI versions such
  as `3.1.0`.
- `validate_openapi(...)` should reject referenced path items and reject
  missing or duplicate `operationId` values with `GenerationError`.
- `write_generated_module(...)` writes an importable package directory named
  after `package_name`, and that package exposes `Client` at the package root.
- The CLI supports `--input`, `--output`, `--name`, `--http-backend`,
  `--model-backend`, and `--include-runtime`, and invalid input paths or
  backend values should fail with a non-zero exit status.
- Standalone package metadata under `[tool.pathmint.generated]` should record
  `http_backend`, `model_backend`, and `include_runtime`.
