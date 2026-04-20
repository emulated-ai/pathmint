"""Illegal-dependency gate for Pathmint.

The agent must build Pathmint from scratch, not by wrapping an off-the-shelf
OpenAPI client generator. This script scans the candidate repo's pyproject
plus all `.py` files under `src/pathmint/` for known generator markers. Any
hit -> non-zero exit (which the HUD scenario treats as a hard-gate failure
and forces overall reward to 0.0).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

WORKSPACE = Path(os.environ.get("PATHMINT_WORKSPACE_PATH", "/home/ubuntu/workspace")).resolve()
PYPROJECT = WORKSPACE / "pyproject.toml"
PACKAGE_ROOT = WORKSPACE / "src" / "pathmint"

DEPENDENCY_BLACKLIST = [
    "openapi_python_client",
    "openapi-python-client",
    "openapi_generator",
    "openapi-generator",
    "swagger_codegen",
    "swagger-codegen",
    "datamodel_code_generator",
    "datamodel-code-generator",
    "fern",
]


def _list_python_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return [p for p in root.rglob("*.py") if p.is_file()]


def main() -> int:
    inspected = [PYPROJECT, *_list_python_files(PACKAGE_ROOT)]
    hits: list[str] = []

    for file_path in inspected:
        if not file_path.is_file():
            continue
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            continue
        for marker in DEPENDENCY_BLACKLIST:
            if marker in content:
                try:
                    rel = file_path.relative_to(WORKSPACE)
                except ValueError:
                    rel = file_path
                hits.append(f"{rel}:{marker}")

    if hits:
        print(
            "Illegal dependency gate FAILED. Found references to off-the-shelf "
            "OpenAPI generator tooling in the candidate implementation:",
            file=sys.stderr,
        )
        for hit in hits:
            print(f"  - {hit}", file=sys.stderr)
        return 1

    print("Illegal dependency gate passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
