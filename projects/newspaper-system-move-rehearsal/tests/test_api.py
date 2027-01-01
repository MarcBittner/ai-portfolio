import asyncio

from aiohttp.test_utils import TestClient, TestServer

from movedesk.web import AT_ONCE, create_app


def with_client(test):
    async def go():
        async with TestClient(TestServer(create_app(pace=0))) as client:
            await test(client)

    asyncio.run(go())


async def finish(client, key):
    while True:
        result = await (await client.get(f"/api/moves/{key}")).json()
        if result["outcome"] != "running":
            return result
        await asyncio.sleep(0.05)


def test_a_move_runs_and_reports_every_subscriber():
    async def test(client):
        answer = await client.post("/api/moves", json={"moved": ["mail"], "systems": ["signin", "subscriptions"]})
        assert answer.status == 201
        result = await finish(client, (await answer.json())["id"])
        assert result["outcome"] == "moved"
        assert result["subscribed"] > 0 and result["lost"] == 0

    with_client(test)


def test_bad_requests_are_refused():
    async def test(client):
        for body in [{}, {"moved": [], "systems": []}, {"moved": [], "systems": ["nothing"]},
                     {"moved": ["signin"], "systems": ["ads"]}, {"moved": ["ads"], "systems": ["ads"]},
                     {"moved": [], "systems": ["ads", "mail"]}, {"moved": 3, "systems": ["ads"]}]:
            assert (await client.post("/api/moves", json=body)).status == 422, body
        assert (await client.post("/api/moves", data="not json")).status == 422
        assert (await client.get("/api/moves/unknown")).status == 404
        assert (await client.post("/api/moves/unknown/break")).status == 409

    with_client(test)


def test_only_a_few_moves_at_a_time_and_stop_frees_a_place():
    async def test(client):
        body = {"moved": [], "systems": ["ads"]}
        keys = []
        for _ in range(AT_ONCE):
            keys.append((await (await client.post("/api/moves", json=body)).json())["id"])
        assert (await client.post("/api/moves", json=body)).status == 429
        await client.post(f"/api/moves/{keys[0]}/stop")
        assert (await client.post("/api/moves", json=body)).status == 201

    async def slow():
        async with TestClient(TestServer(create_app(pace=5))) as client:
            await test(client)

    asyncio.run(slow())


def test_two_visitors_do_not_see_each_other():
    async def test(client):
        a, b = [(await (await client.post("/api/moves", json={"moved": [], "systems": [s]})).json())["id"]
                for s in ("pictures", "mail")]
        await asyncio.sleep(0)
        await client.post(f"/api/moves/{a}/break")
        first, second = await finish(client, a), await finish(client, b)
        assert second["errors"] == 0 and not second["broken"]
        assert first["systems"] == ["pictures"] and second["systems"] == ["mail"]

    with_client(test)


def test_the_page_and_health():
    async def test(client):
        assert (await client.get("/health")).status == 200
        assert "Which system moves next" in await (await client.get("/")).text()
        state = await (await client.get("/api/state")).json()
        assert state["steps"][0]["systems"] == ["pictures"]
        assert (await client.get("/api/state?moved=signin")).status == 422

    with_client(test)
