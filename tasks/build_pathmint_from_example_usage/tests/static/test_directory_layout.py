from __future__ import annotations


def test_repository_declares_python_project(candidate_layout) -> None:
    assert candidate_layout.pyproject_path.exists(), (
        f"Expected a Python project file at {candidate_layout.pyproject_path}. "
        "The repository should be a normal installable Python library."
    )

    pyproject_text = candidate_layout.pyproject_path.read_text(encoding="utf-8")
    assert "[project]" in pyproject_text or "[tool.poetry]" in pyproject_text, (
        "pyproject.toml exists, but it does not look like a standard Python "
        "project manifest."
    )


def test_repository_includes_readme(candidate_layout) -> None:
    assert candidate_layout.readme_path.exists(), (
        f"Expected a README at {candidate_layout.readme_path}. "
        "The repository should read like a normal Python library."
    )

    readme_text = candidate_layout.readme_path.read_text(encoding="utf-8").lower()
    assert "pathmint" in readme_text, (
        "README.md exists, but it does not mention `pathmint`."
    )


def test_source_package_root_exists(candidate_layout) -> None:
    assert candidate_layout.package_root.is_dir(), (
        f"Expected the library package at {candidate_layout.package_root}. "
        "The fixed import root for this task is `pathmint`."
    )

    init_file = candidate_layout.package_root / "__init__.py"
    assert init_file.exists(), (
        f"Expected {init_file} to exist so the `pathmint` package is importable."
    )
