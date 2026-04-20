from __future__ import annotations


def test_guardrails_no_root_level_helper_dumping_ground(candidate_layout) -> None:
    banned_names = {"helpers.py", "common.py", "utils.py"}
    found = sorted(
        child.name
        for child in candidate_layout.package_root.iterdir()
        if child.is_file() and child.name in banned_names
    )

    assert not found, (
        "Avoid root-level dumping-ground helper modules inside `src/pathmint/`. "
        f"Found: {', '.join(found)}"
    )


def test_guardrails_package_root_contains_named_modules(candidate_layout) -> None:
    python_files = sorted(
        child.name
        for child in candidate_layout.package_root.iterdir()
        if child.is_file() and child.suffix == ".py"
    )

    assert "__init__.py" in python_files, "The package root must contain `__init__.py`."
    assert len(python_files) >= 3, (
        "The package root looks unusually skeletal. Expected a real library "
        "with named modules, not just a placeholder package."
    )
