"""Build-time helper for hidden task dependencies."""

from __future__ import annotations

from pathlib import Path


def stage_support_assets(tasks_root: Path, requirements_path: Path) -> None:
    requirements: set[str] = set()

    for task_dir in tasks_root.iterdir():
        if not task_dir.is_dir():
            continue

        req_path = task_dir / "requirements.hidden.txt"
        if req_path.exists():
            for line in req_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    requirements.add(line)

    if requirements:
        requirements_path.write_text(
            "\n".join(sorted(requirements)) + "\n",
            encoding="utf-8",
        )
    elif requirements_path.exists():
        requirements_path.unlink()


def main() -> None:
    stage_support_assets(
        tasks_root=Path("/mcp_server/tasks"),
        requirements_path=Path("/tmp/pathmint_hidden_requirements.txt"),
    )


if __name__ == "__main__":
    main()
