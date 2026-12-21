import asyncio

import pytest
from fastapi.testclient import TestClient

from hl7etl.api import app
from hl7etl.feed import make_hospitals
from hl7etl.hl7 import Hl7Error, parse
from hl7etl.pipeline import run
from hl7etl.resilience import TokenBucket, with_retries
from hl7etl.store import Store

ADT = "MSH|^~\\&|A|B|C|D|20261105||ADT^A01|c1|P|2.5\rPID|1||123^^^H||Doe^Jane\r"


async def nosleep(_: float) -> None:
    return None


def test_parse_adt_and_oru():
    r = parse(ADT)
    assert (r.control_id, r.mrn, r.family, r.event_time) == ("c1", "123", "Doe", "2026-11-05")
    oru = ADT.replace("ADT^A01", "ORU^R01") + "OBX|1|NM|718-7^hb||13|g/dL\r"
    assert parse(oru).value == "13"


@pytest.mark.parametrize("raw", ["", ADT.replace("ADT^A01", "ZZZ^Z9"), ADT.replace("||123^", "||^"),
                                 ADT.replace("20261105", "bad"), ADT.replace("ADT^A01", "ORU^R01")])
def test_parse_rejects(raw):
    with pytest.raises(Hl7Error):
        parse(raw)


def test_retries_back_off_then_give_up():
    slept: list[float] = []

    async def sl(s: float) -> None:
        slept.append(s)

    calls = {"n": 0}

    async def op() -> int:
        calls["n"] += 1
        if calls["n"] < 3:
            raise KeyError
        return 7

    assert asyncio.run(with_retries(op, (KeyError,), sleep=sl)) == 7
    assert slept == [0.05, 0.1]

    async def always() -> int:
        raise KeyError

    with pytest.raises(KeyError):
        asyncio.run(with_retries(always, (KeyError,), attempts=2, sleep=nosleep))


def test_token_bucket_waits_when_empty_without_real_time():
    t = {"now": 0.0}
    slept: list[float] = []

    async def sl(s: float) -> None:
        slept.append(s)
        t["now"] += s

    async def go() -> None:
        b = TokenBucket(rate=2.0, burst=1, clock=lambda: t["now"], sleep=sl)
        for _ in range(3):
            await b.acquire()

    asyncio.run(go())
    assert slept == [0.5, 0.5]


def test_flaky_run_quarantines_retries_and_dedupes():
    store = Store()
    rep = asyncio.run(run(make_hospitals(), store, sleep=nosleep))
    c = store.counts()
    assert c == {"events": 36, "quarantined": 6}
    assert rep.duplicates == 3 and rep.rate_limited > 0 and rep.retries > rep.rate_limited


def test_second_run_loads_nothing_new():
    store = Store()
    asyncio.run(run(make_hospitals(), store, sleep=nosleep))
    before = store.counts()
    rep = asyncio.run(run(make_hospitals(), store, sleep=nosleep))
    assert store.counts() == before and rep.inserted == 0


def test_crash_mid_page_rolls_back_whole_page_then_recovers():
    clean = Store()
    asyncio.run(run(make_hospitals(), clean, sleep=nosleep))
    store = Store()
    rep = asyncio.run(run(make_hospitals(), store, crash_source="river-medical", sleep=nosleep))
    assert rep.rolled_back == 1
    assert store.counts() == clean.counts()
    assert store.rows(100) == clean.rows(100)


def test_api_health_and_run():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert "Hospital feed" in c.get("/").text
    body = c.post("/api/run", json={"scenario": "clean"}).json()
    assert body["counts"] == {"events": 36, "quarantined": 0}
