from __future__ import annotations

import pytest

from conftest import (
    call_async,
    import_candidate_module,
    response_field,
    write_and_import_generated_client,
)


@pytest.mark.parametrize(
    ("http_backend", "model_backend"),
    [
        ("native", "native"),
        ("httpx_sync", "pydantic"),
    ],
)
def test_live_generated_client_round_trip_and_typed_errors(
    http_backend: str,
    model_backend: str,
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    runtime_module = import_candidate_module("pathmint.runtime")
    generated_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        f"live_round_trip_{model_backend}_{http_backend}",
        http_backend=http_backend,
        model_backend=model_backend,
    )
    client = generated_module.Client(reset_live_loopback.base_url)

    payload = call_async(
        client.fetch_typed(
            name="alpha",
            count=3,
            note="client-note",
            kind="alpha",
            api_version="2024-04-01",
        )
    )
    assert response_field(payload, "display_name") == "alpha", (
        f"{model_backend}/{http_backend}: typed live response lost the display_name field."
    )
    assert response_field(payload, "count") == 3, (
        f"{model_backend}/{http_backend}: typed live response lost the count field."
    )
    assert response_field(payload, "note") == "client-note", (
        f"{model_backend}/{http_backend}: typed live response lost the note field."
    )
    assert response_field(payload, "echoed_kind") == "alpha", (
        f"{model_backend}/{http_backend}: typed live response lost the echoed_kind field."
    )

    typed_events = reset_live_loopback.events("typed")
    assert typed_events[0]["query"] == {
        "count": "3",
        "note": "client-note",
        "kind": "alpha",
    }, f"{model_backend}/{http_backend}: query serialization drifted from the live request."
    assert "application/json" in (typed_events[0]["headers"]["accept"] or ""), (
        f"{model_backend}/{http_backend}: generated client lost the JSON accept header."
    )
    assert typed_events[0]["headers"]["api-version"] == "2024-04-01", (
        f"{model_backend}/{http_backend}: generated client lost the required header parameter."
    )

    with pytest.raises(runtime_module.ErrorResponseError):
        call_async(
            client.fetch_typed(
                name="fail",
                count=1,
                note="bad",
                kind="beta",
                api_version="2024-04-01",
            )
        )


@pytest.mark.parametrize(
    ("http_backend", "model_backend"),
    [
        ("native", "native"),
        ("httpx_sync", "pydantic"),
    ],
)
def test_live_generated_client_serializes_json_body_and_nested_payloads(
    http_backend: str,
    model_backend: str,
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    runtime_module = import_candidate_module("pathmint.runtime")
    generated_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        f"live_body_{model_backend}_{http_backend}",
        http_backend=http_backend,
        model_backend=model_backend,
    )
    client = generated_module.Client(reset_live_loopback.base_url)

    body = {
        "display_name": "bravo",
        "enabled": True,
        "kind": "beta",
        "tags": ["first", "second"],
        "meta": {
            "count": 4,
            "note": "payload-note",
        },
    }
    payload = call_async(client.submit_envelope(body=body))
    assert response_field(payload, "display_name") == "bravo", (
        f"{model_backend}/{http_backend}: JSON body round-trip lost the display_name field."
    )
    assert response_field(payload, "echoed_kind") == "beta", (
        f"{model_backend}/{http_backend}: JSON body round-trip lost the echoed kind."
    )
    assert response_field(payload, "tags") == ["first", "second"], (
        f"{model_backend}/{http_backend}: JSON body round-trip lost array fields."
    )
    nested_meta = response_field(payload, "meta")
    assert response_field(nested_meta, "count") == 4, (
        f"{model_backend}/{http_backend}: nested response payload lost the meta.count field."
    )
    assert response_field(nested_meta, "note") == "payload-note", (
        f"{model_backend}/{http_backend}: nested response payload lost the meta.note field."
    )
    if model_backend == "native":
        assert isinstance(payload, dict), (
            f"{model_backend}/{http_backend}: native model backend should preserve mapping-style JSON payloads."
        )
    else:
        assert not isinstance(payload, dict), (
            f"{model_backend}/{http_backend}: non-native model backend should decode into generated model objects."
        )

    envelope_events = reset_live_loopback.events("envelopes")
    assert envelope_events[0]["json"] == body, (
        f"{model_backend}/{http_backend}: JSON request body serialization drifted from the live request."
    )
    assert "application/json" in (envelope_events[0]["headers"]["content-type"] or ""), (
        f"{model_backend}/{http_backend}: generated client lost the JSON content-type header."
    )
    assert "application/json" in (envelope_events[0]["headers"]["accept"] or ""), (
        f"{model_backend}/{http_backend}: generated client lost the JSON accept header for typed POST responses."
    )

    with pytest.raises(runtime_module.ErrorResponseError):
        call_async(
            client.submit_envelope(
                body={
                    "display_name": "fail",
                    "enabled": True,
                    "kind": "beta",
                    "tags": ["only"],
                    "meta": {"count": 1, "note": "bad"},
                }
            )
        )


@pytest.mark.parametrize(
    ("http_backend", "model_backend"),
    [
        ("requests", "native"),
        ("aiohttp", "msgspec"),
    ],
)
def test_live_generated_client_handles_no_content_and_bytes(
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
        f"live_bytes_{model_backend}_{http_backend}",
        http_backend=http_backend,
        model_backend=model_backend,
    )
    client = generated_module.Client(reset_live_loopback.base_url)

    assert call_async(client.ping()) is None, (
        f"{model_backend}/{http_backend}: 204 responses should decode to None."
    )

    blob = call_async(client.download_blob(token="alpha/beta"))
    assert blob == b"blob:alpha/beta", (
        f"{model_backend}/{http_backend}: binary responses should return raw bytes."
    )

    byte_events = reset_live_loopback.events("bytes")
    assert byte_events[0]["raw_path"] == "/bytes/alpha%2Fbeta", (
        f"{model_backend}/{http_backend}: path encoding regressed for slash-containing path parameters."
    )

def test_live_generated_clients_preserve_logical_results_across_backends(
    pathmint_module,
    live_widget_spec_path,
    reset_live_loopback,
    tmp_path,
) -> None:
    native_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        "consistency_native",
        http_backend="native",
        model_backend="native",
    )
    typed_module = write_and_import_generated_client(
        pathmint_module,
        live_widget_spec_path,
        tmp_path,
        "consistency_pydantic",
        http_backend="httpx_sync",
        model_backend="pydantic",
    )

    native_payload = call_async(
        native_module.Client(reset_live_loopback.base_url).fetch_typed(
            name="delta",
            count=7,
            note="shared-note",
            kind="beta",
            api_version="2024-04-01",
        )
    )
    typed_payload = call_async(
        typed_module.Client(reset_live_loopback.base_url).fetch_typed(
            name="delta",
            count=7,
            note="shared-note",
            kind="beta",
            api_version="2024-04-01",
        )
    )

    assert payload_snapshot(native_payload) == payload_snapshot(typed_payload), (
        "Different backend combinations should preserve the same logical response values."
    )


def payload_snapshot(payload):
    return {
        "display_name": response_field(payload, "display_name"),
        "accepted": response_field(payload, "accepted"),
        "count": response_field(payload, "count"),
        "note": response_field(payload, "note"),
        "echoed_kind": response_field(payload, "echoed_kind"),
    }
