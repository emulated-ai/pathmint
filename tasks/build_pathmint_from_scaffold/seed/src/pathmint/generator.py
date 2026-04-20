from __future__ import annotations

from pathlib import Path
from typing import Any

from .settings import GenerationSettings


class Generator:
    def __init__(self, settings: GenerationSettings | None = None) -> None:
        self.settings = settings or GenerationSettings()

    def write_package(
        self,
        document: dict[str, Any],
        output_dir: str | Path,
        package_name: str,
    ) -> Path:
        raise NotImplementedError
