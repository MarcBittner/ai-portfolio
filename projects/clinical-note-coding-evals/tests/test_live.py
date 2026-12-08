from codingevals import live

S = ["Intake.", "Periodic oral evaluation completed.", "Four bitewing radiographs exposed.", "Done."]


def test_prompts_exist_for_every_version():
    for v in ("v1", "v2", "v3", "v4"):
        assert "JSON" in live.system_prompt(v)
    assert "2. Periodic" in live.user_prompt(S)


def test_parse_json_reply():
    kept, rej = live.parse('{"codes": [["D0120", 2], ["D0274", 3]]}', S)
    assert [k["code"] for k in kept] == ["D0120", "D0274"] and kept[0]["sentence"] == S[1] and not rej


def test_parse_rejects_invented_codes_and_sentences():
    kept, rej = live.parse('{"codes": [["D9999", 2], ["D0120", 9], ["D0274", 3]]}', S)
    assert [k["code"] for k in kept] == ["D0274"] and len(rej) == 2


def test_parse_falls_back_to_pattern_for_loose_text():
    kept, _ = live.parse("Codes: D0120 (sentence 2) and D0274 -> 3", S)
    assert {k["code"] for k in kept} == {"D0120", "D0274"}


def test_gateway_reply_is_graded_and_labelled(monkeypatch):
    monkeypatch.setattr(live.llm, "chat", lambda *a, **k: live.llm.Reply('{"codes": [["D0120", 2]]}', "fallback", "small fallback model"))
    out = live.run("v2", S)
    assert out["model_answered"] and out["tier"] == "fallback" and out["codes"][0]["code"] == "D0120"
