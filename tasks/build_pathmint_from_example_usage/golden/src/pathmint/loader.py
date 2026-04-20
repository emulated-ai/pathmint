import json
from pathlib import Path
from typing import Any, Dict, Union

from .errors import GenerationError, UnexpectedFormatError

_HTTP_METHODS = ('get', 'put', 'post', 'delete', 'options', 'head', 'patch', 'trace')

def load_openapi_document(path: Union[str, Path]) -> Dict[str, Any]:
    path = Path(path)
    path_str = str(path)

    try:
        content = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        raise UnexpectedFormatError(f"could not read file {path_str}")
    except OSError as exc:
        raise UnexpectedFormatError(f"could not read file {path_str}: {exc}")

    try:
        doc = json.loads(content)
        if isinstance(doc, dict):
            return doc
    except (json.JSONDecodeError, ValueError):
        pass

    try:
        import yaml
        doc = yaml.safe_load(content)
        if isinstance(doc, dict):
            return doc
    except Exception:
        pass

    raise UnexpectedFormatError(f"failed to parse {path_str}")

def validate_openapi(doc: Dict[str, Any]) -> None:
    openapi_version = str(doc.get('openapi', '')).strip()
    if not openapi_version.startswith('3.0.'):
        raise UnexpectedFormatError(
            f"unsupported OpenAPI version {openapi_version!r}"
        )

    paths = doc.get('paths', {}) or {}
    seen_op_ids = set()

    for path_name, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        if '$ref' in path_item:
            raise GenerationError(
                f"path {path_name} uses a $ref to a path item, which is not supported"
            )

        for method in _HTTP_METHODS:
            operation = path_item.get(method)
            if operation is None:
                continue

            op_id = operation.get('operationId')
            if op_id is None:
                raise GenerationError(
                    f"operation at path {path_name} ({method.upper()}) is missing an operationId"
                )

            if op_id in seen_op_ids:
                raise GenerationError(
                    f"duplicate operation id {op_id!r} at path {path_name}"
                )
            seen_op_ids.add(op_id)

def resolve_ref(doc: Dict[str, Any], value: Any) -> Any:
    if isinstance(value, dict) and '$ref' in value:
        return _resolve_json_ref(doc, value['$ref'])
    return value

def _resolve_json_ref(doc: Dict[str, Any], ref_path: str) -> Any:
    if not ref_path.startswith('#/'):
        raise GenerationError(f"external references not supported: {ref_path}")

    parts = ref_path[2:].split('/')
    current: Any = doc
    for part in parts:
        part = part.replace('~1', '/').replace('~0', '~')
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            raise GenerationError(f"cannot resolve reference: {ref_path}")
    return current
