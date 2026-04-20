from __future__ import annotations

from generated_client import Client


async def demo(client: Client) -> None:
    typed = await client.fetch_typed(
        name="alpha",
        count=3,
        note="client-note",
        kind="alpha",
        api_version="2024-04-01",
    )
    print(typed)

    created = await client.submit_envelope(
        body={
            "display_name": "bravo",
            "enabled": True,
            "kind": "beta",
            "tags": ["first", "second"],
            "meta": {"count": 4, "note": "payload-note"},
        }
    )
    print(created)

    async for item in client.list_items_iter(limit=2, filter_kind="kind"):
        print(item)

    connection = await client.watch_items()
    await connection.send_json({"watch": "items"})
    print(await connection.receive_json())
    await connection.close()
