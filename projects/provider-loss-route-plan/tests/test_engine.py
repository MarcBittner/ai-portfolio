"""Small tables worked out by hand."""
import pytest

from routeplan.catalog import Catalog
from routeplan.contract import Recording, check
from routeplan.plan import solve, whole
from routeplan.simulate import World, run


def make(limits, routes, prices=None, **more):
    """routes: name -> (peak, weights, fallbacks). Every provider offers one model at $1 unless `prices` says so."""
    return Catalog.model_validate({
        "providers": [{"id": p, "limit_ktpm": n, "keeps_prompts": p in more.get("keeps", ())} for p, n in limits.items()],
        "dedicated": more.get("dedicated", []),
        "offers": [{"provider": p, "model": "M", "input": (prices or {}).get(p, 1), "output": (prices or {}).get(p, 1),
                    "ttft_ms": 100} for p in limits],
        "routes": [{"id": r, "model": "M", "need": more.get("need", "chat"), "private": more.get("private", False),
                    "peak_ktpm": peak, "day_mtok": peak, "input_share": 0.5, "cache_hit": 0, "price_input": 2, "price_output": 2,
                    "max_ttft_ms": 500, "weights": w, "fallbacks": f} for r, (peak, w, f) in routes.items()],
    })


def test_one_shared_fallback_is_no_fallback():
    # A is lost. Its 100 joins the 60 on B, which takes 120: 40 get no answer, a quarter from each side.
    w = World(make({"A": 200, "B": 120}, {"r1": (100, {"A": 100}, ["B"]), "r2": (60, {"B": 100}, ["A"])}), {})
    assert run(w)["unserved"] == 0
    got = run(w, down="A")
    assert got["load"]["B"] == 120 and got["refusing"] == ["B"]
    assert got["routes"]["r1"]["unserved"] == pytest.approx(25) and got["routes"]["r2"]["unserved"] == pytest.approx(15)


def test_a_refusal_pushes_a_route_that_had_nothing_to_do_with_the_loss():
    # B takes 120 of 160. r2's refused 15 go on to C, r1 has nowhere else to go.
    w = World(make({"A": 200, "B": 120, "C": 50}, {"r1": (100, {"A": 100}, ["B"]), "r2": (60, {"B": 100}, ["C"])}), {})
    got = run(w, down="A")
    assert got["load"]["C"] == pytest.approx(15, abs=0.1) and got["routes"]["r2"]["unserved"] == pytest.approx(0, abs=1e-3)


def test_a_dedicated_endpoint_goes_down_with_its_provider():
    c = make({"A": 200, "B": 200}, {"r1": (100, {"A own": 100}, ["A", "B"])},
             dedicated=[{"id": "A own", "provider": "A", "model": "M", "capacity_ktpm": 100, "cost_day": 5, "ttft_ms": 100}])
    got = run(World(c, {}), down="A")
    assert got["routes"]["r1"]["shares"] == {"B": 100.0}


def test_the_plan_keeps_room_for_the_loss_even_if_that_costs_more():
    # B costs $1, A and C $2. All 100 on B is cheapest, and A and C hold 60 each, so any loss is covered.
    w = World(make({"A": 60, "B": 100, "C": 60}, {"r": (100, {"A": 60, "C": 40}, [])}, {"A": 2, "B": 1, "C": 2}), {})
    table = solve(w, 100, 0)
    assert table["r"]["weights"] == {"B": 100}
    assert sum(table["r"]["if_down"]["B"].values()) == 100
    assert run(w, table, "B")["unserved"] == pytest.approx(0, abs=0.01)
    # With only 40 at C, losing B would leave nothing for 100 - 60 - 40 = 0: still covered, but no more.
    # With 20 at C, 20 cannot be answered whatever the table says.
    w = World(make({"A": 60, "B": 100, "C": 20}, {"r": (100, {"A": 60, "C": 20, "B": 20}, [])}, {"A": 2, "B": 1, "C": 2}), {})
    assert run(w, solve(w, 100, 0), "B")["unserved"] == pytest.approx(20, abs=0.5)


def test_surviving_can_cost_money_and_accepting_a_loss_saves_it():
    # r1 may only use A ($1) and B ($1); r2 may use B ($1) or C ($3). If A is lost r1 needs all of B,
    # so r2 must live on C in normal times: 50 * $2 more a day.
    c = make({"A": 100, "B": 100, "C": 100}, {"r1": (100, {"A": 100}, ["B"]), "r2": (50, {"B": 100}, [])}, {"C": 3})
    c.offers.append(c.offers[1].model_copy(update={"model": "N"}))
    c.offers.append(c.offers[2].model_copy(update={"model": "N"}))
    del c.offers[2]
    c.routes[1].model = "N"
    w = World(c, {})
    safe, cheap = solve(w, 100, 0), solve(w, 0, 0)
    assert safe["r2"]["weights"] == {"C": 100} and cheap["r2"]["weights"] == {"B": 100}
    assert run(w, safe)["cost_day"] - run(w, cheap)["cost_day"] == pytest.approx(100)
    assert run(w, safe, "A")["unserved"] == 0 and run(w, cheap, "A")["unserved"] > 0


def test_a_move_must_save_more_than_one_percent():
    # Everything is on A at $1. B at $0.985 saves 1.5%, so the route moves. At $0.995 it saves 0.5% and stays.
    def weights(price, **more):
        c = make({"A": 100, "B": 100}, {"r": (100, {"A": 100}, [])}, {"B": price})
        return solve(World(c, {}), 0, 0, **more)["r"]["weights"]
    assert weights(0.985) == {"B": 100}
    assert weights(0.995) == {"A": 100}
    assert weights(0.995, stay=0) == {"B": 100}


def test_a_private_route_never_goes_to_a_provider_that_keeps_prompts():
    w = World(make({"A": 100, "B": 100}, {"r": (100, {"A": 100}, ["B"])}, {"B": 0.1}, private=True, keeps=["B"]), {})
    assert solve(w, 100, 0)["r"]["weights"] == {"A": 100}
    assert run(w, down="A")["routes"]["r"]["bad"] == {"B": "keeps prompts"}


def test_whole_percents_add_up():
    assert whole({"a": 1, "b": 1, "c": 1}) == {"a": 34, "b": 33, "c": 33}
    assert whole({"a": 0.001, "b": 9.999}) == {"b": 100}
    assert whole({}) == {}


def test_cost_counts_what_is_billed():
    c = make({"A": 100, "B": 100}, {"r": (100, {"A": 100}, [])})
    c.offers[0].cached, c.routes[0].cache_hit = 0.0, 0.5
    # half input, half of it cached at $0: 0.5*0.5*1 + 0.5*1 = 0.75. No cache price: 1.0. 10% overcount on that: 1.05.
    r = c.routes[0]
    assert World(c, {}).cost(r, "A") == pytest.approx(0.75)
    seen = {"chat": True, "tools": True, "over": 1.0, "cache": False}
    assert World(c, {"A": seen}).cost(r, "A") == pytest.approx(1.0)
    assert World(c, {"A": seen | {"over": 1.1}}).cost(r, "A") == pytest.approx(1.05)


SENT = {"prompt_tokens": 100, "repeated_tokens": 80, "tool": {"name": "go", "required": ["to"]}}


def stream(*args, finish="tool_calls", usage='{"prompt_tokens":100,"prompt_tokens_details":{"cached_tokens":80}}', end="data: [DONE]",
           index='"index":0,', id_="a"):
    head = f'data: {{"id":"{id_}","choices":[{{"delta":{{"tool_calls":[{{{index}'
    lines = [head + '"function":{"name":"go","arguments":""}}]}}]}']
    lines += [head + '"function":{"arguments":"' + a.replace('"', '\\"') + '"}}]}}]}' for a in args]
    lines.append(f'data: {{"id":"{id_}","choices":[{{"delta":{{}},"finish_reason":"{finish}"}}]}}')
    return "\n\n".join([*lines, f'data: {{"id":"{id_}","choices":[],"usage":{usage}}}', end])


def read(text):
    return check(Recording(sent=SENT, stream=text))


def bad(got):
    return [f["name"] for f in got["findings"] if not f["ok"]]


def test_a_good_stream_passes_every_check():
    got = read(stream('{"to":', '"LIS"}'))
    assert bad(got) == [] and got["chat"] and got["tools"] and got["over"] == 1 and got["cache"]


@pytest.mark.parametrize("text, names", [
    (stream('{"to":', '"LIS"}', '"LIS"}'), ["Tool call"]),
    (stream('{"day":"x"}'), ["Tool call"]),
    (stream('{"to":"LIS"}', finish="stop"), ["Tool call"]),
    (stream('{"to":"LIS"}', index=""), ["Tool call"]),
    (stream('{"to":"LIS"}', id_=""), ["Request ID"]),
    (stream('{"to":"LIS"}', usage="null"), ["Token count"]),
    (stream('{"to":"LIS"}', usage='{"prompt_tokens":115,"prompt_tokens_details":{"cached_tokens":80}}'), ["Token count"]),
    (stream('{"to":"LIS"}', usage='{"prompt_tokens":100}'), ["Cache price"]),
])
def test_each_fault_is_found_alone(text, names):
    got = read(text)
    assert bad(got) == names and got["chat"]
    assert got["tools"] == ("Tool call" not in names)


@pytest.mark.parametrize("text", [
    "", "hello", stream('{"to":"LIS"}', end=""), "data: 5\ndata: [DONE]", 'data: {"choices":[1]}\ndata: [DONE]', "data: " + "[" * 5000,
    'data: {"error":{"message":"overloaded"}}\ndata: [DONE]', 'data: {"choices":[{"delta":{"tool_calls":[7]}}]}\ndata: [DONE]',
    'data: {"choices":[{"delta":{"tool_calls":[{"function":{"name":5}}]}}]}\ndata: [DONE]', 'data: {"id":{}}\ndata: [DONE]',
    'data: {"choices":5}\ndata: [DONE]', 'data: {"choices":[{"delta":5}]}\ndata: [DONE]',
])
def test_a_stream_nobody_can_read_gets_no_traffic(text):
    assert not read(text)["chat"]


def test_a_broken_stream_is_named_in_a_whole_sentence():
    assert read("")["findings"][0]["text"] == "The closing [DONE] line is missing."
