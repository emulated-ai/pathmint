from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class HttpBackend(str, Enum):
    NATIVE = "native"
    HTTPX_SYNC = "httpx_sync"
    HTTPX_ASYNC = "httpx_async"
    REQUESTS = "requests"
    AIOHTTP = "aiohttp"


class ModelBackend(str, Enum):
    NATIVE = "native"
    PYDANTIC = "pydantic"
    MSGSPEC = "msgspec"


@dataclass(frozen=True)
class GenerationSettings:
    http_backend: HttpBackend | str = HttpBackend.NATIVE
    model_backend: ModelBackend | str = ModelBackend.NATIVE
    timeout_seconds: float = 30.0
