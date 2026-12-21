from pas_engine.bus import TOPICS, PasAdaptor, ServiceBus
from pas_engine.pas import build_pas_bundle, sample_request, sample_response


def make():
    bus = ServiceBus()
    return bus, PasAdaptor(bus)


def test_ingest_publishes_a_validated_bundle():
    bus, adaptor = make()
    r = adaptor.ingest(sample_request("approve"))
    assert r["accepted"] and not r["duplicate"]
    assert r["bundle"]["resourceType"] == "Bundle"
    assert all(c["pass"] for c in r["checks"])
    assert r["published"][0]["topic"] == TOPICS["outbound"]
    assert bus.log[-1]["topic"] == TOPICS["outbound"]
    assert bus.stats["outbound"] == 1
    names = [s["name"] for s in r["trace"]]
    for expected in ("bus.receive", "adaptor.build_pas_bundle", "adaptor.validate_pas", "bus.publish"):
        assert expected in names


def test_duplicate_event_is_ignored():
    bus, adaptor = make()
    assert adaptor.ingest(sample_request("approve"))["accepted"]
    again = adaptor.ingest(sample_request("approve"))
    assert again["duplicate"] and not again["accepted"]
    assert len([m for m in bus.log if m["topic"] == TOPICS["outbound"]]) == 1
    assert bus.stats["duplicates"] == 1


def test_invalid_request_goes_to_dead_letter():
    bus, adaptor = make()
    r = adaptor.ingest(sample_request("invalid"))
    assert not r["accepted"] and r["bundle"] is None
    assert r["dead_letter"]["topic"] == TOPICS["dlq"]
    assert r["errors"]
    assert not any(m["topic"] == TOPICS["outbound"] for m in bus.log)
    assert bus.stats["dead_lettered"] == 1


def test_payload_validation_failure_goes_to_dead_letter(monkeypatch):
    bus, adaptor = make()
    broken = build_pas_bundle(sample_request("approve")["request"])
    claim = next(e["resource"] for e in broken["entry"] if e["resource"]["resourceType"] == "Claim")
    claim["meta"]["profile"] = []
    monkeypatch.setattr("pas_engine.bus.build_pas_bundle", lambda req: broken)
    r = adaptor.ingest(sample_request("approve"))
    assert not r["accepted"]
    assert r["dead_letter"]["topic"] == TOPICS["dlq"]
    assert any(not c["pass"] for c in r["checks"])
    assert bus.stats["dead_lettered"] == 1


def test_response_publishes_decision():
    bus, adaptor = make()
    r = adaptor.handle_response(sample_response("denied"))
    assert r["ok"] and r["decision"]["status"] == "denied"
    assert r["published"][0]["topic"] == TOPICS["decision"]
    assert bus.stats["decisions"] == 1


def test_broken_response_goes_to_response_dead_letter():
    bus, adaptor = make()
    r = adaptor.handle_response({"resourceType": "Bundle", "type": "collection", "entry": []})
    assert not r["ok"]
    assert r["published"][0]["topic"] == TOPICS["response_dlq"]
    assert bus.stats["dead_lettered"] == 1
