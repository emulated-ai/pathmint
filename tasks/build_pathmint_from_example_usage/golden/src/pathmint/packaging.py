from pathlib import Path
from typing import List, Optional, Tuple, Union

from .generator import Generator
from .loader import load_openapi_document, validate_openapi
from .types import GenerationSettings, HttpBackend, ModelBackend

class PackageBuildResult:

    def __init__(self, package_root: Path, manifest_path: Path,
                 used_inline_runtime: bool, resolved_spec_path: Path,
                 watched_files: List[Path]):
        self.package_root = package_root
        self.manifest_path = manifest_path
        self.used_inline_runtime = used_inline_runtime
        self.resolved_spec_path = resolved_spec_path
        self.watched_files = watched_files

def runtime_source() -> str:
    runtime_pkg = Path(__file__).parent / 'runtime' / '__init__.py'
    return runtime_pkg.read_text(encoding='utf-8')

def _backend_value(backend) -> str:
    if isinstance(backend, (HttpBackend, ModelBackend)):
        return backend.value
    return str(backend)

def _backend_dependencies(http_backend: str, model_backend: str) -> List[str]:
    deps: List[str] = []
    if http_backend in ('httpx_sync', 'httpx_async'):
        deps.append('httpx')
    elif http_backend == 'requests':
        deps.append('requests')
    elif http_backend == 'aiohttp':
        deps.append('aiohttp')
    if model_backend == 'pydantic':
        deps.append('pydantic')
    elif model_backend == 'msgspec':
        deps.append('msgspec')
    return deps

def _manifest_text(package_name: str, version: str,
                   dependencies: List[str],
                   http_backend: str, model_backend: str,
                   include_runtime: bool) -> str:
    deps_block = ',\n'.join(f'    "{d}"' for d in dependencies)
    deps_literal = f'[\n{deps_block},\n]' if deps_block else '[]'
    return (
        '[build-system]\n'
        'requires = ["setuptools>=64", "wheel"]\n'
        'build-backend = "setuptools.build_meta"\n'
        '\n'
        '[project]\n'
        f'name = "{package_name}"\n'
        f'version = "{version}"\n'
        f'dependencies = {deps_literal}\n'
        '\n'
        '[tool.pathmint.generated]\n'
        f'http_backend = "{http_backend}"\n'
        f'model_backend = "{model_backend}"\n'
        f'include_runtime = {str(include_runtime).lower()}\n'
    )

def build_standalone_package(spec_path: Union[str, Path],
                             output_dir: Union[str, Path],
                             package_name: str,
                             version: str = '0.1.0',
                             *,
                             settings: Optional[GenerationSettings] = None,
                             include_runtime: Optional[bool] = None) -> PackageBuildResult:
    use_inline = bool(include_runtime)

    resolved_spec = Path(spec_path).resolve()
    document = load_openapi_document(resolved_spec)
    validate_openapi(document)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    import_name = package_name.replace('-', '_')
    package_root = output_dir / import_name
    package_root.mkdir(parents=True, exist_ok=True)

    effective_settings = settings or GenerationSettings()
    http_backend = _backend_value(effective_settings.http_backend)
    model_backend = _backend_value(effective_settings.model_backend)

    runtime_import = '._runtime' if use_inline else 'pathmint.runtime'
    generator = Generator(settings=effective_settings)
    source_text = generator.generate_source(document, runtime_import=runtime_import)
    (package_root / '__init__.py').write_text(source_text, encoding='utf-8')

    if use_inline:
        (package_root / '_runtime.py').write_text(runtime_source(), encoding='utf-8')

    dependencies: List[str] = list(_backend_dependencies(http_backend, model_backend))
    if not use_inline:
        dependencies = ['pathmint'] + dependencies

    manifest_path = package_root / 'pyproject.toml'
    manifest_path.write_text(
        _manifest_text(package_name, version, dependencies,
                       http_backend, model_backend, use_inline),
        encoding='utf-8',
    )

    return PackageBuildResult(
        package_root=package_root,
        manifest_path=manifest_path,
        used_inline_runtime=use_inline,
        resolved_spec_path=resolved_spec,
        watched_files=[resolved_spec],
    )
