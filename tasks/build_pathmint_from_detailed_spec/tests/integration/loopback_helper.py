from __future__ import annotations

import asyncio
import threading
from typing import Any

from aiohttp import web


class LiveLoopbackServer:
    def __init__(self) -> None:
        self.base_url = ""
        self._app: web.Application | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._runner: web.AppRunner | None = None
        self._thread: threading.Thread | None = None
        self._events: list[dict[str, Any]] = []
        self._event_lock = threading.Lock()
        self._started = threading.Event()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run,
            name="pathmint-loopback",
            daemon=True,
        )
        self._thread.start()
        if not self._started.wait(timeout=10):
            raise RuntimeError("loopback server did not start")

    def stop(self) -> None:
        if self._loop is None or self._thread is None:
            return
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=10)
        self._thread = None
        self._loop = None

    def reset_events(self) -> None:
        with self._event_lock:
            self._events.clear()

    def events(self, kind: str | None = None) -> list[dict[str, Any]]:
        with self._event_lock:
            snapshot = list(self._events)
        if kind is None:
            return snapshot
        return [event for event in snapshot if event["kind"] == kind]

    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._start_async())
        try:
            self._loop.run_forever()
        finally:
            self._loop.run_until_complete(self._stop_async())
            self._loop.close()

    async def _start_async(self) -> None:
        self._app = web.Application()
        self._app.router.add_get("/typed/{name}", self._handle_typed)
        self._app.router.add_post("/envelopes", self._handle_envelopes)
        self._app.router.add_get("/items", self._handle_items)
        self._app.router.add_get("/watch/items", self._handle_socket)
        self._app.router.add_get("/empty", self._handle_empty)
        self._app.router.add_get("/bytes/{token}", self._handle_bytes)
        self._app.router.add_get("/slow", self._handle_slow)

        self._runner = web.AppRunner(self._app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        sockets = getattr(site, "_server").sockets
        if not sockets:
            raise RuntimeError("loopback server did not expose a socket")
        port = int(sockets[0].getsockname()[1])
        self.base_url = f"http://127.0.0.1:{port}"
        self._started.set()

    async def _stop_async(self) -> None:
        if self._runner is not None:
            await self._runner.cleanup()

    def _record(self, kind: str, **payload: Any) -> None:
        with self._event_lock:
            self._events.append({"kind": kind, **payload})

    async def _handle_typed(self, request: web.Request) -> web.StreamResponse:
        name = request.match_info["name"]
        query = dict(request.query)
        self._record(
            "typed",
            method=request.method,
            raw_path=request.raw_path,
            headers={
                "accept": request.headers.get("Accept"),
                "api-version": request.headers.get("api-version"),
            },
            query=query,
            name=name,
        )

        if name == "fail":
            return web.json_response(
                {
                    "error_code": "invalid_name",
                    "message": "display name rejected",
                },
                status=400,
            )

        return web.json_response(
            {
                "display_name": name,
                "accepted": True,
                "count": int(query["count"]),
                "note": query.get("note", "server-default"),
                "echoed_kind": query.get("kind"),
            }
        )

    async def _handle_envelopes(self, request: web.Request) -> web.StreamResponse:
        payload = await request.json()
        meta = payload.get("meta") or {}
        self._record(
            "envelopes",
            method=request.method,
            raw_path=request.raw_path,
            headers={
                "accept": request.headers.get("Accept"),
                "content-type": request.headers.get("Content-Type"),
            },
            json=payload,
        )

        if payload.get("display_name") == "fail":
            return web.json_response(
                {
                    "error_code": "invalid_input",
                    "message": "display name rejected",
                    "details": {
                        "reason": "display_name must not be fail",
                        "count": int(meta.get("count", 0)),
                    },
                },
                status=400,
            )

        return web.json_response(
            {
                "display_name": payload["display_name"],
                "accepted": bool(payload.get("enabled", True)),
                "echoed_kind": payload.get("kind"),
                "tags": list(payload.get("tags", [])),
                "meta": {
                    "count": int(meta["count"]),
                    "note": meta.get("note", "server-default"),
                },
            }
        )

    async def _handle_empty(self, request: web.Request) -> web.StreamResponse:
        self._record("empty", method=request.method, raw_path=request.raw_path)
        return web.Response(status=204)

    async def _handle_items(self, request: web.Request) -> web.StreamResponse:
        query = dict(request.query)
        self._record(
            "items",
            method=request.method,
            raw_path=request.raw_path,
            headers={"accept": request.headers.get("Accept")},
            query=query,
        )
        limit = int(query.get("limit", "1"))
        page_token = query.get("page-token")
        filter_kind = query.get("filter-kind")

        if page_token is None:
            items = [
                {"label": f"{filter_kind or 'unset'}:{index}", "rank": index}
                for index in range(limit)
            ]
            next_page_token = "cursor-2"
        else:
            items = [{"label": f"{page_token}:2", "rank": 2}]
            next_page_token = None

        payload: dict[str, Any] = {"items": items}
        if next_page_token is not None:
            payload["next_page_token"] = next_page_token
        return web.json_response(payload)

    async def _handle_bytes(self, request: web.Request) -> web.StreamResponse:
        token = request.match_info["token"]
        self._record("bytes", method=request.method, raw_path=request.raw_path, token=token)
        return web.Response(
            body=f"blob:{token}".encode("utf-8"),
            content_type="application/octet-stream",
        )

    async def _handle_slow(self, request: web.Request) -> web.StreamResponse:
        seconds = float(request.query.get("seconds", "0"))
        self._record("slow", method=request.method, raw_path=request.raw_path, seconds=seconds)
        await asyncio.sleep(seconds)
        return web.json_response({"slept": seconds})

    async def _handle_socket(self, request: web.Request) -> web.WebSocketResponse:
        self._record(
            "socket",
            method=request.method,
            raw_path=request.raw_path,
            headers={
                "connection": request.headers.get("Connection"),
                "sec-websocket-key": request.headers.get("Sec-WebSocket-Key"),
                "upgrade": request.headers.get("Upgrade"),
            },
        )
        websocket = web.WebSocketResponse()
        await websocket.prepare(request)
        message = await websocket.receive_json()
        self._record("socket_message", json=message)
        await websocket.send_json({"ack": message, "status": "ok"})
        await websocket.close()
        return websocket
