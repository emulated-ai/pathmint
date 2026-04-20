from typing import Any, Dict, List, Optional, Tuple

_HTTP_METHODS = ('get', 'put', 'post', 'delete', 'options', 'head', 'patch', 'trace')

def _normalize_name(wire: str) -> str:
    out = ''.join(ch if ch.isalnum() or ch == '_' else '_' for ch in wire)
    if out and out[0].isdigit():
        out = '_' + out
    return out or '_param'

def _classify_response(responses: Dict[str, Any]) -> str:
    success_codes = [code for code in responses if code.startswith('2') or code == 'default']
    if not success_codes:
        return 'json'
    only_empty = True
    has_bytes = False
    has_json = False
    for code in success_codes:
        resp = responses.get(code) or {}
        content = resp.get('content') or {}
        if not content:
            continue
        only_empty = False
        if 'application/octet-stream' in content:
            has_bytes = True
        if 'application/json' in content:
            has_json = True
    if only_empty:
        return 'empty'
    if has_bytes and not has_json:
        return 'bytes'
    return 'json'

def _has_error_response(responses: Dict[str, Any]) -> bool:
    for code, resp in responses.items():
        if code.startswith('4') or code.startswith('5'):
            if (resp or {}).get('content'):
                return True
    return False

def _collect_params(operation: Dict[str, Any], path_level: List[Any]) -> Tuple[
        List[Tuple[str, str, bool]], List[Tuple[str, str, bool]], List[Tuple[str, str, bool]]]:
    path_p: List[Tuple[str, str, bool]] = []
    query_p: List[Tuple[str, str, bool]] = []
    header_p: List[Tuple[str, str, bool]] = []
    raw_params = list(path_level or []) + list(operation.get('parameters') or [])
    for p in raw_params:
        if not isinstance(p, dict):
            continue
        wire = p.get('name')
        if not wire:
            continue
        where = p.get('in')
        required = bool(p.get('required', False))
        normalized = _normalize_name(wire)
        entry = (normalized, wire, required)
        if where == 'path':
            path_p.append(entry)
        elif where == 'query':
            query_p.append(entry)
        elif where == 'header':
            header_p.append(entry)
    return path_p, query_p, header_p

def _operation_model(path: str, method: str, operation: Dict[str, Any],
                     path_level_params: List[Any]) -> Dict[str, Any]:
    op_id = operation['operationId']
    path_p, query_p, header_p = _collect_params(operation, path_level_params)
    responses = operation.get('responses') or {}
    response_kind = _classify_response(responses)
    has_body = 'requestBody' in operation
    is_paginated = 'x-pathmint-pagination' in operation
    upgrade = operation.get('x-pathmint-upgrade')
    return {
        'operation_id': op_id,
        'method': method.upper(),
        'path': path,
        'path_params': path_p,
        'query_params': query_p,
        'header_params': header_p,
        'body': has_body,
        'response_kind': response_kind,
        'has_error_schema': _has_error_response(responses),
        'paginated': is_paginated,
        'upgrade': upgrade,
    }

def _iter_operations(document: Dict[str, Any]):
    paths = document.get('paths') or {}
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        path_level_params = path_item.get('parameters') or []
        for method in _HTTP_METHODS:
            op = path_item.get(method)
            if op is None:
                continue
            yield _operation_model(path, method, op, path_level_params)

def _method_signature(op: Dict[str, Any]) -> str:
    parts: List[str] = ['self']
    kw_opened = False

    def _ensure_kw():
        nonlocal kw_opened
        if not kw_opened:
            parts.append('*')
            kw_opened = True

    ordered: List[Tuple[str, bool]] = []
    for normalized, _wire, required in op['path_params']:
        ordered.append((normalized, required))
    for normalized, _wire, required in op['query_params']:
        ordered.append((normalized, required))
    for normalized, _wire, required in op['header_params']:
        ordered.append((normalized, required))

    if ordered:
        _ensure_kw()
        for name, required in ordered:
            parts.append(name if required else f"{name}=None")

    if op['body']:
        _ensure_kw()
        parts.append('body')

    return ', '.join(parts)

def _op_literal(op: Dict[str, Any]) -> str:
    payload = {
        'method': op['method'],
        'path': op['path'],
        'path_params': [(n, w) for n, w, _r in op['path_params']],
        'query_params': [(n, w, r) for n, w, r in op['query_params']],
        'header_params': [(n, w, r) for n, w, r in op['header_params']],
        'body': op['body'],
        'response_kind': op['response_kind'],
        'paginated': op['paginated'],
    }
    return repr(payload)

def _method_call_values(op: Dict[str, Any]) -> str:
    items: List[str] = []
    for normalized, _w, _r in op['path_params']:
        items.append(f"'{normalized}': {normalized}")
    for normalized, _w, _r in op['query_params']:
        items.append(f"'{normalized}': {normalized}")
    for normalized, _w, _r in op['header_params']:
        items.append(f"'{normalized}': {normalized}")
    if op['body']:
        items.append("'body': body")
    return '{' + ', '.join(items) + '}'

def _iter_signature(op: Dict[str, Any]) -> str:
    parts: List[str] = ['self']
    kw_params: List[Tuple[str, bool]] = []
    for normalized, _wire, required in op['query_params']:
        if normalized in ('page_token',):
            continue
        kw_params.append((normalized, required))
    for normalized, _wire, required in op['path_params']:
        kw_params.append((normalized, required))
    for normalized, _wire, required in op['header_params']:
        kw_params.append((normalized, required))
    if kw_params:
        parts.append('*')
        for name, required in kw_params:
            parts.append(name if required else f"{name}=None")
    return ', '.join(parts)

def _iter_call_values(op: Dict[str, Any]) -> str:
    items: List[str] = []
    for normalized, _w, _r in op['path_params']:
        items.append(f"'{normalized}': {normalized}")
    for normalized, _w, _r in op['query_params']:
        if normalized == 'page_token':
            continue
        items.append(f"'{normalized}': {normalized}")
    for normalized, _w, _r in op['header_params']:
        items.append(f"'{normalized}': {normalized}")
    return '{' + ', '.join(items) + '}'

def generate_source(document: Dict[str, Any], *,
                    http_backend: str = 'native',
                    model_backend: str = 'native',
                    timeout_seconds: Optional[int] = None,
                    runtime_import: str = 'pathmint.runtime') -> str:
    ops = list(_iter_operations(document))

    lines: List[str] = []
    lines.append('"""Generated by pathmint. Do not edit."""')
    lines.append('')
    lines.append(f'from {runtime_import} import (')
    lines.append('    _run as _pathmint_run,')
    lines.append('    _run_iter as _pathmint_run_iter,')
    lines.append('    _run_upgrade as _pathmint_run_upgrade,')
    lines.append('    ByteStream,')
    lines.append('    Request,')
    lines.append('    ResponseValue,')
    lines.append('    ClientError,')
    lines.append('    InvalidRequestError,')
    lines.append('    CommunicationError,')
    lines.append('    InvalidUpgradeError,')
    lines.append('    ErrorResponseError,')
    lines.append('    ResponseBodyError,')
    lines.append('    InvalidResponsePayloadError,')
    lines.append('    UnexpectedResponseError,')
    lines.append(')')
    lines.append('')
    lines.append(f'_HTTP_BACKEND = {http_backend!r}')
    lines.append(f'_MODEL_BACKEND = {model_backend!r}')
    lines.append(f'_DEFAULT_TIMEOUT = {timeout_seconds!r}')
    lines.append('')
    lines.append('_OPERATIONS = {')
    for op in ops:
        lines.append(f"    {op['operation_id']!r}: {_op_literal(op)},")
    lines.append('}')
    lines.append('')
    lines.append('')
    lines.append('class Client:')
    lines.append('    """Generated OpenAPI client."""')
    lines.append('')
    lines.append('    def __init__(self, base_url, *, timeout_seconds=None):')
    lines.append('        self._base_url = base_url')
    lines.append('        self._timeout_seconds = timeout_seconds if timeout_seconds is not None else _DEFAULT_TIMEOUT')
    lines.append('')

    for op in ops:
        op_id = op['operation_id']
        if op['upgrade'] == 'websocket':
            lines.append(f'    async def {op_id}({_method_signature(op)}):')
            lines.append(f'        return await _pathmint_run_upgrade(')
            lines.append(f'            self._base_url, _HTTP_BACKEND,')
            lines.append(f"            _OPERATIONS[{op_id!r}], {_method_call_values(op)},")
            lines.append(f'        )')
            lines.append('')
            continue

        lines.append(f'    async def {op_id}({_method_signature(op)}):')
        lines.append(f'        return await _pathmint_run(')
        lines.append(f'            self._base_url, self._timeout_seconds,')
        lines.append(f'            _HTTP_BACKEND, _MODEL_BACKEND,')
        lines.append(f"            _OPERATIONS[{op_id!r}], {_method_call_values(op)},")
        lines.append(f'        )')
        lines.append('')

        if op['paginated']:
            lines.append(f'    async def {op_id}_iter({_iter_signature(op)}):')
            lines.append(f'        async for item in _pathmint_run_iter(')
            lines.append(f'            self._base_url, self._timeout_seconds,')
            lines.append(f'            _HTTP_BACKEND, _MODEL_BACKEND,')
            lines.append(f"            _OPERATIONS[{op_id!r}], {_iter_call_values(op)},")
            lines.append(f'        ):')
            lines.append(f'            yield item')
            lines.append('')

    return '\n'.join(lines) + '\n'
