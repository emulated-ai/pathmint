from __future__ import annotations

from pathlib import Path
from typing import Any


def load_openapi_document(path: str | Path) -> dict[str, Any]:
    raise NotImplementedError


def validate_openapi(document: dict[str, Any]) -> None:
    raise NotImplementedError
