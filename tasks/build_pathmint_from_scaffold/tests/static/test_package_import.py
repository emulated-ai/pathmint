from __future__ import annotations


def test_pathmint_import_root_is_available(pathmint_module) -> None:
    assert pathmint_module.__name__ == "pathmint", (
        "Imported module does not expose the expected `pathmint` import root."
    )
