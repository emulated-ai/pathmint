from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

ByteStream = bytes
ResponseValue = Any


@dataclass
class Request:
    method: str
    url: str
    headers: Mapping[str, str] | None = None
    body: bytes | None = None


class ClientError(Exception):
    pass


class InvalidRequestError(ClientError):
    pass


class CommunicationError(ClientError):
    pass


class InvalidUpgradeError(ClientError):
    pass


class ErrorResponseError(ClientError):
    pass


class ResponseBodyError(ClientError):
    pass


class InvalidResponsePayloadError(ClientError):
    pass


class UnexpectedResponseError(ClientError):
    pass


def encode_path(value: object) -> str:
    raise NotImplementedError


def serialize_query_param(value: object) -> str:
    raise NotImplementedError


def serialize_form_body(data: Mapping[str, object]) -> bytes:
    raise NotImplementedError


def runtime_source() -> str:
    raise NotImplementedError
