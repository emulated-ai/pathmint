import enum
from typing import Any, Dict, List, Optional, Tuple

from .errors import GenerationError

class InterfaceStyle(enum.Enum):
    POSITIONAL = "positional"
    BUILDER = "builder"

class TagStyle(enum.Enum):
    MERGED = "merged"
    SEPARATE = "separate"

class HttpBackend(enum.Enum):
    NATIVE = "native"
    HTTPX_SYNC = "httpx_sync"
    HTTPX_ASYNC = "httpx_async"
    REQUESTS = "requests"
    AIOHTTP = "aiohttp"

class ModelBackend(enum.Enum):
    NATIVE = "native"
    PYDANTIC = "pydantic"
    MSGSPEC = "msgspec"

class TypeImplementation(enum.Enum):
    DISPLAY = "display"
    FROM_STRING = "from_string"

class UnknownPackagePolicy(enum.Enum):
    GENERATE = "generate"
    ALLOW = "allow"
    DENY = "deny"

class TypePatch:

    def __init__(self, *, rename: Optional[str] = None, derives: Tuple[str, ...] = ()):
        self.rename = rename
        self.derives = list(derives)

class PackageVersion:

    def __init__(self, version: str, rename: Optional[str] = None):
        self.version = version
        self.rename = rename

def _coerce_http_backend(value) -> HttpBackend:
    if isinstance(value, HttpBackend):
        return value
    if isinstance(value, str):
        try:
            return HttpBackend(value.lower())
        except ValueError:
            raise GenerationError(
                f"unsupported http backend: {value!r}"
            )
    raise GenerationError(f"unsupported http backend: {value!r}")

def _coerce_model_backend(value) -> ModelBackend:
    if isinstance(value, ModelBackend):
        return value
    if isinstance(value, str):
        try:
            return ModelBackend(value.lower())
        except ValueError:
            raise GenerationError(
                f"unsupported model backend: {value!r}"
            )
    raise GenerationError(f"unsupported model backend: {value!r}")

class GenerationSettings:

    def __init__(
        self,
        *,
        http_backend: Any = None,
        model_backend: Any = None,
        timeout_seconds: Optional[int] = None,
        interface_style: Any = None,
        tag_style: Any = None,
    ):
        self._http_backend = (
            _coerce_http_backend(http_backend)
            if http_backend is not None else HttpBackend.NATIVE
        )
        self._model_backend = (
            _coerce_model_backend(model_backend)
            if model_backend is not None else ModelBackend.NATIVE
        )
        self._timeout_seconds = timeout_seconds
        self._interface_style = interface_style or InterfaceStyle.POSITIONAL
        self._tag_style = tag_style or TagStyle.MERGED

    @property
    def http_backend(self) -> HttpBackend:
        return self._http_backend

    @property
    def model_backend(self) -> ModelBackend:
        return self._model_backend

    @property
    def timeout_seconds(self) -> Optional[int]:
        return self._timeout_seconds

    @property
    def interface_style(self):
        return self._interface_style

    @property
    def tag_style(self):
        return self._tag_style
