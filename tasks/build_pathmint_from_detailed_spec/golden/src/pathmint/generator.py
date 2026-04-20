import shutil
from pathlib import Path
from typing import Any, Dict, Optional, Union

from . import codegen
from .errors import GenerationError
from .loader import validate_openapi
from .types import GenerationSettings, HttpBackend, ModelBackend

class Generator:

    def __init__(self, settings: Optional[GenerationSettings] = None):
        self._settings = settings or GenerationSettings()

    def generate_source(self, document: Dict[str, Any], *,
                        runtime_import: str = 'pathmint.runtime') -> str:
        validate_openapi(document)
        return codegen.generate_source(
            document,
            http_backend=_backend_value(self._settings.http_backend),
            model_backend=_backend_value(self._settings.model_backend),
            timeout_seconds=self._settings.timeout_seconds,
            runtime_import=runtime_import,
        )

    def write_package(self, document: Dict[str, Any],
                      output_dir: Union[str, Path],
                      package_name: str,
                      *, runtime_import: str = 'pathmint.runtime') -> Path:
        output_dir = Path(output_dir)
        validate_openapi(document)

        import_name = package_name.replace('-', '_')
        pkg_dir = output_dir / import_name
        init_path = pkg_dir / '__init__.py'
        created_paths = []

        try:
            if not output_dir.exists():
                output_dir.mkdir(parents=True)
                created_paths.append(output_dir)
            if not pkg_dir.exists():
                pkg_dir.mkdir(parents=True)
                created_paths.append(pkg_dir)

            source = self.generate_source(document, runtime_import=runtime_import)

            existed_before = init_path.exists()
            init_path.write_text(source, encoding='utf-8')
            if not existed_before:
                created_paths.append(init_path)

            return output_dir
        except Exception:
            for created in reversed(created_paths):
                try:
                    if created.is_file():
                        created.unlink()
                    elif created.is_dir():
                        shutil.rmtree(created, ignore_errors=True)
                except Exception:
                    pass
            raise

def _backend_value(backend) -> str:
    if isinstance(backend, (HttpBackend, ModelBackend)):
        return backend.value
    return str(backend)
