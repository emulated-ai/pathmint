from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .settings import GenerationSettings


@dataclass(frozen=True)
class WorkflowResult:
    source_text: str
    resolved_spec_path: str | Path
    watched_files: list[str]


@dataclass(frozen=True)
class PackageBuildResult:
    package_root: str | Path
    manifest_path: str | Path
    used_inline_runtime: bool
    resolved_spec_path: str | Path
    watched_files: list[str]


def generate_api(
    spec_path: str | Path,
    *,
    package_name: str = "generated_client",
    settings: GenerationSettings | None = None,
) -> WorkflowResult:
    raise NotImplementedError


def write_generated_module(
    spec_path: str | Path,
    output_dir: str | Path,
    package_name: str,
    *,
    settings: GenerationSettings | None = None,
) -> WorkflowResult:
    raise NotImplementedError


def build_standalone_package(
    spec_path: str | Path,
    output_dir: str | Path,
    package_name: str,
    version: str = "0.1.0",
    *,
    settings: GenerationSettings | None = None,
    include_runtime: bool | None = None,
) -> PackageBuildResult:
    raise NotImplementedError
