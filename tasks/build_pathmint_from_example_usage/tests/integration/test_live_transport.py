from __future__ import annotations

import pytest

from conftest import call_async, import_candidate_module, write_and_import_generated_client


HTTP_BACKENDS = ("native", "httpx_sync", "httpx_async", "requests", "aiohttp")


@pytest.mark.parametrize("http_backend", HTTP_BACKENDS)
def test_live_generated_client_wraps_timeouts_as_communication_errors(
    http_backend: str,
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
        f"live_timeout_{http_backend}",
        http_backend=http_backend,
        model_backend="native",
    )
    client = generated_module.Client(
        reset_live_loopback.base_url,
        timeout_seconds=0.05,
    )

    with pytest.raises(runtime_module.CommunicationError):
        call_async(client.slow_status(seconds=0.2))


@pytest.mark.parametrize("http_backend", HTTP_BACKENDS)
def test_live_generated_client_websocket_upgrades_are_backend_sensitive(
    http_backend: str,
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
        f"live_socket_{http_backend}",
        http_backend=http_backend,
        model_backend="native",
    )
    client = generated_module.Client(reset_live_loopback.base_url)

    if http_backend != "aiohttp":
        with pytest.raises(runtime_module.InvalidUpgradeError):
            call_async(client.watch_items())
        assert not reset_live_loopback.events("socket"), (
            f"{http_backend}: unsupported websocket backends should fail before "
            "attempting a live handshake."
        )
        return

    connection = call_async(client.watch_items())
    call_async(connection.send_json({"watch": "items"}))
    message = call_async(connection.receive_json())
    call_async(connection.close())

    assert message == {"ack": {"watch": "items"}, "status": "ok"}, (
        "aiohttp: websocket upgrade support should exchange JSON messages successfully."
    )
    socket_events = reset_live_loopback.events("socket")
    assert (socket_events[0]["headers"]["upgrade"] or "").lower() == "websocket", (
        "aiohttp: websocket upgrade requests should preserve the Upgrade header."
    )
    assert "upgrade" in (socket_events[0]["headers"]["connection"] or "").lower(), (
        "aiohttp: websocket upgrade requests should preserve the Connection header."
    )
    assert socket_events[0]["headers"]["sec-websocket-key"], (
        "aiohttp: websocket upgrade requests should include a websocket key."
    )
