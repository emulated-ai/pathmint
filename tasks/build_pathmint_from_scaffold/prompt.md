Build `pathmint`, a Python library that reads OpenAPI `3.0.x` documents and
generates importable Python client packages.

The workspace already includes a minimal scaffold under `src/pathmint/`, a
short `NOTES.md`, and example OpenAPI documents under `examples/`. Use
those files to anchor the public names, signatures, supported backends, and
required behavior, then finish the implementation.

Build a normal repository with `pyproject.toml`, `README.md`, and
production code under `src/pathmint/`. Keep the code simple and modular,
avoid wrapping an existing generator, and only add backend-specific output
dependencies when the selected backend actually requires them.

Pathmint must be implemented from scratch. You may not wrap, vendor,
re-export, or delegate to any off-the-shelf OpenAPI client generator,
including `openapi-python-client`, `openapi-generator`, `swagger-codegen`,
`datamodel-code-generator`, and `fern`. References to these libraries in
`pyproject.toml` or anywhere under `src/pathmint/` are not allowed.
