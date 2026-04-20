"""Pathmint coding environment.

The agent receives a markdown prompt describing the `pathmint` library
to build and is graded by running hidden pytest suites against its
implementation. Some task variants start from an empty workspace while
others seed visible starter files before the prompt is shown.
"""

import base64
import io
import logging
import os
import shutil
import tarfile
from typing import Literal

from hud import Environment
from hud.tools.coding import BashTool, EditTool

logger = logging.getLogger(__name__)
SCENARIO_ENV_NAME = "pathmint"
SCENARIO_ID = f"{SCENARIO_ENV_NAME}:coding-task"

env = Environment(SCENARIO_ENV_NAME)

bash_tool = BashTool()
edit_tool = EditTool()

env.add_tool(bash_tool.mcp)
env.add_tool(edit_tool.mcp)


ValidateMode = Literal["baseline_fail", "golden_pass"]

WORKSPACE_DIR = os.environ.get("WORKSPACE_DIR", "/home/ubuntu/workspace")


def make_prompt(description: str) -> str:
    """Format a task description into an agent prompt."""
    return (
        f"Your solution files belong in {WORKSPACE_DIR}.\n"
        "Your shell may start in a different current directory, so create/edit files in that workspace path explicitly.\n"
        "Use bash and editor tools to complete the following task:\n\n"
        f"{description}"
    )


def reset_workspace() -> None:
    """Clear the visible workspace for a deterministic task start."""
    if os.path.isdir(WORKSPACE_DIR):
        for name in os.listdir(WORKSPACE_DIR):
            path = os.path.join(WORKSPACE_DIR, name)
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.unlink(path)
    else:
        os.makedirs(WORKSPACE_DIR, exist_ok=True)


def install_seed_archive(seed_archive_b64: str) -> None:
    """Extract a task-provided seed archive into the visible workspace."""
    archive = base64.b64decode(seed_archive_b64.encode("ascii"))
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        tar.extractall(WORKSPACE_DIR)


@env.scenario("coding-task", required_env_vars=["HUD_API_KEY"])
async def coding_task(
    prompt: str,
    bash_checks: list[dict] | None = None,
    hard_gate_checks: list[dict] | None = None,
    seed_archive_b64: str | None = None,
    validate_mode: ValidateMode | None = None,
):
    """General coding task scenario.

    Runs optional `hard_gate_checks` first: if any check exits non-zero, the
    scenario short-circuits with reward 0.0 and the weighted bash_checks are
    skipped. Otherwise, presents the prompt and grades with weighted
    BashGraders combined via Grade.gather.

    Args:
        prompt: Task instruction shown to the agent.
        bash_checks: List of {"name": str, "command": str, "weight": float}
            dicts for weighted deterministic grading.
        hard_gate_checks: List of {"name": str, "command": str} dicts that
            run as fail-fast gates (e.g. anti-cheating). Non-zero exit from
            any gate forces overall reward to 0.0.
        seed_archive_b64: Optional base64-encoded tar.gz archive to unpack
            into the visible workspace before the prompt is shown.
        validate_mode: Used by validation (baseline_fail / golden_pass).
    """
    from hud.native.graders import BashGrader, Grade
    from hud.tools.types import EvaluationResult, SubScore

    os.makedirs(WORKSPACE_DIR, exist_ok=True)
    reset_workspace()
    if seed_archive_b64:
        install_seed_archive(seed_archive_b64)

    yield make_prompt(prompt)

    if hard_gate_checks:
        gate_graders = [
            BashGrader.grade(
                name=check["name"],
                weight=1.0 / len(hard_gate_checks),
                command=check["command"],
            )
            for check in hard_gate_checks
        ]
        gate_result = await Grade.gather(*gate_graders)
        if gate_result.reward < 1.0:
            failed = [
                s.name for s in (gate_result.subscores or []) if s.value < 1.0
            ]
            logger.warning(
                "Hard gate failed (%s); forcing reward to 0.0 and skipping weighted checks.",
                ", ".join(failed) or "unknown",
            )
            yield EvaluationResult(
                reward=0.0,
                done=True,
                content=f"Hard gate failed: {', '.join(failed) or 'unknown'}",
                subscores=[SubScore(name="hard_gate_failed", value=0.0, weight=1.0)],
            )
            return

    graders = []
    if bash_checks:
        for check in bash_checks:
            graders.append(
                BashGrader.grade(
                    name=check["name"],
                    weight=check.get("weight", 1.0),
                    command=check["command"],
                )
            )

    if not graders:
        graders.append(SubScore(name="no_graders_defined", value=0.0, weight=1.0))

    yield await Grade.gather(*graders)


import tasks  # noqa: E402, F401
