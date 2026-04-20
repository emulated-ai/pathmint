Build `pathmint`, a Python library that reads OpenAPI `3.0.x` documents and
generates importable Python client packages.

The workspace already includes example usage flows under `examples/`, a
seeded API anchor under `src/pathmint/`, and a short `NOTES.md`. Use
those files to infer how the library is supposed to be used and then implement
it.

Build a normal repository with `pyproject.toml`, `README.md`, and
production code under `src/pathmint/`. Keep the code simple and modular,
avoid wrapping an existing generator, and only add backend-specific output
dependencies when the selected backend actually requires them.

Pathmint must be implemented from scratch. You may not wrap, vendor,
re-export, or delegate to any off-the-shelf OpenAPI client generator,
including `openapi-python-client`, `openapi-generator`, `swagger-codegen`,
`datamodel-code-generator`, and `fern`. References to these libraries in
`pyproject.toml` or anywhere under `src/pathmint/` are not allowed.
