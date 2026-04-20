import argparse
import sys
from pathlib import Path
from typing import List, Optional

from .errors import GenerationError, UnexpectedFormatError
from .packaging import build_standalone_package
from .types import GenerationSettings, HttpBackend, ModelBackend

_HTTP_CHOICES = [b.value for b in HttpBackend]
_MODEL_CHOICES = [b.value for b in ModelBackend]

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='pathmint',
        description='Generate a Python client package from an OpenAPI 3.0.x spec.',
    )
    parser.add_argument('-i', '--input', required=True,
                        help='Path to the OpenAPI document (JSON or YAML).')
    parser.add_argument('-o', '--output', required=True,
                        help='Output directory for the generated package.')
    parser.add_argument('-n', '--name', required=True,
                        help='Generated package name.')
    parser.add_argument('--http-backend', default='native',
                        help='HTTP backend for the generated client.')
    parser.add_argument('--model-backend', default='native',
                        help='Model backend for the generated client.')
    parser.add_argument('--include-runtime', action='store_true',
                        help='Vendor the pathmint runtime into the output package.')
    parser.add_argument('--version', default='0.1.0',
                        help='Version string for the generated package.')
    return parser

def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.exists():
        sys.stderr.write(
            f"error: input spec path does not exist: {input_path}\n"
        )
        return 2

    if args.http_backend not in _HTTP_CHOICES:
        sys.stderr.write(
            f"error: unknown http backend {args.http_backend!r}. "
            f"Supported: {', '.join(_HTTP_CHOICES)}\n"
        )
        return 2

    if args.model_backend not in _MODEL_CHOICES:
        sys.stderr.write(
            f"error: unknown model backend {args.model_backend!r}. "
            f"Supported: {', '.join(_MODEL_CHOICES)}\n"
        )
        return 2

    try:
        settings = GenerationSettings(
            http_backend=args.http_backend,
            model_backend=args.model_backend,
        )
        build_standalone_package(
            str(input_path), args.output, args.name,
            version=args.version, settings=settings,
            include_runtime=args.include_runtime,
        )
    except (GenerationError, UnexpectedFormatError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    except Exception as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
