import asyncio
import json
import urllib.parse
from typing import Any, AsyncIterator, Callable, Dict, List, Optional, Tuple

__all__ = [
    'ByteStream',
    'Request',
    'ResponseValue',
    'ClientError',
    'InvalidRequestError',
    'CommunicationError',
    'InvalidUpgradeError',
    'ErrorResponseError',
    'ResponseBodyError',
    'InvalidResponsePayloadError',
    'UnexpectedResponseError',
    'encode_path',
    'serialize_query_param',
    'serialize_form_body',
]

_RETRYABLE = frozenset({429, 502, 503, 504})
_PATH_CHARS_TO_ENCODE = set(' "#<>?`{}/%')

class ClientError(Exception):

    def status(self) -> Optional[int]:
        return None

    def is_retryable(self) -> bool:
        return False

class InvalidRequestError(ClientError):

    def __init__(self, message: str):
        super().__init__(f"Invalid Request: {message}")
        self.detail = message

class CommunicationError(ClientError):

    def __init__(self, cause: Exception):
        super().__init__(f"Communication Error: {cause}")
        self.cause = cause

    def is_retryable(self) -> bool:
        return True

class InvalidUpgradeError(ClientError):

    def __init__(self, message: str, *, status_code: Optional[int] = None):
        super().__init__(f"Invalid Response Upgrade: {message}")
        self._status_code = status_code
        self.detail = message

    def status(self) -> Optional[int]:
        return self._status_code

class ResponseBodyError(ClientError):

    def __init__(self, cause: Exception, *, status_code: Optional[int] = None):
        super().__init__(f"Invalid Response Body Bytes: {cause}")
        self.cause = cause
        self._status_code = status_code

    def status(self) -> Optional[int]:
        return self._status_code

class InvalidResponsePayloadError(ClientError):

    def __init__(self, body: bytes, cause: Exception):
        super().__init__(f"Invalid Response Payload ({body!r}): {cause}")
        self.body = body
        self.cause = cause

class UnexpectedResponseError(ClientError):

    def __init__(self, status_code: int, headers: Optional[Dict[str, str]] = None,
                 body: Any = None):
        super().__init__(f"Unexpected Response: status={status_code}")
        self._status_code = status_code
        self._headers = headers or {}
        self.body = body

    def status(self) -> Optional[int]:
        return self._status_code

    def is_retryable(self) -> bool:
        return self._status_code in _RETRYABLE

class ErrorResponseError(ClientError):

    def __init__(self, response_value: "ResponseValue"):
        self.response_value = response_value
        super().__init__(
            f"Error Response: status: {response_value.status()}; "
            f"value: {response_value.inner!r}"
        )

    def status(self) -> Optional[int]:
        return self.response_value.status()

    def is_retryable(self) -> bool:
        s = self.response_value.status()
        return s in _RETRYABLE if s is not None else False

class ByteStream:

    def __init__(self, inner):
        self._inner = inner

    def into_inner(self):
        return self._inner

class Request:

    def __init__(self, method: str, url: str, headers: Dict[str, str],
                 content: Optional[bytes]):
        self.method = method
        self.url = url
        self.headers = headers
        self.content = content

class ResponseValue:

    def __init__(self, inner: Any, status_code: int,
                 headers: Optional[Dict[str, str]] = None):
        self.inner = inner
        self._status_code = status_code
        self._headers = headers or {}

    def status(self) -> int:
        return self._status_code

    def headers(self) -> Dict[str, str]:
        return self._headers

    def into_inner(self):
        return self.inner

    @classmethod
    def new(cls, inner: Any, status_code: int,
            headers: Optional[Dict[str, str]] = None) -> "ResponseValue":
        return cls(inner=inner, status_code=status_code, headers=headers)

def encode_path(segment: str) -> str:
    result = []
    for ch in segment:
        if ch in _PATH_CHARS_TO_ENCODE or ord(ch) < 0x20:
            result.append(urllib.parse.quote(ch, safe=''))
        else:
            result.append(ch)
    return ''.join(result)

def serialize_query_param(name: str, value) -> str:
    if value is None:
        return ''

    if isinstance(value, bool):
        return urllib.parse.urlencode([(name, 'true' if value else 'false')])

    if isinstance(value, (int, float, str)):
        return urllib.parse.urlencode([(name, str(value))])

    if isinstance(value, (list, tuple)):
        if not value:
            return ''
        return urllib.parse.urlencode([(name, str(v)) for v in value])

    if isinstance(value, dict):
        if not value:
            return ''
        return urllib.parse.urlencode([(k, str(v)) for k, v in value.items()])

    if hasattr(value, 'value'):
        return urllib.parse.urlencode([(name, str(value.value))])

    return urllib.parse.urlencode([(name, str(value))])

def serialize_form_body(data) -> Tuple[str, bytes]:
    content_type = 'application/x-www-form-urlencoded'
    try:
        if isinstance(data, dict):
            encoded = urllib.parse.urlencode(data)
        elif hasattr(data, '__dict__'):
            encoded = urllib.parse.urlencode({
                k: v for k, v in data.__dict__.items()
                if not k.startswith('_') and v is not None
            })
        else:
            encoded = urllib.parse.urlencode(data)
        return content_type, encoded.encode('utf-8')
    except Exception:
        raise InvalidRequestError("failed to serialize body")

class _TypedRecord:

    __slots__ = ('_data',)

    def __init__(self, data):
        object.__setattr__(self, '_data', data)

    def __getattr__(self, name):
        data = object.__getattribute__(self, '_data')
        if isinstance(data, dict):
            if name in data:
                value = data[name]
            elif name.replace('_', '-') in data:
                value = data[name.replace('_', '-')]
            else:
                raise AttributeError(name)
            return _wrap_model(value)
        raise AttributeError(name)

    def __repr__(self):
        return f"_TypedRecord({self._data!r})"

def _wrap_model(value):
    if isinstance(value, dict):
        return _TypedRecord(value)
    if isinstance(value, list):
        return [_wrap_model(item) for item in value]
    return value

def _normalize_to_wire(spec: Dict[str, Any], values: Dict[str, Any]) -> Dict[str, Any]:
    pairs = {}
    for normalized, wire, *_ in spec:
        pairs[wire] = values.get(normalized)
    return pairs

def _build_url(base_url: str, path_template: str,
               path_params: List[Tuple[str, str]],
               query_params: List[Tuple[str, str, bool]],
               values: Dict[str, Any]) -> str:
    encoded = {}
    for normalized, wire in path_params:
        raw = values.get(normalized)
        if raw is None:
            raise InvalidRequestError(f"missing required path parameter: {wire}")
        encoded[wire] = encode_path(str(raw))

    path = path_template
    for _, wire in path_params:
        path = path.replace('{' + wire + '}', encoded[wire])

    query_pairs: List[Tuple[str, str]] = []
    for normalized, wire, _required in query_params:
        val = values.get(normalized)
        if val is None:
            continue
        if isinstance(val, bool):
            query_pairs.append((wire, 'true' if val else 'false'))
        elif isinstance(val, (list, tuple)):
            for item in val:
                query_pairs.append((wire, str(item)))
        else:
            query_pairs.append((wire, str(val)))

    url = base_url.rstrip('/') + path
    if query_pairs:
        url = url + '?' + urllib.parse.urlencode(query_pairs)
    return url

def _build_headers(spec_headers: List[Tuple[str, str, bool]],
                   values: Dict[str, Any],
                   accept_json: bool,
                   body_json: bool) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    if accept_json:
        headers['Accept'] = 'application/json'
    if body_json:
        headers['Content-Type'] = 'application/json'
    for normalized, wire, _required in spec_headers:
        val = values.get(normalized)
        if val is None:
            continue
        headers[wire] = str(val)
    return headers

def _decode_json_body(raw: bytes) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw.decode('utf-8'))
    except Exception as exc:
        raise ResponseBodyError(exc)

def _finalize_success(op: Dict[str, Any], status: int, raw: bytes,
                      model_backend: str) -> Any:
    response_kind = op.get('response_kind', 'json')
    if response_kind == 'empty' or status == 204 or not raw:
        return None
    if response_kind == 'bytes':
        return raw
    decoded = _decode_json_body(raw)
    if model_backend == 'native':
        return decoded
    return _wrap_model(decoded)

def _finalize_error(status: int, headers: Dict[str, str], raw: bytes):
    try:
        body = _decode_json_body(raw)
    except ResponseBodyError:
        body = None
    rv = ResponseValue(inner=body, status_code=status, headers=headers)
    raise ErrorResponseError(rv)

async def _send_http(method: str, url: str, headers: Dict[str, str],
                     body: Optional[bytes], timeout: Optional[float],
                     http_backend: str) -> Tuple[int, Dict[str, str], bytes]:
    try:
        if http_backend == 'native':
            return await _send_native(method, url, headers, body, timeout)
        if http_backend == 'requests':
            return await _send_requests(method, url, headers, body, timeout)
        if http_backend == 'httpx_sync':
            return await _send_httpx_sync(method, url, headers, body, timeout)
        if http_backend == 'httpx_async':
            return await _send_httpx_async(method, url, headers, body, timeout)
        if http_backend == 'aiohttp':
            return await _send_aiohttp(method, url, headers, body, timeout)
    except (CommunicationError, ErrorResponseError,
            InvalidUpgradeError, InvalidRequestError):
        raise
    except Exception as exc:
        raise CommunicationError(exc)
    raise InvalidRequestError(f"unknown http backend: {http_backend!r}")

async def _send_native(method, url, headers, body, timeout):
    import urllib.request
    import urllib.error

    def _do():
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                return resp.status, dict(resp.headers.items()), raw
        except urllib.error.HTTPError as exc:
            raw = exc.read() if exc.fp is not None else b''
            return exc.code, dict(exc.headers.items()) if exc.headers else {}, raw
    return await asyncio.to_thread(_do)

async def _send_requests(method, url, headers, body, timeout):
    import requests

    def _do():
        resp = requests.request(
            method=method, url=url, headers=headers,
            data=body, timeout=timeout,
        )
        return resp.status_code, dict(resp.headers), resp.content
    return await asyncio.to_thread(_do)

async def _send_httpx_sync(method, url, headers, body, timeout):
    import httpx

    def _do():
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(
                method=method, url=url, headers=headers, content=body,
            )
            return resp.status_code, dict(resp.headers), resp.content
    return await asyncio.to_thread(_do)

async def _send_httpx_async(method, url, headers, body, timeout):
    import httpx
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.request(
            method=method, url=url, headers=headers, content=body,
        )
        return resp.status_code, dict(resp.headers), resp.content

async def _send_aiohttp(method, url, headers, body, timeout):
    import aiohttp
    from yarl import URL
    client_timeout = aiohttp.ClientTimeout(total=timeout) if timeout else None
    async with aiohttp.ClientSession(timeout=client_timeout) as session:
        async with session.request(method=method, url=URL(url, encoded=True),
                                   headers=headers, data=body) as resp:
            raw = await resp.read()
            return resp.status, {k: v for k, v in resp.headers.items()}, raw

async def _run(base_url: str, timeout_seconds: Optional[float],
               http_backend: str, model_backend: str,
               op: Dict[str, Any], values: Dict[str, Any]) -> Any:
    method = op['method']
    path_params = op.get('path_params', [])
    query_params = op.get('query_params', [])
    header_params = op.get('header_params', [])
    has_body = op.get('body', False)
    response_kind = op.get('response_kind', 'json')

    url = _build_url(base_url, op['path'], path_params, query_params, values)

    body_bytes: Optional[bytes] = None
    body_is_json = False
    if has_body:
        body_value = values.get('body')
        body_bytes = json.dumps(body_value).encode('utf-8') if body_value is not None else None
        body_is_json = True

    accept_json = response_kind == 'json'
    headers = _build_headers(header_params, values, accept_json=accept_json,
                             body_json=body_is_json)

    status, resp_headers, raw = await _send_http(
        method, url, headers, body_bytes, timeout_seconds, http_backend,
    )

    if 200 <= status < 300:
        return _finalize_success(op, status, raw, model_backend)
    _finalize_error(status, resp_headers, raw)

async def _run_iter(base_url: str, timeout_seconds: Optional[float],
                    http_backend: str, model_backend: str,
                    op: Dict[str, Any], values: Dict[str, Any]) -> AsyncIterator[Any]:
    pagination_params = {'limit', 'page_token'}
    first_values = dict(values)
    first_values.setdefault('page_token', None)

    current_values = first_values
    while True:
        page = await _run(base_url, timeout_seconds, http_backend, 'native',
                          op, current_values)
        items = page.get('items', []) if isinstance(page, dict) else []
        if model_backend == 'native':
            for item in items:
                yield item
        else:
            for item in items:
                yield _wrap_model(item)
        next_token = page.get('next_page_token') if isinstance(page, dict) else None
        if not next_token:
            return
        current_values = {k: v for k, v in values.items() if k in pagination_params}
        current_values['page_token'] = next_token

async def _run_upgrade(base_url: str, http_backend: str,
                       op: Dict[str, Any], values: Dict[str, Any]):
    if http_backend != 'aiohttp':
        raise InvalidUpgradeError(
            f"websocket upgrade is not supported for http backend {http_backend!r}"
        )
    import aiohttp
    from yarl import URL

    path_params = op.get('path_params', [])
    query_params = op.get('query_params', [])
    url = _build_url(base_url, op['path'], path_params, query_params, values)

    bg_loop, bg_thread = _start_background_loop()

    async def _open():
        session = aiohttp.ClientSession()
        try:
            ws = await session.ws_connect(URL(url, encoded=True))
        except Exception as exc:
            await session.close()
            raise CommunicationError(exc)
        return session, ws

    try:
        session, ws = asyncio.run_coroutine_threadsafe(_open(), bg_loop).result()
    except BaseException:
        _stop_background_loop(bg_loop, bg_thread)
        raise
    return _WebsocketConnection(session, ws, bg_loop, bg_thread)

def _start_background_loop():
    import threading
    loop = asyncio.new_event_loop()
    ready = threading.Event()

    def _runner():
        asyncio.set_event_loop(loop)
        ready.set()
        loop.run_forever()

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    ready.wait()
    return loop, thread

def _stop_background_loop(loop, thread):
    loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=2)
    try:
        loop.close()
    except Exception:
        pass

class _WebsocketConnection:

    def __init__(self, session, ws, bg_loop, bg_thread):
        self._session = session
        self._ws = ws
        self._bg_loop = bg_loop
        self._bg_thread = bg_thread

    def _submit(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self._bg_loop).result()

    async def send_json(self, payload):
        self._submit(self._ws.send_json(payload))

    async def receive_json(self):
        return self._submit(self._ws.receive_json())

    async def close(self):
        try:
            self._submit(self._ws.close())
        finally:
            try:
                self._submit(self._session.close())
            finally:
                _stop_background_loop(self._bg_loop, self._bg_thread)
