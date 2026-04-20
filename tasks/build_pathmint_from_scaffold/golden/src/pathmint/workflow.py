import enum
from pathlib import Path
from typing import Any, List, Optional, Tuple, Union

from .generator import Generator
from .loader import load_openapi_document, validate_openapi
from .types import GenerationSettings

class RelativeTo(enum.Enum):
    CWD = "cwd"
    CALLER = "caller"

class SpecSource:

    def __init__(self, path: Path, watched_files: Tuple[Path, ...]):
        self.path = path
        self.watched_files = watched_files

class WorkflowResult:

    def __init__(self, source_text: str, resolved_spec_path: Path,
                 watched_files: List[Path]):
        self.source_text = source_text
        self.resolved_spec_path = resolved_spec_path
        self.watched_files = watched_files

def _resolve_spec_source(spec_path: Union[str, Path]) -> SpecSource:
    resolved = Path(spec_path).resolve()
    return SpecSource(path=resolved, watched_files=(resolved,))

def generate_api(spec_path: Union[str, Path], *,
                 package_name: str = 'generated_client',
                 settings: Optional[GenerationSettings] = None) -> WorkflowResult:
    source_info = _resolve_spec_source(spec_path)
    document = load_openapi_document(source_info.path)
    validate_openapi(document)

    generator = Generator(settings=settings)
    source_text = generator.generate_source(document)

    return WorkflowResult(
        source_text=source_text,
        resolved_spec_path=source_info.path,
        watched_files=list(source_info.watched_files),
    )

def write_generated_module(spec_path: Union[str, Path],
                           output_dir: Union[str, Path],
                           package_name: str,
                           *,
                           settings: Optional[GenerationSettings] = None) -> WorkflowResult:
    source_info = _resolve_spec_source(spec_path)
    document = load_openapi_document(source_info.path)
    validate_openapi(document)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    generator = Generator(settings=settings)
    import_name = package_name.replace('-', '_')
    pkg_dir = output_dir / import_name
    pkg_dir.mkdir(parents=True, exist_ok=True)

    source_text = generator.generate_source(document)
    (pkg_dir / '__init__.py').write_text(source_text, encoding='utf-8')

    return WorkflowResult(
        source_text=source_text,
        resolved_spec_path=source_info.path,
        watched_files=list(source_info.watched_files),
    )
