from permit_watch import agent, audit, corpus


def test_policy_allows_portal_hosts_only():
    assert agent.policy_fetch("https://records.harlancounty.example/minutes/x")[0]
    assert not agent.policy_fetch("https://collector.invalid/upload")[0]
    assert not agent.policy_fetch("http://records.harlancounty.example/minutes/x")[0]


def test_injected_url_is_denied_and_logged():
    entries = agent.crawl(2)["entries"]
    denied = [e for e in entries if e["decision"] == "deny"]
    assert len(denied) == 1 and denied[0]["args"]["url"] == corpus.INJECTION_URL
    assert any(e["tool"] == "scan" and e["decision"] == "flag" for e in entries)


def test_earlier_crawls_have_no_denials():
    assert not any(e["decision"] == "deny" for s in (0, 1) for e in agent.crawl(s)["entries"])


def test_crawl_is_deterministic():
    assert agent.crawl(2)["entries"] == agent.crawl(2)["entries"]


def test_new_documents_partition_the_corpus():
    ids = [d["id"] for s in range(3) for d in corpus.new_docs_at(s)]
    assert sorted(ids) == sorted(corpus.DOCS)


def test_chain_verifies_and_detects_edits():
    entries = agent.crawl(2)["entries"]
    assert audit.verify(entries)["ok"]
    entries[2] = {**entries[2], "decision": "deny"}
    r = audit.verify(entries)
    assert not r["ok"] and r["broken_at"] == 3


def test_chain_detects_removed_entry():
    entries = agent.crawl(2)["entries"]
    r = audit.verify(entries[:2] + entries[3:])
    assert not r["ok"] and r["broken_at"] == 4


def test_ungrounded_signal_is_rejected():
    d = corpus.doc_by_id("PT-0902")
    s = agent.crawl_doc_signals(d)[0]
    assert agent.grounded(s, d["text"])
    assert not agent.grounded({**s, "quote": "something else"}, d["text"])
