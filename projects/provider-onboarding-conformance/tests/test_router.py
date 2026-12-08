from provider_onboarding import router


def ep(name, state="live", models=("m",), embargo=(), ctx=1000, pin=1.0, pout=2.0, lat=100, q=0.8,
       tools=True, zdr=True):
    return {"name": name, "state": state, "models": list(models), "embargo": list(embargo), "ctx": ctx,
            "price_in": pin, "price_out": pout, "latency_ms": lat, "quality": q, "zdr": zdr,
            "caps": {"tools": tools}, "real": False}


def inp(**kw):
    return {"model": "m", "in_tok": 10, "tools": False, "zdr": False, "sort": "balanced",
            "role": "public", "secret": False, **kw}


FLEET = [ep("cheap", pin=0.1, pout=0.2, lat=300, q=0.6), ep("fast", pin=1, pout=2, lat=50, q=0.7),
         ep("best", pin=5, pout=9, lat=500, q=0.99)]


def first(res):
    return next(c["name"] for c in res["candidates"] if not c["excluded"])


def test_sort_modes_pick_their_axis():
    assert first(router.rank(inp(sort="price"), FLEET)) == "cheap"
    assert first(router.rank(inp(sort="latency"), FLEET)) == "fast"
    assert first(router.rank(inp(sort="quality"), FLEET)) == "best"


def test_ranking_is_deterministic_and_order_independent():
    a = router.rank(inp(), FLEET)
    b = router.rank(inp(), list(reversed(FLEET)))
    assert a == b


def test_secret_blocks_before_any_candidate_is_considered():
    r = router.rank(inp(secret=True), FLEET)
    assert not r["policy"]["allowed"] and r["policy"]["rule"] == "no-secrets-in-prompt"
    assert r["candidates"] == []


def test_secret_pattern():
    assert router.SECRET.search("key sk-live-abcdef0123456789abcd")
    assert not router.SECRET.search("ask the team about sk-short")


def test_embargo_blocks_public_key_and_allows_preview():
    fleet = [ep("new", models=("big",), embargo=("big",))]
    assert router.rank(inp(model="big"), fleet)["policy"]["rule"] == "embargo-preview-only"
    ok = router.rank(inp(model="big", role="preview"), fleet)
    assert ok["policy"]["allowed"] and first(ok) == "new"


def test_exclusions_are_explained():
    fleet = FLEET + [ep("hid", state="hidden"), ep("nt", tools=False), ep("nz", zdr=False),
                     ep("small", ctx=5)]
    r = router.rank(inp(tools=True, zdr=True), fleet)
    why = {c["name"]: c["excluded"] for c in r["candidates"]}
    assert why["hid"] == "endpoint is hidden" and why["nt"] == "no tool calling"
    assert why["nz"] == "not zero-data-retention" and "context window" in why["small"]


def test_no_eligible_endpoint_blocks_with_reasons():
    r = router.rank(inp(model="m", zdr=True), [ep("a", zdr=False)])
    assert r["policy"]["rule"] == "no-eligible-endpoint" and "a: not zero-data-retention" in r["policy"]["detail"]
    assert router.rank(inp(model="nope"), FLEET)["policy"]["rule"] == "no-eligible-endpoint"
