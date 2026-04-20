# Pathmint HUD environment

This is a coding sample for 0-to-1 tasks. The agent starts in a blank workspace, receives a long markdown prompt describing the `pathmint` library to build from scratch, and is graded by running hidden pytest suites against its implementation.

## Overview

Pathming is a Python library that turns OpenAPI `3.0.x` documents into deterministic, importable Python client packages.

There are three variations of this task for hill-climeability. The default task is based directly on the hud zero-to-one template and feeds the agent a markdown describing the spec for the library.

For the others, the environment is seeded the workspace with a light scaffold or example-usage files before the agent starts. In each one, the agent has to design and implement the library end-to-end.

## Setup

```bash
uv sync
cp .env.example .env   # fill in HUD_API_KEY and HUD_ENV_NAME
source .env
```

| Variable | Default | What it does |
| --- | --- | --- |
| `HUD_API_KEY` | required | Auth for HUD commands + inference gateway |
| `HUD_ENV_NAME` | required | Deployed HUD environment name used by tasks, sync, eval |

## Task layout

```text
tasks/build_pathmint_from_detailed_spec/
├── __init__.py
├── task.py                       # HUD wiring + weighted bash checks + hard-gate
├── prompt.md                     # 220-line detailed-spec prompt
├── tests/                        # hidden pytest suites
├── support/
│   ├── fixtures/openapi/         # OpenAPI fixtures used by tests
│   └── scripts/illegal_dep_gate.py
├── golden/                       # reference solution (for task.validation)
└── requirements.hidden.txt       # hidden pip deps for the tests
```

At build time, `build_support.py` aggregates `requirements.hidden.txt` files into `/tmp/pathmint_hidden_requirements.txt`, which is installed with `uv pip install`.

Hidden tests and support files are not staged into a readable runtime directory. Instead, each task's protected `task.py` embeds the hidden grading bundle into the bash commands used by `BashGrader`, which materialize a temp bundle only while a check runs.

Grading uses `BashGrader`. Each weighted check runs a shell command (exit 0 = pass). A separate list of `hard_gate_checks` runs first; any non-zero exit code forces the overall reward to 0.0 and skips the weighted checks — this is how the illegal-dependency gate is enforced.

## Deploy and eval

```bash
hud build .
hud deploy . -n "$HUD_ENV_NAME"
hud eval . claude --task-ids build-pathmint-from-detailed-spec -y --max-steps 30
hud sync tasks <taskset-name>
```

## Files

```text
environments/sample-submission/
├── env.py              # HUD environment + coding-task scenario (with hard_gate_checks)
├── cli.py              # MCP server entry point
├── task_bootstrap.py   # .env loading for generated tasks
├── build_support.py    # hidden requirements aggregation
├── Dockerfile.hud      # Ubuntu 24.04 + Python + uv
├── pyproject.toml      # hud-python[agents]
├── grading/            # hidden grading helpers
└── tasks/              # task packages (auto-discovered)
```

### What The Agent Builds

The task expects a usable Python package with:

- OpenAPI loading and validation
- deterministic code generation
- importable generated client packages with typed model support
- JSON request body serialization and nested schema handling
- cursor-based pagination helpers for marked collection endpoints
- websocket upgrade helpers for marked upgrade endpoints
- a small runtime layer for generated clients
- workflow helpers for file-based generation
- standalone package emission with inline or external runtime
- backend-aware package generation (five HTTP backends, three model backends)
- a package-building CLI with error reporting

The intended result should look like a strong human engineer wrote it: simple, modular, readable, and free of generic dumping-ground helper files.

### Evaluator Layout

The environment source is split into:

- `environment/src/scoring/` for rubric criteria and rubric wiring
- `environment/src/pipeline/` for setup, dependency gates, and pytest orchestration
- `environment/src/index.ts` and `environment/src/paths.ts` at the root for the environment entrypoint and shared paths

The pytest suite is split into:

- `environment/tests/static/` for checks that do not need a running local service
- `environment/tests/integration/` for loopback, standalone, and CLI checks that exercise a process or generated runtime behavior
- `environment/tests/conftest.py` at the root for shared fixtures and helpers

### What The Evaluator Checks

The environment focuses on high-signal library behavior rather than source-code matching. The evaluator checks:

- package shape and public API surface
- a dependency gate that rejects obvious substitution with off-the-shelf OpenAPI generators
- OpenAPI validation behavior (version, operationId, referenced path items)
- deterministic generation
- generated package importability and Client exposure
- JSON body round-trip with nested objects and arrays
- cursor-pagination behavior, including follow-up request semantics
- normalized header-parameter support
- model backend differentiation (native mappings vs. generated model objects)
- content negotiation headers (Accept, Content-Type)
- websocket upgrade behavior, including early rejection for unsupported backends
- standalone package metadata, dependency shape, and fresh-subprocess importability
- local loopback execution of generated clients across multiple backend combinations
- CLI behavior including error handling for invalid inputs
- clear failure reporting with low cascade across test groups

The executable suite currently contains 83 executable checks across the dependency gate and 12 pytest batches, with optional rubric tests for code quality, understanding, and process.
