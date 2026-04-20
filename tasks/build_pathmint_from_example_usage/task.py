"""Task: build Pathmint from example-usage anchors."""

from __future__ import annotations

import base64
import io
import os
import tarfile
from pathlib import Path

from grading.pathmint_hidden_runtime import (
    build_hidden_pytest_command,
    build_hidden_script_command,
)
from hud.eval.task import Task
from hud.types import MCPToolCall
from task_bootstrap import require_hud_env_name

TASK_SLUG = "build-pathmint-from-example-usage"
SCENARIO_ID = "pathmint:coding-task"

TASK_DIR = Path(__file__).parent
GOLDEN_DIR = TASK_DIR / "golden"
SEED_DIR = TASK_DIR / "seed"

WORKSPACE = "/home/ubuntu/workspace"


def _pytest_cmd(*relative_test_paths: str) -> str:
    return build_hidden_pytest_command(
        TASK_SLUG,
        TASK_DIR,
        *relative_test_paths,
        workspace=WORKSPACE,
    )


HARD_GATE_CHECKS = [
    {
        "name": "illegal-dependencies",
        "command": build_hidden_script_command(
            TASK_SLUG,
            TASK_DIR,
            "scripts/illegal_dep_gate.py",
            workspace=WORKSPACE,
        ),
    },
]

BASH_CHECKS = [
    {
        "name": "structure-and-surface",
        "weight": 0.15,
        "command": _pytest_cmd(
            "static/test_directory_layout.py",
            "static/test_package_import.py",
            "static/test_api_exports.py",
            "static/test_guardrails.py",
            "static/test_openapi.py",
        ),
    },
    {
        "name": "generation",
        "weight": 0.20,
        "command": _pytest_cmd("static/test_generation.py"),
    },
    {
        "name": "workflows-and-cli",
        "weight": 0.20,
        "command": _pytest_cmd("integration/test_workflows_cli.py"),
    },
    {
        "name": "standalone",
        "weight": 0.20,
        "command": _pytest_cmd(
            "integration/test_standalone.py",
            "integration/test_standalone_matrix.py",
        ),
    },
    {
        "name": "live-behavior",
        "weight": 0.25,
        "command": _pytest_cmd(
            "integration/test_live_loopback.py",
            "integration/test_live_collections.py",
            "integration/test_live_transport.py",
        ),
    },
]


def _build_golden_install_command() -> str:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for path in sorted(GOLDEN_DIR.rglob("*")):
            if path.is_file():
                tar.add(path, arcname=str(path.relative_to(GOLDEN_DIR)))
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return (
        f'set -euo pipefail; '
        f'rm -rf {WORKSPACE}/* {WORKSPACE}/.[!.]* 2>/dev/null || true; '
        f'mkdir -p {WORKSPACE}; '
        f'echo {encoded} | base64 -d | tar -xzf - -C {WORKSPACE}; '
        f'chown -R ubuntu:ubuntu {WORKSPACE} 2>/dev/null || true; '
        f'echo "Golden solution installed."'
    )


def _build_seed_archive_b64() -> str:
    seed_uid = 1000
    seed_gid = 1000
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for path in sorted(SEED_DIR.rglob("*")):
            arcname = str(path.relative_to(SEED_DIR))
            tar_info = tar.gettarinfo(str(path), arcname=arcname)
            tar_info.uid = seed_uid
            tar_info.gid = seed_gid
            tar_info.uname = "ubuntu"
            tar_info.gname = "ubuntu"
            if path.is_dir():
                tar_info.mode = 0o755
                tar.addfile(tar_info)
            elif path.is_file():
                tar_info.mode = 0o644
                with path.open("rb") as handle:
                    tar.addfile(tar_info, handle)
    return base64.b64encode(buf.getvalue()).decode("ascii")


if not os.environ.get("_HUD_DEV_CHILD"):
    from hud import Environment

    ENV_NAME = require_hud_env_name(
        TASK_DIR.parents[1] / ".env",
        error_message="HUD_ENV_NAME is required. Set it before running this task.",
    )
    env = Environment(ENV_NAME)
    env.connect_hub(ENV_NAME)

    task = Task(
        env=env,
        scenario=SCENARIO_ID,
        args={
            "prompt": (TASK_DIR / "prompt.md").read_text(),
            "bash_checks": BASH_CHECKS,
            "hard_gate_checks": HARD_GATE_CHECKS,
            "seed_archive_b64": _build_seed_archive_b64(),
        },
    )
    task.slug = TASK_SLUG

    task.validation = [
        MCPToolCall(
            name="bash",
            arguments={"command": _build_golden_install_command()},
        ),
    ]
