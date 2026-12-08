from vsearch_agent import customers as C
from vsearch_agent import diagnose as D
from vsearch_agent import llm, narrate


def analysis(kind="post_filter_starvation"):
    return D.analyze(C.customer(kind, 0))


def fake(monkeypatch, text, tier="fallback"):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": text, "tier": tier, "model": "m", "label": "a small model answered"})


def test_without_a_gateway_the_deterministic_reply_is_labelled(monkeypatch):
    r = narrate.reply(analysis())
    assert r["source"] == "deterministic" and "[e1]" in r["text"] and "no model" in r["label"]


def test_good_draft_is_kept_and_labelled_with_its_tier(monkeypatch):
    a = analysis()
    n = narrate.facts(a)
    assert "[e1]" in n
    fake(monkeypatch, "We found it: the filter ran after the search [e1]. Filtering inside returns more [e2].")
    r = narrate.reply(a)
    assert r["source"] == "model" and "fallback: m" in r["label"]


def test_draft_citing_missing_evidence_is_rejected(monkeypatch):
    fake(monkeypatch, "It is the filter [e9].")
    r = narrate.reply(analysis())
    assert r["source"] == "rejected" and r["text"] == r["deterministic"] and "e9" in r["label"]


def test_draft_with_an_invented_number_is_rejected(monkeypatch):
    fake(monkeypatch, "Only 77 rows come back [e1].")
    assert narrate.reply(analysis())["source"] == "rejected"


def test_draft_without_citations_is_rejected(monkeypatch):
    fake(monkeypatch, "It is probably the filter.")
    assert narrate.reply(analysis())["source"] == "rejected"


def test_triage_uses_model_label_and_falls_back_to_keywords(monkeypatch):
    msg = C.customer("overfetch_payload", 0)["message"]
    assert narrate.triage(msg)["source"] == "keywords"
    assert narrate.triage(msg)["guess"] == "overfetch_payload"
    fake(monkeypatch, "slow.")
    assert narrate.triage(msg)["source"] == "model"
    fake(monkeypatch, "I think so")
    assert narrate.triage(msg)["source"] == "keywords"


def test_keyword_triage_matches_each_guided_message():
    for kind in C.KINDS[1:]:
        c = C.customer(kind, 0)
        assert narrate.LABELS[narrate.keyword_label(c["message"])] == kind


def test_prewarm_lines_are_exactly_the_requests_the_guided_path_sends(monkeypatch):
    from vsearch_agent import prewarm

    sent = []

    def capture(system, prompt, visitor="", max_tokens=200, timeout=100.0):
        sent.append({"messages": [{"role": "system", "content": system},
                                  {"role": "user", "content": prompt}],
                     "model": None, "max_tokens": max_tokens})
        raise llm.GatewayUnavailable("capture")

    monkeypatch.setattr(llm, "chat", capture)
    for kind in C.KINDS:
        cust = C.customer(kind, 0)
        narrate.triage(cust["message"])
        narrate.reply(D.analyze(cust))
    assert sent == prewarm.lines() and len(sent) == 10
