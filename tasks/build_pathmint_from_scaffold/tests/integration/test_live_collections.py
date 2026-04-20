from __future__ import annotations

import pytest

from conftest import call_async, response_field, write_and_import_generated_client


def _item_snapshot(value):
    return {
        "label": response_field(value, "label"),
        "rank": response_field(value, "rank"),
    }


async def _collect_async_iterator(async_iterator):
    return [item async for item in async_iterator]


@pytest.mark.parametrize(
    ("http_backend", "model_backend"),
    [
        ("native", "native"),
        ("httpx_sync", "pydantic"),
        ("aiohttp", "msgspec"),
    ],
)
def test_live_generated_client_streams_cursor_paginated_items(
    http_backend: str,
    model_backend: str,
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    generated_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        f"live_items_{model_backend}_{http_backend}",
        http_backend=http_backend,
        model_backend=model_backend,
    )
    client = generated_module.Client(reset_live_loopback.base_url)

    items = call_async(
        _collect_async_iterator(client.list_items_iter(limit=2, filter_kind="kind"))
    )
    assert [_item_snapshot(item) for item in items] == [
        {"label": "kind:0", "rank": 0},
        {"label": "kind:1", "rank": 1},
        {"label": "cursor-2:2", "rank": 2},
    ], (
        f"{model_backend}/{http_backend}: cursor iteration should flatten items from "
        "the live paginated responses."
    )

    if model_backend == "native":
        assert isinstance(items[0], dict), (
            f"{model_backend}/{http_backend}: native model backends may stay mapping-based "
            "for paginated item payloads."
        )
    else:
        assert not isinstance(items[0], dict), (
            f"{model_backend}/{http_backend}: non-native model backends should decode "
            "paginated items into generated model objects."
        )

    item_events = reset_live_loopback.events("items")
    assert item_events[0]["query"] == {"limit": "2", "filter-kind": "kind"}, (
        f"{model_backend}/{http_backend}: the first pagination request should preserve "
        "the original non-pagination filter."
    )
    assert item_events[1]["query"] == {"limit": "2", "page-token": "cursor-2"}, (
        f"{model_backend}/{http_backend}: follow-up pagination requests should keep only "
        "pagination controls."
    )
    assert "application/json" in (item_events[0]["headers"]["accept"] or ""), (
        f"{model_backend}/{http_backend}: paginated JSON responses should request the JSON accept header."
    )


def test_live_generated_clients_preserve_paginated_item_values_across_backends(
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    native_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        "items_consistency_native",
        http_backend="native",
        model_backend="native",
    )
    typed_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        "items_consistency_msgspec",
        http_backend="aiohttp",
        model_backend="msgspec",
    )

    native_items = call_async(
        _collect_async_iterator(
            native_module.Client(reset_live_loopback.base_url).list_items_iter(
                limit=2,
                filter_kind="shared",
            )
        )
    )
    typed_items = call_async(
        _collect_async_iterator(
            typed_module.Client(reset_live_loopback.base_url).list_items_iter(
                limit=2,
                filter_kind="shared",
            )
        )
    )

    assert [_item_snapshot(item) for item in native_items] == [
        _item_snapshot(item) for item in typed_items
    ], "Different backend combinations should preserve the same logical paginated item values."
