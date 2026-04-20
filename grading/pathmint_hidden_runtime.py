"""Helpers for staging hidden grading assets at runtime."""

from __future__ import annotations

import base64
import hashlib
import io
import tarfile
from pathlib import Path


def _build_archive_b64(root: Path) -> str:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        if root.is_dir():
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    tar.add(path, arcname=str(path.relative_to(root)))
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _runtime_root(task_slug: str, support_archive_b64: str, tests_archive_b64: str) -> str:
    digest = hashlib.sha256(
        f"{task_slug}\n{support_archive_b64}\n{tests_archive_b64}".encode("utf-8")
    ).hexdigest()[:12]
    return f"/tmp/pathmint_hidden/{task_slug}-{digest}"


def _prepare_runtime_command(task_slug: str, task_dir: Path) -> tuple[str, str]:
    support_archive_b64 = _build_archive_b64(task_dir / "support")
    tests_archive_b64 = _build_archive_b64(task_dir / "tests")
    runtime_root = _runtime_root(task_slug, support_archive_b64, tests_archive_b64)
    command = (
        f'RUNTIME_ROOT="{runtime_root}"; '
        f'if [ ! -f "$RUNTIME_ROOT/.ready" ]; then '
        f'rm -rf "$RUNTIME_ROOT"; '
        f'mkdir -p "$RUNTIME_ROOT/support" "$RUNTIME_ROOT/tests"; '
        f"printf '%s' '{support_archive_b64}' | base64 -d | tar -xzf - -C \"$RUNTIME_ROOT/support\"; "
        f"printf '%s' '{tests_archive_b64}' | base64 -d | tar -xzf - -C \"$RUNTIME_ROOT/tests\"; "
        f'touch "$RUNTIME_ROOT/.ready"; '
        f'fi; '
    )
    return command, runtime_root


def build_hidden_pytest_command(
    task_slug: str,
    task_dir: Path,
    *relative_test_paths: str,
    workspace: str,
) -> str:
    prepare_command, runtime_root = _prepare_runtime_command(task_slug, task_dir)
    test_files = " ".join(f'"{runtime_root}/tests/{rel}"' for rel in relative_test_paths)
    return (
        f"set -euo pipefail; "
        f"{prepare_command}"
        f'cd "{runtime_root}/tests" && '
        f'PATHMINT_WORKSPACE_PATH="{workspace}" '
        f'PATHMINT_FIXTURES_ROOT="{runtime_root}/support/fixtures" '
        f'PYTHONDONTWRITEBYTECODE=1 '
        f'PYTHONPATH="{workspace}/src:{workspace}:{runtime_root}/tests:${{PYTHONPATH:-}}" '
        f"python -m pytest -vv -ra --tb=short --maxfail=0 {test_files}"
    )


def build_hidden_script_command(
    task_slug: str,
    task_dir: Path,
    relative_script_path: str,
    *,
    workspace: str,
) -> str:
    prepare_command, runtime_root = _prepare_runtime_command(task_slug, task_dir)
    return (
        f"set -euo pipefail; "
        f"{prepare_command}"
        f'PATHMINT_WORKSPACE_PATH="{workspace}" '
        f'python "{runtime_root}/support/{relative_script_path}"'
    )
